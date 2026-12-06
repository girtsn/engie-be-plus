"""Read-only adapter to the official integration's live client.

No login, token access, duplicate client, close or refresh ownership.
The runtime layout is verified for HA 2026.12.0, not a public HA API.
"""
from collections.abc import Mapping
from dataclasses import asdict
from datetime import date, datetime
import hashlib
from zoneinfo import ZoneInfo

ZONE = ZoneInfo("Europe/Brussels")

class SourceUnavailable(Exception):
    """Official source unavailable or incompatible."""

def source(entry):
    if (entry is None or entry.domain != "engie_be"
            or getattr(entry.state,"value",entry.state) != "loaded"
            or entry.disabled_by is not None):
        raise SourceUnavailable("Official ENGIE entry is not loaded")
    runtime = getattr(entry,"runtime_data",None)
    relations = getattr(runtime,"relations",None)
    client = getattr(relations,"client",None)
    data = getattr(relations,"data",None)
    households = getattr(runtime,"households",None)
    if (not callable(getattr(client,"async_get_meter_reads",None))
            or not isinstance(data,Mapping) or not isinstance(households,Mapping)
            or not getattr(relations,"last_update_success",False)):
        raise SourceUnavailable("Official ENGIE runtime unavailable or incompatible")
    return client, sorted(set(data).intersection(households))

def resolve(entries, source_id, agreement):
    entry = next((e for e in entries if e.entry_id == source_id),None)
    client, agreements = source(entry)
    if agreement not in agreements:
        raise SourceUnavailable("Selected agreement unavailable")
    return client

def range_dates(start,end,today=None):
    today = today or datetime.now(ZONE).date()
    if not isinstance(start,str) or not isinstance(end,str):
        raise ValueError("Dates must be YYYY-MM-DD")
    a,b = date.fromisoformat(start),date.fromisoformat(end)
    if (a.isoformat()!=start or b.isoformat()!=end or a>b or b>today
            or (b-a).days>1095):
        raise ValueError("Select an inclusive range of up to 1096 days ending no later than today")
    return a,b

def history_payload(response,start,end):
    records=[]
    for item in response.items:
        if not start<=item.read_date<=end:
            raise ValueError("Provider returned a record outside requested period")
        row=asdict(item)
        row["read_date"]=item.read_date.isoformat()
        records.append(row)
    records.sort(key=lambda r:(r["read_date"],r["ean"],r.get("origin") or ""))
    return {"schema":1,"integration":"engie_be_plus",
            "source":"engie_be","start_date":start.isoformat(),"end_date":end.isoformat(),
            "observed_at":datetime.now(ZONE).isoformat(),
            "skipped_entries":response.skipped_entries,"records":records,
            "precision":"provider library parsed numeric values"}

def friendly_name(division,direction,register_type):
    if division=="GAS" and direction=="OFFTAKE" and register_type=="TOTAL_HOURS":
        return "Gas meter reading"
    period={"HIGH_LOAD_HOURS":"peak","LOW_LOAD_HOURS":"off-peak"}.get(register_type)
    action={"OFFTAKE":"consumption","INJECTION":"injection"}.get(direction)
    if division=="ELECTRICITY" and period and action:
        return f"Electricity {period} {action} meter"
    return f"{division} {direction} {register_type} meter"

def latest_rows(response):
    if response.skipped_entries:
        raise ValueError("Incomplete latest records")
    rows=[]
    for item in response.items:
        for reg in item.registers:
            unit={"M_3":"m³","KWH":"kWh"}.get(reg.unit)
            if not reg.active or not reg.register_number or reg.register_type=="NOT_USED" or not unit:
                continue
            identity="|".join((item.ean,reg.register_number,reg.register_type or "",reg.direction or ""))
            rows.append({"key":hashlib.sha256(identity.encode()).hexdigest()[:20],
                         "name":f"{item.division} {reg.direction} {reg.register_type} meter",
                         "friendly_name":friendly_name(item.division,reg.direction,reg.register_type),
                         "division":item.division,"direction":reg.direction,"register_type":reg.register_type,
                         "value":reg.index_read,"unit":unit,"date":item.read_date.isoformat(),
                         "origin":item.origin})
    counts={}
    for row in rows:
        counts[row["key"]]=counts.get(row["key"],0)+1
    return {"rows":[row for row in rows if counts[row["key"]]==1],
            "ambiguous_registers":sum(v>1 for v in counts.values()),
            "observed_at":datetime.now(ZONE).isoformat()}

async def read_meter(entries,source_id,agreement,**kwargs):
    """Resolve before and after the request; never use a stale client."""
    client=resolve(entries(),source_id,agreement)
    response=await client.async_get_meter_reads(agreement,**kwargs)
    if resolve(entries(),source_id,agreement) is not client:
        raise SourceUnavailable("Official source changed while reading")
    return response
