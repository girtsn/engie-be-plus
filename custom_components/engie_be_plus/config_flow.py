"""Interactive ENGIE MFA, isolated from the HA event loop."""
import voluptuous as vol
import probatio
from homeassistant import config_entries
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from .process import Worker, WorkerError

DOMAIN = "engie_be_plus"

class EngieConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self):
        self.worker = None
        self.result = None

    async def async_step_user(self, user_input=None):
        self._async_abort_entries_match({})
        errors = {}
        if user_input is not None:
            if self.worker:
                await self.worker.close()
            try:
                self.worker = await Worker.start()
                response = await self.worker.request("start",email=user_input[CONF_EMAIL],
                    password=user_input[CONF_PASSWORD],method=user_input["method"])
                if response["ok"]:
                    return await self.async_step_mfa()
                errors["base"] = response.get("error","cannot_connect")
            except (WorkerError,OSError):
                errors["base"] = "cannot_connect"
            if self.worker:
                await self.worker.close()
                self.worker = None
        return self.async_show_form(step_id="user",data_schema=probatio.Schema({
            probatio.Required(CONF_EMAIL):str,probatio.Required(probatio.Secret(CONF_PASSWORD)):str,
            probatio.Required("method",default="sms"):vol.In(["sms","email"]),
        }),errors=errors)

    async def async_step_mfa(self,user_input=None):
        if user_input is not None:
            try:
                response = await self.worker.request("mfa",code=user_input["code"])
            except (WorkerError,OSError,AttributeError):
                response = {"ok":False,"error":"cannot_connect"}
            if not response["ok"] and response.get("error")=="invalid_mfa":
                return self.async_show_form(step_id="mfa",data_schema=probatio.Schema({
                    probatio.Required(probatio.Secret("code")):str}),errors={"base":"invalid_mfa"})
            if self.worker:
                await self.worker.close()
                self.worker = None
            if not response["ok"]:
                return self.async_abort(reason=response.get("error","cannot_connect"))
            self.result = response
            agreements = response["agreements"]
            if not agreements:
                return self.async_abort(reason="no_agreements")
            if len(agreements)==1:
                return self._finish(agreements[0])
            return await self.async_step_agreement()
        return self.async_show_form(step_id="mfa",data_schema=probatio.Schema({probatio.Required(probatio.Secret("code")):str}))

    async def async_step_agreement(self,user_input=None):
        agreements = self.result["agreements"]
        labels = {str(i+1):f"Agreement {i+1} (…{ban[-4:]})" for i,ban in enumerate(agreements)}
        if user_input is not None and user_input["agreement"] in labels:
            return self._finish(agreements[int(user_input["agreement"])-1])
        return self.async_show_form(step_id="agreement",data_schema=vol.Schema({
            vol.Required("agreement"):vol.In(labels)}))

    def _finish(self,ban):
        self._async_abort_entries_match({})
        data = {"agreement":ban,"access_token":self.result["access_token"],
                "refresh_token":self.result["refresh_token"]}
        self.result = None
        return self.async_create_entry(title="ENGIE BE Plus",data=data)
