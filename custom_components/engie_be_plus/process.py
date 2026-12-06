"""Bounded subprocess RPC; no network or CPU-heavy parsing in HA."""
import asyncio
import json
from pathlib import Path
import sys

TIMEOUT = 45
LEASE = 300

class WorkerError(Exception):
    """Sanitized worker failure."""

class Worker:
    def __init__(self, process):
        self.process = process
        self.lock = asyncio.Lock()
        self.timer = asyncio.get_running_loop().call_later(LEASE,self.kill)

    @classmethod
    async def start(cls):
        process = await asyncio.create_subprocess_exec(
            sys.executable,"-u",str(Path(__file__).with_name("worker.py")),
            stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,limit=1024*1024,
        )
        return cls(process)

    def kill(self):
        self.timer.cancel()
        if self.process.returncode is None:
            try:
                self.process.kill()
            except ProcessLookupError:
                pass

    async def close(self):
        self.kill()
        try:
            await asyncio.wait_for(self.process.wait(),5)
        except TimeoutError:
            pass

    async def request(self, action, **data):
        async with self.lock:
            try:
                async with asyncio.timeout(TIMEOUT):
                    self.process.stdin.write((json.dumps({"action":action,**data})+"\n").encode())
                    await self.process.stdin.drain()
                    line = await self.process.stdout.readline()
                    response = json.loads(line)
                    if not isinstance(response,dict) or not isinstance(response.get("ok"),bool):
                        raise ValueError("Malformed worker response")
                    return response
            except asyncio.CancelledError:
                self.kill()
                raise
            except Exception:
                self.kill()
                raise WorkerError("ENGIE isolated worker failed or timed out") from None
