import importlib.util
from pathlib import Path
import sys
import types
from dataclasses import dataclass
from datetime import date
from hashlib import sha256
import unittest

root=Path(__file__).resolve().parents[1]/"custom_components/engie_be_plus"
pkg=types.ModuleType("engie_test")
pkg.__path__=[str(root)]
sys.modules[pkg.__name__]=pkg
from engie_test.previews import submission_preview,deletion_preview,compare_recordings

@dataclass
class Register:
    register_number:str="r"
    register_type:str="TOTAL_HOURS"
    direction:str="OFFTAKE"
    unit:str="M_3"
    active:bool=True
    index_read:float=100
    minimum_index_read_range:float=90
    maximum_index_read_range:float=200

@dataclass
class Item:
    ean:str="synthetic"
    division:str="GAS"
    origin:str="MANUAL"
    read_date:date=date(2026,1,1)
    registers:tuple=()

@dataclass
class History:
    items:tuple=()
    skipped_entries:int=0

TODAY=date(2026,2,1)
KEY=sha256(b"synthetic|r|TOTAL_HOURS|OFFTAKE").hexdigest()[:20]
def rec(day=TODAY,origin="MANUAL",value=110):
    return Item(read_date=day,origin=origin,registers=(Register(index_read=value),))

class Tests(unittest.TestCase):
    def compare(self,h):
        return compare_recordings(h,TODAY,{KEY:110},date(2026,1,1),TODAY)
    def test_exact(self):self.assertEqual(self.compare(History((rec(),)))["status"],"matching")
    def test_missing(self):self.assertEqual(self.compare(History())["status"],"missing")
    def test_different(self):self.assertEqual(self.compare(History((rec(value=111),)))["status"],"discrepancy")
    def test_official(self):self.assertEqual(self.compare(History((rec(origin="OFFICIAL"),)))["status"],"discrepancy")
    def test_duplicate(self):self.assertEqual(self.compare(History((rec(),rec())))["status"],"discrepancy")
    def test_incomplete(self):self.assertEqual(self.compare(History((rec(),),1))["status"],"incomplete")
    def test_delete(self):self.assertTrue(deletion_preview(History((rec(),)),TODAY)["eligible"])
    def test_delete_official(self):
        with self.assertRaises(ValueError):deletion_preview(History((rec(origin="OFFICIAL"),)),TODAY)
    def test_submit(self):
        latest=History((rec(date(2026,1,1),value=100),))
        self.assertTrue(submission_preview(latest,History(),TODAY,{KEY:110})["eligible"])
        with self.assertRaises(ValueError):submission_preview(latest,History(),TODAY,{KEY:99})
        with self.assertRaises(ValueError):submission_preview(latest,History((rec(),)),TODAY,{KEY:110})
