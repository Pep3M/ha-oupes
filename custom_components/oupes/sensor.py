"""Sensor platform for Oupes integration."""
from __future__ import annotations

import logging
from typing import Any, Dict

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    PERCENTAGE,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfPower,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, MANUFACTURER, MODEL_MAPPING, SENSOR_TYPES

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Oupes sensors based on a config entry."""
    coordinator = hass.data[DOMAIN]["coordinators"][config_entry.entry_id]

    # Create sensors for each sensor type
    entities = []
    for sensor_key, sensor_config in SENSOR_TYPES.items():
        entities.append(
            OupesSensor(
                coordinator=coordinator,
                config_entry=config_entry,
                sensor_key=sensor_key,
                sensor_config=sensor_config,
            )
        )

    async_add_entities(entities, True)


class OupesSensor(SensorEntity):
    """Representation of an Oupes sensor."""

    def __init__(
        self,
        coordinator,
        config_entry: ConfigEntry,
        sensor_key: str,
        sensor_config: Dict[str, Any],
    ) -> None:
        """Initialize the sensor."""
        self._coordinator = coordinator
        self._config_entry = config_entry
        self._sensor_key = sensor_key
        self._sensor_config = sensor_config

        self._attr_name = sensor_config['name']
        # Use device_id for entity_id prefix if available, fallback to entry_id
        device_id = config_entry.data.get('device_id', config_entry.entry_id)
        if device_id and device_id != config_entry.entry_id:
            # Use last 6 characters of device_id for shorter entity_id
            device_suffix = device_id[-6:].lower()
            self.entity_id = f"sensor.oupes_{device_suffix}_{sensor_key}"
        self._attr_unique_id = f"{device_id}_{sensor_key}"
        
        # Set device class and state class
        if "device_class" in sensor_config and sensor_config["device_class"] is not None:
            self._attr_device_class = getattr(SensorDeviceClass, sensor_config["device_class"].upper(), None)
        
        if "state_class" in sensor_config and sensor_config["state_class"] is not None:
            self._attr_state_class = getattr(SensorStateClass, sensor_config["state_class"].upper(), None)
        
        # Set unit of measurement
        unit = sensor_config.get("unit")
        if unit == "%":
            self._attr_native_unit_of_measurement = PERCENTAGE
        elif unit == "W":
            self._attr_native_unit_of_measurement = UnitOfPower.WATT
        elif unit == "V":
            self._attr_native_unit_of_measurement = UnitOfElectricPotential.VOLT
        elif unit == "A":
            self._attr_native_unit_of_measurement = UnitOfElectricCurrent.AMPERE
        elif unit == "°C":
            self._attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
        elif unit == "°F":
            self._attr_native_unit_of_measurement = UnitOfTemperature.FAHRENHEIT
        elif unit == "dBm":
            self._attr_native_unit_of_measurement = "dBm"
        else:
            self._attr_native_unit_of_measurement = unit

        # Set icon
        self._attr_icon = sensor_config.get("icon")

        # Register for updates
        self._coordinator.add_listener(self._handle_coordinator_update)

    @property
    def device_info(self) -> DeviceInfo:
        """Return device information."""
        config_data = self._config_entry.data
        
        # Use device info from config entry if available
        device_id = config_data.get("device_id")
        product_id = config_data.get("product_id", "Unknown")
        product_name = MODEL_MAPPING.get(product_id, "Unknown")
        mac_address = config_data.get("mac_address")
        software_version = config_data.get("software_version")
        hardware_version = config_data.get("hardware_version")

        device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id or self._config_entry.entry_id)},
            name=f"{product_name} ({mac_address[-6:]})",
            manufacturer=MANUFACTURER,
            model=product_name,
            sw_version=software_version,
        )
        
        # Add hardware version if available
        if hardware_version:
            device_info["hw_version"] = hardware_version
            
        # Add MAC address as connection if available
        if mac_address:
            device_info["connections"] = {("mac", mac_address), ("device_id", device_id)}
            
        return device_info

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        return self._coordinator.is_connected

    @property
    def native_value(self) -> Any:
        """Return the state of the sensor."""
        data = self._coordinator.data
        return data.get(self._sensor_key)

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """When entity is added to hass."""
        await super().async_added_to_hass()

    async def async_will_remove_from_hass(self) -> None:
        """When entity will be removed from hass."""
        self._coordinator.remove_listener(self._handle_coordinator_update)
        await super().async_will_remove_from_hass()
