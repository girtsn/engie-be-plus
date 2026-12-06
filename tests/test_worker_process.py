import asyncio
import importlib.util
from pathlib import Path
import sys
import unittest

path = Path(__file__).resolve().parents[1] / "custom_components/engie_be_plus/process.py"
spec = importlib.util.spec_from_file_location("process",path)
process = importlib.util.module_from_spec(spec)
spec.loader.exec_module(process)

class ProcessTests(unittest.IsolatedAsyncioTestCase):
    async def make_worker(self,script):
        p = await asyncio.create_subprocess_exec(sys.executable,"-u","-c",script,
            stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL)
        worker = process.Worker(p)
        self.addAsyncCleanup(worker.close)
        return worker

    async def test_roundtrip(self):
        worker = await self.make_worker('import json,sys; req=json.loads(sys.stdin.readline()); print(json.dumps({"ok":True,"action":req["action"]}))')
        self.assertEqual(await worker.request("read"),{"ok":True,"action":"read"})

    async def test_busy_process_timeout(self):
        old = process.TIMEOUT
        process.TIMEOUT = 0.2
        try:
            worker = await self.make_worker("while True: pass")
            with self.assertRaises(process.WorkerError):
                await worker.request("read")
            await asyncio.wait_for(worker.process.wait(),2)
            self.assertIsNotNone(worker.process.returncode)
        finally:
            process.TIMEOUT = old

    async def test_bad_output(self):
        worker = await self.make_worker('print("not json")')
        with self.assertRaises(process.WorkerError):
            await worker.request("read")
