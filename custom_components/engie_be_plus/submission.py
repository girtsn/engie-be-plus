"""Experimental explicit full-household meter submission.

Only the observed portal endpoint is used; no fallback host, redirects or retry.
The official client's current access token is used in memory, never persisted.
"""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import re
from .companion import ZONE, latest_rows, resolve
from .previews import submission_preview, compare_recordings

ROLES={("GAS","OFFTAKE","TOTAL_HOURS","M_3"),
       ("ELECTRICITY","OFFTAKE","HIGH_LOAD_HOURS","KWH"),
       ("ELECTRICITY","OFFTAKE","LOW_LOAD_HOURS","KWH"),
       ("ELECTRICITY","INJECTION","HIGH_LOAD_HOURS","KWH"),
       ("ELECTRICITY","INJECTION","LOW_LOAD_HOURS","KWH")}

def validate_register_set(latest,values):
    snapshot=latest_rows(latest)
    if snapshot["ambiguous_registers"] or set(values)!={r["key"] for r in snapshot["rows"]}:
        raise ValueError("Provide every active supported register")
    if any(type(v) is not int or not 0<=v<=10**12 for v in values.values()):
        raise ValueError("Expected whole nonnegative indexes")
    active=[(i,r) for i in latest.items for r in i.registers if r.active]
    roles={(i.division,r.direction,r.register_type,r.unit) for i,r in active}
    if len(active)!=5 or roles!=ROLES:
        raise ValueError("Expected exactly five distinct household energy registers")
    return active

def build_plan(latest,history,today,values):
    active=validate_register_set(latest,values)
    preview=submission_preview(latest,history,today,values)
    payload={}
    for i,r in active:
        if not i.ean or not r.meter_number or not r.register_number:
            raise ValueError("Meter identity incomplete")
        key=sha256("|".join((i.ean,r.register_number,r.register_type,r.direction)).encode()).hexdigest()[:20]
        payload.setdefault(i.ean,[]).append({"meterNumber":r.meter_number,"registerNumber":r.register_number,
            "registerType":r.register_type,"direction":r.direction,"indexRead":values[key]})
    body=[{"ean":ean,"registers":sorted(regs,key=lambda r:r["registerNumber"])} for ean,regs in sorted(payload.items())]
    canonical={"date":today.isoformat(),"payload":body,"baseline":sorted(preview["registers"],key=lambda x:x["key"])}
    signature=sha256(json.dumps(canonical,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
    return body,signature,preview

async def send_once(client,agreement,payload):
    import aiohttp
    if not isinstance(agreement,str) or not re.fullmatch(r"[0-9]{1,30}",agreement):
        raise ValueError("Invalid agreement")
    token=client.access_token
    expiry=client.access_token_expiry
    if not isinstance(token,str) or not token or expiry is None or expiry<=datetime.now(timezone.utc)+timedelta(seconds=30):
        raise ValueError("Official access token unavailable or expiring; refresh official integration first")
    url=f"https://www.engie.be/api/engie/be/ms/energy-insights/customer/v1/business-agreements/{agreement}/manual-meter-reads"
    # Separate HTTP transport only; never perform a separate OAuth login or refresh.
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=25),trust_env=False) as session:
        async with session.post(url,json=payload,headers={"Authorization":"Bearer "+token,
                "Accept":"application/json"},allow_redirects=False) as response:
            # Do not log or return the provider body, headers or access token.
            return response.status

async def prepare(coordinator,day,values):
    today=datetime.now(ZONE).date()
    if day!=today.isoformat():
        raise ValueError("ENGIE assigns today's date")
    start=today-timedelta(days=92)
    history=await coordinator.read(start_date=start,end_date=today)
    latest=await coordinator.read(latest=True)
    validate_register_set(latest,values)
    compared=compare_recordings(history,today,values,start,today)
    result={**compared,"eligible":False,"writes_enabled":True}
    if compared["status"]!="missing":
        return result
    ledger=await coordinator.submission_store.async_load()
    if ledger is not None and not isinstance(ledger,dict):
        raise ValueError("Submission ledger unavailable")
    if ledger and day in ledger:
        return {**result,"status":"previous_attempt"}
    from types import SimpleNamespace
    daily=SimpleNamespace(items=tuple(i for i in history.items if i.read_date==today),skipped_entries=history.skipped_entries)
    payload,signature,preview=build_plan(latest,daily,today,values)
    result.update({"eligible":True,"signature":signature,"preview":preview["registers"]})
    return result

async def submit(coordinator,day,values,signature,store,transport=send_once):
    """Revalidate and persist reservation before the sole POST; never retry uncertain outcomes."""
    today=datetime.now(ZONE).date()
    if day!=today.isoformat():
        raise ValueError("ENGIE assigns today's date")
    start=today-timedelta(days=92)
    history=await coordinator.read(start_date=start,end_date=today)
    latest=await coordinator.read(latest=True)
    validate_register_set(latest,values)
    before=compare_recordings(history,today,values,start,today)
    if before["status"]=="matching":
        return {"status":"already_recorded","independently_verified":True,"comparison":before}
    if before["status"]!="missing":
        return {"status":"blocked","independently_verified":False,"comparison":before}
    ledger=await store.async_load()
    if ledger is None:
        ledger={}
    if not isinstance(ledger,dict):
        raise ValueError("Submission ledger unavailable")
    if day in ledger:
        return {"status":"previous_attempt","independently_verified":False,"comparison":before}
    from types import SimpleNamespace
    daily=SimpleNamespace(items=tuple(i for i in history.items if i.read_date==today),skipped_entries=history.skipped_entries)
    payload,actual,_=build_plan(latest,daily,today,values)
    if actual!=signature:
        raise ValueError("Provider snapshot changed; prepare again")
    client=resolve(coordinator.entries(),coordinator.entry.data["source_entry_id"],coordinator.entry.data["agreement"])
    if datetime.now(ZONE).date()!=today:
        raise ValueError("Date changed; prepare again")
    ledger[day]={"signature":actual,"status":"sending"}
    await store.async_save(ledger)
    status=None
    try:
        if (datetime.now(ZONE).date()!=today or not coordinator.running or
                resolve(coordinator.entries(),coordinator.entry.data["source_entry_id"],coordinator.entry.data["agreement"]) is not client):
            raise ValueError("Date or source changed before send")
        status=await transport(client,coordinator.entry.data["agreement"],payload)
    except Exception:
        pass
    # Even HTTP error or lost response might have applied. Check once; never retry POST.
    after=None
    try:
        records=await coordinator.read(start_date=start,end_date=today)
        after=compare_recordings(records,today,values,start,today)
    except Exception:
        pass
    verified=bool(after and after["status"]=="matching")
    outcome="verified" if verified else "pending_verification" if status in (200,201,202,204) else "uncertain"
    ledger[day]={"signature":actual,"status":outcome,"http_status":status}
    await store.async_save(ledger)
    return {"status":outcome,"independently_verified":verified,"http_status":status,
            "before":before,"comparison":after}
