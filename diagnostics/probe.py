"""Standalone, read-only auth diagnostic with a process-level watchdog."""
import argparse
import asyncio
import faulthandler
import getpass
import importlib.metadata
from datetime import date, timedelta
from zoneinfo import ZoneInfo
from contextlib import contextmanager

from .html_forms import harvest, state_from_body

@contextmanager
def stage(name):
    print(f"START {name}", flush=True)
    faulthandler.dump_traceback_later(45, repeat=False, exit=True)
    try:
        yield
    finally:
        faulthandler.cancel_dump_traceback_later()
    print(f"OK {name}", flush=True)

async def run(parser):
    from aioengiebelgium import EngieBeClient, MfaMethod
    if importlib.metadata.version("aioengiebelgium") != "0.14.0":
        raise RuntimeError("Pinned diagnostic requires aioengiebelgium 0.14.0")
    if parser == "structured":
        # Deliberately local to this disposable process, never to HA.
        from aioengiebelgium import _auth
        _auth._harvest_hidden_inputs = harvest
        _auth._state_from_body = state_from_body
    email = input("ENGIE email: ").strip()
    password = getpass.getpass("ENGIE password: ")
    method = MfaMethod(input("MFA method (sms/email): ").strip().lower())
    async with EngieBeClient() as client:
        with stage("start authentication"):
            flow = await client.async_start_authentication(email, password, method)
        del password
        async with flow:
            code = getpass.getpass("MFA code: ")
            with stage("submit MFA"):
                await flow.async_submit_mfa(code)
            del code
        with stage("read account relations"):
            relations = await client.async_get_customer_account_relations()
        agreements = sorted({a.business_agreement_number
            for account in relations.accounts
            for a in account.customer_account.business_agreements if a.active})
        if not agreements:
            print("No active agreements found.")
            return
        for i, ban in enumerate(agreements, 1):
            print(f"{i}: agreement ending {ban[-4:]}")
        idx = int(input("Select agreement number: "))
        if not 1 <= idx <= len(agreements):
            raise ValueError("Invalid agreement selection")
        ban = agreements[idx-1]
        from datetime import datetime
        today = datetime.now(ZoneInfo("Europe/Brussels")).date()
        start = today - timedelta(days=366)
        with stage("read latest meter records"):
            latest = await client.async_get_meter_reads(ban, latest=True)
        with stage("read history"):
            history = await client.async_get_meter_reads(ban, start_date=start, end_date=today)
        for label, result in (("Latest", latest), ("History", history)):
            print(f"{label}: {len(result.items)} records; {result.skipped_entries} skipped")
        print("Read-only diagnostic completed. No meter changes.")

def main():
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--parser", choices=("upstream", "structured"), default="structured")
    try:
        asyncio.run(run(arg.parse_args().parser))
    except Exception as exc:
        # Exceptions may contain raw provider responses; report type only.
        print(f"Diagnostic failed: {type(exc).__name__}", flush=True)
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
