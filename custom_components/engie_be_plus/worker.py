"""Private, read-only subprocess. JSON lines over local pipes, never arguments."""
import asyncio
from importlib.metadata import version
from datetime import datetime
import hashlib
import json
import logging
import sys
from zoneinfo import ZoneInfo

from aioengiebelgium import EngieBeClient, MfaMethod, EngieBeAuthenticationError, EngieBeMfaError
from aioengiebelgium import _auth
from html_forms import harvest, state_from_body

logging.disable(logging.CRITICAL)
# Private auth parser hooks are only verified against this version.
if version('aioengiebelgium') != '0.14.0':
    raise SystemExit(2)
_auth._harvest_hidden_inputs = harvest
_auth._state_from_body = state_from_body

def tokens(client):
    return {"access_token":client.access_token,"refresh_token":client.refresh_token}

def key(*parts):
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:20]

async def snapshot(client, ban):
    latest = await client.async_get_meter_reads(ban, latest=True)
    if latest.skipped_entries:
        raise ValueError("Incomplete latest records")
    rows = []
    kinds = {}
    for item in latest.items:
        kinds[item.ean.split("_")[0]] = item.division or "ENERGY"
        for reg in item.registers:
            if not reg.active or not reg.register_number or reg.register_type == "NOT_USED":
                continue
            rows.append({"key":key(item.ean,reg.register_number,reg.register_type or "",reg.direction or ""),
                "name":f"{item.division} {reg.direction} {reg.register_type} meter",
                "value":reg.index_read,"unit":{"M_3":"m³","KWH":"kWh"}.get(reg.unit),
                "date":item.read_date.isoformat(),"origin":item.origin})
    tariffs = []
    tariff_status = "ok"
    try:
        prices = await client.async_get_prices(ban)
        if prices.skipped_entries:
            raise ValueError("Incomplete prices")
        today = datetime.now(ZoneInfo("Europe/Brussels")).date()
        for item in prices.items:
            periods = [p for p in item.periods if p.contains(today)]
            if len(periods) != 1:
                continue
            p = periods[0]
            for direction, slots in (("offtake",p.offtake),("injection",p.injection)):
                for slot in slots:
                    if slot.price_value_in_euro_per_kwh is None:
                        continue
                    tariffs.append({"key":key(item.ean,direction,slot.time_of_use_slot_code),
                        "name":f"{kinds.get(item.ean.split('_')[0],'ENERGY')} {direction} {slot.time_of_use_slot_code} tariff",
                        "value":slot.price_value_in_euro_per_kwh,"unit":"€/kWh",
                        "date":today.isoformat(),"origin":"supplier VAT inclusive"})
    except EngieBeAuthenticationError:
        raise
    except Exception:
        tariff_status = "unavailable"
    # Ambiguous duplicate identities must not silently overwrite.
    combined = rows + tariffs
    counts = {}
    for row in combined:
        counts[row["key"]] = counts.get(row["key"],0)+1
    return {"rows":[r for r in combined if counts[r["key"]]==1],
            "tariff_status":tariff_status,"latest_records":len(latest.items),
            "observed_at":datetime.now(ZoneInfo("Europe/Brussels")).isoformat()}

async def main():
    client = None
    flow = None
    try:
        while line := await asyncio.to_thread(sys.stdin.readline):
            action = None
            try:
                req = json.loads(line)
                action = req["action"]
                if action == "start" and client is None:
                    client = EngieBeClient()
                    flow = await client.async_start_authentication(req["email"],req["password"],MfaMethod(req["method"]))
                    result = {"ok":True}
                elif action == "mfa" and flow is not None:
                    await flow.async_submit_mfa(req["code"])
                    await flow.async_abort()
                    flow = None
                    relations = await client.async_get_customer_account_relations()
                    agreements = sorted({a.business_agreement_number for account in relations.accounts
                        for a in account.customer_account.business_agreements if a.active})
                    result = {"ok":True,"agreements":agreements,**tokens(client)}
                elif action == "snapshot" and client is None:
                    client = EngieBeClient(access_token=req["access_token"],refresh_token=req["refresh_token"])
                    result = {"ok":True,"data":await snapshot(client,req["agreement"]),**tokens(client)}
                else:
                    result = {"ok":False,"error":"invalid_action"}
            except EngieBeMfaError:
                result = {"ok":False,"error":"invalid_mfa"}
            except EngieBeAuthenticationError:
                result = {"ok":False,"error":"invalid_auth"}
            except Exception:
                result = {"ok":False,"error":"cannot_connect"}
            if client is not None and action == "snapshot":
                result.update(tokens(client))
            print(json.dumps(result,allow_nan=False),flush=True)
    finally:
        if flow is not None:
            await flow.async_abort()
        if client is not None:
            await client.close()

if __name__ == "__main__":
    asyncio.run(main())
