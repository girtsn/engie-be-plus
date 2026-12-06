import unittest
from datetime import datetime,timedelta
from dataclasses import dataclass
from types import SimpleNamespace as NS
from hashlib import sha256
import sys,types
from pathlib import Path
from unittest.mock import patch
pkg=types.ModuleType("engie_submit_test")
pkg.__path__=[str(Path(__file__).resolve().parents[1]/"custom_components/engie_be_plus")]
sys.modules[pkg.__name__]=pkg
from engie_submit_test import submission as m

@dataclass
class Register:
    meter_number:str
    register_number:str
    direction:str
    register_type:str
    unit:str
    index_read:int=100
    active:bool=True
    minimum_index_read_range:int=90
    maximum_index_read_range:int=200
@dataclass
class Item:
    ean:str
    division:str
    read_date:object
    registers:tuple
    origin:str="MANUAL"
@dataclass
class Response:
    items:tuple=()
    skipped_entries:int=0

class Store:
    def __init__(self):self.data=None
    async def async_load(self):return self.data
    async def async_save(self,data):self.data=data.copy()

class Tests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.today=datetime.now(m.ZONE).date()
        self.day=self.today.isoformat()
        self.values={}
        self.latest=Response(tuple(Item(div,div,self.today-timedelta(days=1),
            tuple(Register(div,f"r{i}",direction,kind,unit) for i,(d,direction,kind,unit) in enumerate(sorted(m.ROLES)) if d==div)) for div in ("GAS","ELECTRICITY")))
        for item in self.latest.items:
            for r in item.registers:
                key=sha256("|".join((item.ean,r.register_number,r.register_type,r.direction)).encode()).hexdigest()[:20]
                self.values[key]=110
        self.store=Store()
        self.history=Response()
        self.calls=0
        self.client=object()
        self.c=NS(read=self.read,submission_store=self.store,entries=lambda:[],entry=NS(data={"source_entry_id":"synthetic","agreement":"1"}),running=True)
    async def read(self,**kwargs):
        return self.latest if kwargs.get("latest") else self.history
    async def transport(self,*args):
        self.calls+=1
        self.assertEqual(self.store.data[self.day]["status"],"sending")
        return 200
    async def test_plan(self):
        body,sig,_=m.build_plan(self.latest,self.history,self.today,self.values)
        self.assertEqual(sum(len(x["registers"]) for x in body),5)
        self.assertEqual(len(sig),64)
        self.assertEqual(set(body[0]["registers"][0]),{"meterNumber","registerNumber","registerType","direction","indexRead"})
        with self.assertRaises(ValueError):m.build_plan(self.latest,self.history,self.today,{next(iter(self.values)):110})
    async def test_uncertain_and_duplicate(self):
        p=await m.prepare(self.c,self.day,self.values)
        with patch.object(m,"resolve",return_value=self.client):
            result=await m.submit(self.c,self.day,self.values,p["signature"],self.store,self.transport)
            self.assertEqual(result["status"],"pending_verification")
            result=await m.submit(self.c,self.day,self.values,p["signature"],self.store,self.transport)
            self.assertEqual(result["status"],"previous_attempt")
        self.assertEqual(self.calls,1)
    async def test_verified(self):
        p=await m.prepare(self.c,self.day,self.values)
        async def send(*args):
            self.calls+=1
            self.history=Response(tuple(Item(i.ean,i.division,self.today,tuple(Register(r.meter_number,r.register_number,r.direction,r.register_type,r.unit,110) for r in i.registers)) for i in self.latest.items))
            return 200
        with patch.object(m,"resolve",return_value=self.client):
            result=await m.submit(self.c,self.day,self.values,p["signature"],self.store,send)
            self.assertTrue(result["independently_verified"])
            result=await m.submit(self.c,self.day,self.values,p["signature"],self.store,send)
            self.assertEqual(result["status"],"already_recorded")
        self.assertEqual(self.calls,1)
    async def test_stale(self):
        with patch.object(m,"resolve",return_value=self.client):
            with self.assertRaises(ValueError):await m.submit(self.c,self.day,self.values,"wrong",self.store,self.transport)
        self.assertEqual(self.calls,0)
        self.assertIsNone(self.store.data)
