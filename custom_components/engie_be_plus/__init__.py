"""Read-only ENGIE companion with passive startup and explicit diagnostics."""
import asyncio
from datetime import datetime
import logging
from pathlib import Path
from time import perf_counter
import probatio
from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import Platform
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.helpers.storage import Store
from homeassistant.helpers import config_validation as cv
from .companion import read_meter, latest_rows, history_payload, range_dates, SourceUnavailable, resolve, ZONE
from .previews import submission_preview, deletion_preview, compare_recordings
from .submission import prepare as prepare_submission, submit as submit_recording

DOMAIN="engie_be_plus"
VERSION="0.4.0"
PANEL="engie-be-plus"
ASSET=f"/engie_be_plus/assets/{VERSION}"
CONFIG_SCHEMA=cv.config_entry_only_config_schema(DOMAIN)
_LOGGER=logging.getLogger(__name__)
PLATFORMS=[Platform.SENSOR]

class Coordinator(DataUpdateCoordinator):
    def __init__(self,hass,entry):
        # Explicit refresh only while the earlier setup responsiveness issue is unresolved.
        super().__init__(hass,_LOGGER,name="ENGIE BE Plus",config_entry=entry)
        self.entry=entry
        self.read_lock=asyncio.Lock()
        self.store=Store(hass,1,f"{DOMAIN}.{entry.entry_id}.latest")
        self.data={"rows":[],"observed_at":None,"cached":True}
        self.stages=[]
        self.active_stage=None
        self.running=True
        self.refreshing=False
        self.submission_lock=asyncio.Lock()
        self.submission_store=Store(hass,1,f"{DOMAIN}.{entry.entry_id}.submissions")

    def entries(self):
        return self.hass.config_entries.async_entries("engie_be")

    def mark(self,name,start,status):
        self.stages=(self.stages+[{"stage":name,"duration_ms":round((perf_counter()-start)*1000),
            "status":status,"at":datetime.now(ZONE).isoformat()}])[-20:]

    async def read(self,**kwargs):
        if not self.running or self.read_lock.locked():
            raise SourceUnavailable("A read is already running or integration is unloading")
        async with self.read_lock:
            start=perf_counter()
            self.active_stage="official client meter GET"
            _LOGGER.info("ENGIE Plus explicit meter GET started")
            try:
                result=await read_meter(self.entries,self.entry.data["source_entry_id"],
                    self.entry.data["agreement"],**kwargs)
                if not self.running:
                    raise SourceUnavailable("Integration unloaded")
                self.mark(self.active_stage,start,"ok")
                return result
            except BaseException:
                self.mark(self.active_stage,start,"failed")
                raise
            finally:
                _LOGGER.info("ENGIE Plus explicit meter GET finished after %.3fs",perf_counter()-start)
                self.active_stage=None

    async def _async_update_data(self):
        try:
            response=await self.read(latest=True)
            start=perf_counter()
            data=latest_rows(response)
            data["cached"]=False
            self.mark("normalize latest readings",start,"ok")
            await self.store.async_save(data)
            return data
        except Exception:
            raise UpdateFailed("ENGIE meter read failed; check official integration") from None

    async def load_cache(self):
        saved=await self.store.async_load()
        if isinstance(saved,dict) and isinstance(saved.get("rows"),list):
            self.data={**saved,"cached":True}

    def status(self):
        try:
            resolve(self.entries(),self.entry.data["source_entry_id"],self.entry.data["agreement"])
            linked=True
        except SourceUnavailable:
            linked=False
        return {"linked":linked,"version":VERSION,"latest":self.data,
            "stages":self.stages,"active_stage":self.active_stage,
            "last_update_success":self.last_update_success,"automatic_polling":False,
            "today":datetime.now(ZONE).date().isoformat(),
            "writes_enabled":True,"submission_experimental":True}

async def async_setup(hass,config):
    root=Path(__file__).parent/"www"
    await hass.http.async_register_static_paths([
        StaticPathConfig(f"{ASSET}/panel-loader.js",str(root/"panel-loader.js"),cache_headers=False),
        StaticPathConfig(f"{ASSET}/managed-panel.js",str(root/"managed-panel.js"),cache_headers=False),
    ])
    for command in (ws_history,ws_status,ws_latest,ws_preview,ws_compare,ws_prepare_submission,ws_submit_recording):
        websocket_api.async_register_command(hass,command)
    return True

async def async_migrate_entry(hass,entry):
    if entry.version<2:
        _LOGGER.warning("Remove the old ENGIE BE Plus entry and add it again to link the official integration")
        return False
    return entry.version==2

async def async_setup_entry(hass,entry):
    if "source_entry_id" not in entry.data:
        raise ConfigEntryNotReady("Link an existing official ENGIE integration")
    coordinator=Coordinator(hass,entry)
    start=perf_counter()
    await coordinator.load_cache()
    coordinator.mark("load local cache",start,"ok")
    entry.runtime_data=coordinator
    start=perf_counter()
    await hass.config_entries.async_forward_entry_setups(entry,PLATFORMS)
    coordinator.mark("register sensor platform",start,"ok")
    if not frontend.async_panel_exists(hass,PANEL):
        start=perf_counter()
        await panel_custom.async_register_panel(hass,frontend_url_path=PANEL,
            webcomponent_name="engie-be-plus-loader",sidebar_title="ENGIE BE Plus",
            sidebar_icon="mdi:meter-electric-outline",module_url=f"{ASSET}/panel-loader.js",
            config={"integration_version":VERSION},require_admin=True)
        coordinator.mark("register sidebar",start,"ok")
    return True

async def async_unload_entry(hass,entry):
    result=await hass.config_entries.async_unload_platforms(entry,PLATFORMS)
    if result:
        entry.runtime_data.running=False
        if frontend.async_panel_exists(hass,PANEL):
            frontend.async_remove_panel(hass,PANEL)
    return result

def get_coordinator(hass):
    entries=[e for e in hass.config_entries.async_entries(DOMAIN)
             if e.state.value=="loaded" and e.disabled_by is None]
    if len(entries)!=1:
        raise SourceUnavailable("Link ENGIE BE Plus first")
    return entries[0].runtime_data

@websocket_api.websocket_command({"type":"engie_be_plus/status"})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_status(hass,connection,msg):
    try:
        connection.send_result(msg["id"],get_coordinator(hass).status())
    except SourceUnavailable:
        connection.send_error(msg["id"],"not_ready","Link ENGIE BE Plus first")

@websocket_api.websocket_command({"type":"engie_be_plus/refresh_latest"})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_latest(hass,connection,msg):
    try:
        c=get_coordinator(hass)
        if c.read_lock.locked() or c.refreshing:
            raise SourceUnavailable("Read already running")
        c.refreshing=True
        try:
            await c.async_refresh()
        finally:
            c.refreshing=False
        if not c.last_update_success:
            raise SourceUnavailable("Read failed")
        connection.send_result(msg["id"],c.status())
    except Exception:
        connection.send_error(msg["id"],"read_failed","Latest readings unavailable; see Diagnostics")

@websocket_api.websocket_command({
    "type":"engie_be_plus/meter_history",
    probatio.Required("start_date"):str,
    probatio.Required("end_date"):str,
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_history(hass,connection,msg):
    try:
        start,end=range_dates(msg["start_date"],msg["end_date"])
    except ValueError:
        connection.send_error(msg["id"],"invalid_range","Invalid inclusive date range")
        return
    try:
        c=get_coordinator(hass)
        result=await c.read(start_date=start,end_date=end)
        began=perf_counter()
        payload=history_payload(result,start,end)
        c.mark("normalize history",began,"ok")
        connection.send_result(msg["id"],payload)
    except Exception:
        connection.send_error(msg["id"],"read_failed","ENGIE history unavailable; see Diagnostics")

@websocket_api.websocket_command({
    "type":"engie_be_plus/preview",
    probatio.Required("operation"):str,
    probatio.Required("date"):str,
    probatio.Optional("values",default={}):dict,
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_preview(hass,connection,msg):
    # Preview only: no mutation endpoint is registered.
    try:
        today=datetime.now(ZONE).date()
        if msg["date"]!=today.isoformat() or msg["operation"] not in ("submit","delete"):
            raise ValueError("Only today's date is supported")
        c=get_coordinator(hass)
        history=await c.read(start_date=today,end_date=today)
        if msg["operation"]=="delete":
            payload=deletion_preview(history,today)
        else:
            latest=await c.read(latest=True)
            payload=submission_preview(latest,history,today,msg["values"])
        connection.send_result(msg["id"],payload)
    except ValueError:
        connection.send_error(msg["id"],"invalid_preview","Preview blocked: verify current-day history, complete registers, whole values and provider bounds")
    except Exception:
        connection.send_error(msg["id"],"read_failed","Preview unavailable; see Diagnostics")

@websocket_api.websocket_command({
    "type":"engie_be_plus/compare_recordings",
    probatio.Required("date"):str,
    probatio.Required("values"):dict,
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_compare(hass,connection,msg):
    try:
        from datetime import timedelta
        today=datetime.now(ZONE).date()
        target,_=range_dates(msg["date"],msg["date"],today)
        start=min(target,today-timedelta(days=92))
        if (today-start).days>1095:
            raise ValueError("Comparison range too long")
        c=get_coordinator(hass)
        result=await c.read(start_date=start,end_date=today)
        connection.send_result(msg["id"],compare_recordings(result,target,msg["values"],start,today))
    except ValueError:
        connection.send_error(msg["id"],"invalid_comparison","Invalid date or register values")
    except Exception:
        connection.send_error(msg["id"],"read_failed","Provider verification unavailable")

@websocket_api.websocket_command({
    "type":"engie_be_plus/prepare_submission",
    probatio.Required("date"):str,
    probatio.Required("values"):dict,
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_prepare_submission(hass,connection,msg):
    try:
        c=get_coordinator(hass)
        if c.submission_lock.locked():
            raise SourceUnavailable("Submission in progress")
        async with c.submission_lock:
            result=await prepare_submission(c,msg["date"],msg["values"])
        connection.send_result(msg["id"],result)
    except Exception:
        connection.send_error(msg["id"],"prepare_failed","Submission preparation blocked; check date, complete registers, ranges and provider history")

@websocket_api.websocket_command({
    "type":"engie_be_plus/submit_recording",
    probatio.Required("date"):str,
    probatio.Required("values"):dict,
    probatio.Required("signature"):str,
    probatio.Required("confirm"):bool,
    probatio.Required("checked_units"):bool,
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_submit_recording(hass,connection,msg):
    try:
        if not msg["confirm"] or not msg["checked_units"]:
            raise ValueError("Explicit confirmation required")
        c=get_coordinator(hass)
        if c.submission_lock.locked():
            raise SourceUnavailable("Submission in progress")
        async with c.submission_lock:
            result=await submit_recording(c,msg["date"],msg["values"],msg["signature"],c.submission_store)
        connection.send_result(msg["id"],result)
    except Exception:
        connection.send_error(msg["id"],"submission_unconfirmed","Submission blocked or outcome uncertain; inspect provider history before any further action")
