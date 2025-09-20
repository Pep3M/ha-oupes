"""The Oupes integration."""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.typing import ConfigType

from .const import CONF_HOST, DOMAIN
from .coordinator import OupesDataCoordinator
from .discovery import OupesDiscovery

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BINARY_SENSOR]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the Oupes integration."""
    hass.data.setdefault(DOMAIN, {"coordinators": {}, "discovery": None, "discovery_task": None})
    
    discovery = OupesDiscovery(hass)
    task = asyncio.create_task(discovery.start_discovery())
    hass.data[DOMAIN]["discovery"] = discovery
    hass.data[DOMAIN]["discovery_task"] = task
    
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Oupes from a config entry."""

    _LOGGER.info("Setting up Oupes integration for entry: %s", entry)
    # Create coordinator to manage the TCP connection and data
    coordinator = OupesDataCoordinator(hass, entry)
    
    # Store coordinator in hass data
    hass.data[DOMAIN]["coordinators"][entry.entry_id] = coordinator

    # Add config entry to discovery
    hass.data[DOMAIN]["discovery"].add_config_entry(entry)

    # Start the coordinator
    await coordinator.async_start()

    # Set up platforms
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    # Stop the coordinator
    coordinator = hass.data[DOMAIN]["coordinators"][entry.entry_id]
    await coordinator.async_stop()

    # Unload platforms
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    
    if unload_ok:
        hass.data[DOMAIN]["coordinators"].pop(entry.entry_id)
        hass.data[DOMAIN]["discovery"].remove_config_entry(entry.data["device_id"])

    return unload_ok
