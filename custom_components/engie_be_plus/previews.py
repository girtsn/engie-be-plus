"""Read-only validation of full household submission and date-wide deletion."""
from math import isfinite
from hashlib import sha256
from .companion import latest_rows

def deletion_preview(history,today):
    if history.skipped_entries or any(i.read_date!=today or i.origin!="MANUAL" for i in history.items):
        raise ValueError("Incomplete, official, unknown-origin or wrong-date readings; deletion blocked")
    rows=[{"division":i.division,"register_type":r.register_type,"direction":r.direction,
        "value":r.index_read,"unit":r.unit} for i in history.items for r in i.registers]
    return {"operation":"delete","date":today.isoformat(),"registers":rows,
        "eligible":bool(rows),"writes_enabled":False,"message":"Preview only. Date-wide deletion is not enabled."}

def submission_preview(latest,history,today,values):
    if history.skipped_entries or history.items:
        raise ValueError("Existing or incomplete current-day history; submission blocked")
    snapshot=latest_rows(latest)
    rows=snapshot["rows"]
    if not rows or snapshot["ambiguous_registers"] or set(values)!={r["key"] for r in rows}:
        raise ValueError("Provide every active supported register")
    active=[(i,r) for i in latest.items for r in i.registers if r.active]
    if len(active)!=len(rows):
        raise ValueError("Unsupported or ambiguous active register")
    registers=[]
    for i,r in active:
        if i.read_date>=today or i.origin not in ("MANUAL","OFFICIAL"):
            raise ValueError("Latest record date or origin is not suitable")
        key=sha256("|".join((i.ean,r.register_number or "",r.register_type or "",r.direction or "")).encode()).hexdigest()[:20]
        value=values[key]
        lower,upper=r.minimum_index_read_range,r.maximum_index_read_range
        if isinstance(value,bool) or not isinstance(value,int) or not 0<=value<=10**12:
            raise ValueError("Enter nonnegative whole meter indexes")
        if not all(isinstance(x,(int,float)) and isfinite(x) for x in (lower,upper,r.index_read)):
            raise ValueError("Provider validation bounds unavailable")
        if value<r.index_read or not lower<=value<=upper:
            raise ValueError("Reading decreases or exceeds provider validation range")
        registers.append({"key":key,"division":i.division,"register_type":r.register_type,"direction":r.direction,
            "previous":r.index_read,"value":value,"unit":r.unit,"minimum":lower,"maximum":upper})
    return {"operation":"submit","date":today.isoformat(),"registers":registers,"eligible":True,
        "writes_enabled":False,"message":"Validated preview only. Submission is not enabled."}

def compare_recordings(history,target,values,start,end):
    """Exact manual-date comparison; official, partial and duplicate records are not receipts."""
    from .companion import history_payload
    if not values or any(not isinstance(k,str) or not isinstance(v,int) or isinstance(v,bool) or not 0<=v<=10**12 for k,v in values.items()):
        raise ValueError("Expected whole indexes by stable register key")
    payload=history_payload(history,start,end)
    observed={}
    other=False
    for item in history.items:
        if item.read_date!=target:
            continue
        if item.origin!="MANUAL":
            other=True
            continue
        for r in item.registers:
            key=sha256("|".join((item.ean,r.register_number or "",r.register_type or "",r.direction or "")).encode()).hexdigest()[:20]
            observed.setdefault(key,[]).append(r.index_read)
    details=[{"key":k,"expected":v,"observed":observed.get(k,[]),
              "matches":observed.get(k,[])==[v]} for k,v in sorted(values.items())]
    if history.skipped_entries:
        status="incomplete"
    elif not observed and not other:
        status="missing"
    elif not other and set(observed)==set(values) and all(d["matches"] for d in details):
        status="matching"
    else:
        status="discrepancy"
    return {"date":target.isoformat(),"status":status,"registers":details,
        "official_or_unknown_present":other,"history":payload,"writes_enabled":False}
