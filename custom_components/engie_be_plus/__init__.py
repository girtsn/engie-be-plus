"""Experimental read-only ENGIE integration."""
from datetime import timedelta
import logging
from homeassistant.const import Platform
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from .process import Worker, WorkerError

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.SENSOR]

class Coordinator(DataUpdateCoordinator):
    def __init__(self,hass,entry):
        super().__init__(hass,_LOGGER,name="ENGIE BE Plus",config_entry=entry,
                         update_interval=timedelta(hours=1))
        self.entry = entry

    async def _async_update_data(self):
        worker = None
        try:
            worker = await Worker.start()
            response = await worker.request("snapshot",agreement=self.entry.data["agreement"],
                access_token=self.entry.data["access_token"],refresh_token=self.entry.data["refresh_token"])
        except (WorkerError,OSError) as exc:
            raise UpdateFailed("Isolated ENGIE read timed out or failed") from exc
        finally:
            if worker:
                await worker.close()
        if response.get("access_token") and response.get("refresh_token"):
            data = {**self.entry.data,"access_token":response["access_token"],"refresh_token":response["refresh_token"]}
            if data != dict(self.entry.data):
                self.hass.config_entries.async_update_entry(self.entry,data=data)
        if not response["ok"]:
            if response.get("error")=="invalid_auth":
                raise ConfigEntryAuthFailed("ENGIE authentication rejected; remove and add this experimental integration again")
            raise UpdateFailed("ENGIE read failed")
        return response["data"]

async def async_setup_entry(hass,entry):
    coordinator = Coordinator(hass,entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry,PLATFORMS)
    return True

async def async_unload_entry(hass,entry):
    return await hass.config_entries.async_unload_platforms(entry,PLATFORMS)
