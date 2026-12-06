"""Explicitly refreshed meter sensors with stable unique IDs and one service device."""
from homeassistant.components.sensor import SensorEntity
from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

async def async_setup_entry(hass,entry,async_add_entities):
    coordinator=entry.runtime_data
    known=set()
    @callback
    def discover():
        new=[]
        for row in coordinator.data.get("rows",[]):
            if row["key"] not in known and row.get("unit"):
                known.add(row["key"])
                new.append(EngieSensor(coordinator,entry.entry_id,row))
        if new:
            async_add_entities(new)
    discover()
    entry.async_on_unload(coordinator.async_add_listener(discover))

class EngieSensor(CoordinatorEntity,SensorEntity):
    _attr_has_entity_name=True
    def __init__(self,coordinator,entry_id,row):
        super().__init__(coordinator)
        self.key=row["key"]
        self._attr_unique_id=f"{entry_id}_{self.key}"
        self._attr_name=row.get("friendly_name") or row["name"]
        self._attr_native_unit_of_measurement=row["unit"]
        self._attr_device_info=DeviceInfo(identifiers={("engie_be_plus",entry_id)},
            name="ENGIE BE Plus",manufacturer="ENGIE Belgium",entry_type=DeviceEntryType.SERVICE)

    @property
    def row(self):
        return next((r for r in self.coordinator.data.get("rows",[]) if r["key"]==self.key),None)

    @property
    def available(self):
        return super().available and self.row is not None

    @property
    def native_value(self):
        return self.row["value"] if self.row else None

    @property
    def extra_state_attributes(self):
        if not self.row:
            return {}
        return {"reading_date":self.row["date"],"origin":self.row["origin"],
                "observed_at":self.coordinator.data["observed_at"],
                "cached":self.coordinator.data.get("cached",True),
                "automatic_polling":False}
