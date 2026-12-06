"""ENGIE BE Plus companion: shared official client, no second account session."""
import asyncio
from datetime import timedelta
import logging
import probatio
from homeassistant.components import websocket_api
from homeassistant.const import Platform
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from .companion import read_meter, latest_rows, history_payload, range_dates, SourceUnavailable

DOMAIN="engie_be_plus"
_LOGGER=logging.getLogger(__name__)
PLATFORMS=[Platform.SENSOR]

class Coordinator(DataUpdateCoordinator):
    def __init__(self,hass,entry):
        super().__init__(hass,_LOGGER,name="ENGIE BE Plus",config_entry=entry,
                         update_interval=timedelta(hours=1))
        self.entry=entry
        self.read_lock=asyncio.Lock()

    async def read(self,**kwargs):
        # Serialize our reads only. Official client owns refresh locks/timeouts;
        # do not cancel a shared token rotation with a shorter custom timeout.
        async with self.read_lock:
            return await read_meter(lambda:self.hass.config_entries.async_entries("engie_be"),
                self.entry.data["source_entry_id"],self.entry.data["agreement"],**kwargs)

    async def _async_update_data(self):
        try:
            return latest_rows(await self.read(latest=True))
        except SourceUnavailable:
            raise UpdateFailed("Official ENGIE integration not loaded or incompatible") from None
        except Exception:
            raise UpdateFailed("ENGIE meter read failed; check official integration") from None

async def async_setup(hass,config):
    websocket_api.async_register_command(hass,ws_history)
    return True

async def async_migrate_entry(hass,entry):
    # A legacy independent account cannot be matched safely without user choice.
    # Refuse to use its tokens; remove the old entry and link again.
    if entry.version<2:
        _LOGGER.warning("Remove the old ENGIE BE Plus entry and add it again to link the official integration")
        return False
    return entry.version==2

async def async_setup_entry(hass,entry):
    if "source_entry_id" not in entry.data:
        raise ConfigEntryNotReady("Link an existing official ENGIE integration")
    coordinator=Coordinator(hass,entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data=coordinator
    await hass.config_entries.async_forward_entry_setups(entry,PLATFORMS)
    return True

async def async_unload_entry(hass,entry):
    return await hass.config_entries.async_unload_platforms(entry,PLATFORMS)

@websocket_api.websocket_command({
    "type":"engie_be_plus/meter_history",
    probatio.Required("start_date"):str,
    probatio.Required("end_date"):str,
})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_history(hass,connection,msg):
    entries=[e for e in hass.config_entries.async_entries(DOMAIN)
             if e.state.value=="loaded" and e.disabled_by is None]
    if len(entries)!=1:
        connection.send_error(msg["id"],"not_ready","Link ENGIE BE Plus first")
        return
    try:
        start,end=range_dates(msg["start_date"],msg["end_date"])
    except ValueError:
        connection.send_error(msg["id"],"invalid_range","Invalid inclusive date range")
        return
    try:
        result=await entries[0].runtime_data.read(start_date=start,end_date=end)
        payload=history_payload(result,start,end)
    except Exception:
        connection.send_error(msg["id"],"read_failed","ENGIE history unavailable; check official integration")
        return
    connection.send_result(msg["id"],payload)
