import asyncio
from dataclasses import dataclass
from datetime import date
import importlib.util
from pathlib import Path
from types import SimpleNamespace as NS
import unittest

spec=importlib.util.spec_from_file_location("companion",Path(__file__).resolve().parents[1]/"custom_components/engie_be_plus/companion.py")
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class Client:
    def __init__(self): self.calls=[]
    async def async_get_meter_reads(self,ban,**kwargs):
        self.calls.append((ban,kwargs))
        return NS(items=(),skipped_entries=0)

def entry(client=None):
    return NS(entry_id="source",domain="engie_be",state=NS(value="loaded"),disabled_by=None,
        runtime_data=NS(relations=NS(client=client or Client(),data={"a":1},last_update_success=True),households={"a":1}))

class CompanionTests(unittest.IsolatedAsyncioTestCase):
    async def test_same_client(self):
        e=entry()
        await m.read_meter(lambda:[e],"source","a",latest=True)
        self.assertEqual(e.runtime_data.relations.client.calls,[("a",{"latest":True})])

    async def test_not_loaded(self):
        e=entry(); e.state.value="not_loaded"
        with self.assertRaises(m.SourceUnavailable): m.resolve([e],"source","a")

    async def test_disabled(self):
        e=entry(); e.disabled_by="user"
        with self.assertRaises(m.SourceUnavailable): m.resolve([e],"source","a")

    async def test_wrong_agreement(self):
        with self.assertRaises(m.SourceUnavailable): m.resolve([entry()],"source","b")

    async def test_changed_client(self):
        e=entry()
        old=e.runtime_data.relations.client
        async def changed(*args,**kwargs):
            e.runtime_data.relations.client=Client()
            return NS(items=(),skipped_entries=0)
        old.async_get_meter_reads=changed
        with self.assertRaises(m.SourceUnavailable):
            await m.read_meter(lambda:[e],"source","a",latest=True)

    def test_range(self):
        today=date(2026,1,1)
        self.assertEqual(m.range_dates("2026-01-01","2026-01-01",today),(today,today))
        for a,b in [("2026-01-02","2026-01-02"),("2025-01-02","2025-01-01"),("20260101","2026-01-01"),("2020-01-01","2026-01-01")]:
            with self.assertRaises(ValueError): m.range_dates(a,b,today)

    def test_history(self):
        @dataclass
        class Reading:
            read_date:date
            ean:str
            origin:str
            registers:tuple
        d=date(2026,1,1)
        response=NS(items=(Reading(d,"synthetic","OFFICIAL",()),Reading(d,"synthetic","MANUAL",())),skipped_entries=1)
        result=m.history_payload(response,d,d)
        self.assertEqual(len(result["records"]),2)
        self.assertEqual(result["skipped_entries"],1)
        self.assertEqual(result["records"][0]["origin"],"MANUAL")
