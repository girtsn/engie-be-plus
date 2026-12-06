"""Link to an existing official ENGIE configuration; never ask for credentials."""
import probatio
from homeassistant import config_entries
from homeassistant.helpers import selector
from .companion import source, SourceUnavailable

DOMAIN="engie_be_plus"

class EngieConfigFlow(config_entries.ConfigFlow,domain=DOMAIN):
    VERSION=2

    async def async_step_user(self,user_input=None):
        self._async_abort_entries_match({})
        choices={}
        for entry in self.hass.config_entries.async_entries("engie_be"):
            try:
                _,agreements=source(entry)
            except SourceUnavailable:
                continue
            for ban in agreements:
                choices[f"{entry.entry_id}:{ban}"]=f"{entry.title} — agreement …{ban[-4:]}"
        if not choices:
            return self.async_abort(reason="no_source")
        if user_input is not None and user_input["source"] in choices:
            entry_id,ban=user_input["source"].split(":",1)
            return self.async_create_entry(title="ENGIE BE Plus",data={"source_entry_id":entry_id,"agreement":ban})
        return self.async_show_form(step_id="user",data_schema=probatio.Schema({
            probatio.Required("source"):selector.SelectSelector(
                selector.SelectSelectorConfig(options=[{"value":key,"label":label} for key,label in choices.items()],mode=selector.SelectSelectorMode.DROPDOWN)
            )}))
