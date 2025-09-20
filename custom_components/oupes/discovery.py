import asyncio
import logging
from typing import Dict
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from .udp_client import OupesUDPClient

_LOGGER = logging.getLogger(__name__)


class OupesDiscovery:
    def __init__(self, hass: HomeAssistant):
        self.hass = hass
        self._config_entries: Dict[str, ConfigEntry] = {}
        self._unknown_devices: Dict[str, Dict] = {}

    def add_config_entry(self, entry: ConfigEntry):
        self._config_entries[entry.data["device_id"]] = entry
        self._unknown_devices.pop(entry.data["device_id"], None)

    def remove_config_entry(self, device_id: str):
        if device_id in self._config_entries:
            del self._config_entries[device_id]
        
    async def start_discovery(self):
        while True:
            try:
                udp_client = OupesUDPClient(self._handle_device)
                await udp_client.discover_devices()
                await asyncio.sleep(60)
            except asyncio.CancelledError:
                break
            except Exception as err:
                _LOGGER.warning("Error during UDP polling: %s", err)
                # Continue polling despite errors
                await asyncio.sleep(60)
        
    def _handle_device(self, device: Dict):
        if device["device_id"] not in self._config_entries:
            _LOGGER.debug("Discovered new device: %s", device)
            self._unknown_devices[device["device_id"]] = device
        else:
            _LOGGER.debug("Discovered existing device: %s", device)
            config_entry = self._config_entries[device["device_id"]]
            if config_entry.data["host"] != device["host"]:
                _LOGGER.info("Updating config entry for device: %s", device)
                self.hass.config_entries.async_update_entry(
                    config_entry, 
                    data={**config_entry.data, "host": device["host"]}
                )

    def list_unknown_devices(self):
        return list(self._unknown_devices.values())
