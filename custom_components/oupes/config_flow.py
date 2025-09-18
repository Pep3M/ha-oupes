"""Config flow for Oupes integration."""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult
from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN, OUPES_TCP_PORT, MODEL_MAPPING
from .udp_client import OupesUDPClient

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): str,
    }
)


async def validate_and_enrich_device(hass: HomeAssistant, data: Dict[str, Any]) -> Dict[str, Any]:
    """Get device info from the user input.

    Data has the keys from STEP_USER_DATA_SCHEMA with values provided by the user.
    """
    host = data[CONF_HOST]

    # First try to get device info via UDP discovery
    devices = await OupesUDPClient().discover_devices(host=host, timeout=5)
    
    if devices:
        device_info = next((d for d in devices if d["host"] == host), None)
        # Use device info from UDP discovery
        product_id = device_info.get("product_id", "Unknown")
        product_name = MODEL_MAPPING.get(product_id, "Unknown")
        title = "Oupes %s %s" % (product_name, device_info["device_id"][-6:])
        # Store additional device info in the config entry
        data.update({
            "device_id": device_info.get("device_id"),
            "device_type": device_info.get("device_type"),
            "product_id": device_info.get("product_id"),
            "mac_address": device_info.get("mac_address"),
            "software_version": device_info.get("software_version"),
            "hardware_version": device_info.get("hardware_version"),
        })
        _LOGGER.info("Retrieved device info via UDP: %s", title)
    else:
        # Fallback to basic TCP connection test
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(host, OUPES_TCP_PORT), timeout=10
            )
            writer.close()
            await writer.wait_closed()
            title = f"Oupes Power Station ({host}:{OUPES_TCP_PORT})"
            _LOGGER.info("TCP connection successful, but no UDP device info available")
        except asyncio.TimeoutError:
            raise CannotConnect("Connection timeout")
        except Exception as err:
            _LOGGER.error("Failed to connect to %s:%s - %s", host, OUPES_TCP_PORT, err)
            raise CannotConnect(f"Cannot connect to {host}:{OUPES_TCP_PORT}")

    # Return info that you want to store in the config entry.
    return {"title": title}


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Oupes."""

    VERSION = 1

    def __init__(self):
        """Initialize the config flow."""
        self._discovered_devices = []

    async def async_step_user(
        self, user_input: Dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the initial step."""
        return await self.async_step_discovery()

    async def async_step_discovery(
        self, user_input: Dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle device discovery."""
        if user_input is not None:
            if user_input.get("device_id") == "manual":
                return await self.async_step_manual()
            elif user_input.get("device_id"):
                # User selected a discovered device
                device = next(
                    (d for d in self._discovered_devices if d["device_id"] == user_input["device_id"]),
                    None
                )
                if device:
                    return await self._create_entry_from_device(device)

        # Perform discovery
        _LOGGER.info("Discovering Oupes devices...")
        self._discovered_devices = await OupesUDPClient().discover_devices(timeout=3)
        
        if not self._discovered_devices:
            # No devices found, go to manual entry
            return await self.async_step_manual()

        # Show discovered devices
        device_options = {}
        for device in self._discovered_devices:
            device_options[device["device_id"]] = f"{device['host']} ({device['device_id']})"

        # Add manual option
        device_options["manual"] = "Enter manually"

        discovery_schema = vol.Schema({
            vol.Required("device_id"): vol.In(device_options)
        })

        return self.async_show_form(
            step_id="discovery",
            data_schema=discovery_schema,
            description_placeholders={
                "count": str(len(self._discovered_devices))
            }
        )

    async def async_step_manual(
        self, user_input: Dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle manual configuration."""
        errors: Dict[str, str] = {}
        
        if user_input is not None:
            try:
                info = await validate_and_enrich_device(self.hass, user_input)
            except CannotConnect:
                errors["base"] = "cannot_connect"
            except InvalidAuth:
                errors["base"] = "invalid_auth"
            except Exception:  # pylint: disable=broad-except
                _LOGGER.exception("Unexpected exception")
                errors["base"] = "unknown"
            else:
                # Check if already configured
                await self.async_set_unique_id(user_input['device_id'])
                self._abort_if_unique_id_configured()
                
                return self.async_create_entry(title=info["title"], data=user_input)

        return self.async_show_form(
            step_id="manual", data_schema=STEP_USER_DATA_SCHEMA, errors=errors
        )

    async def _create_entry_from_device(self, device: Dict[str, Any]) -> FlowResult:
        """Create a config entry from a discovered device."""
        # Check if already configured
        await self.async_set_unique_id(device["device_id"])
        self._abort_if_unique_id_configured()

        # Validate connection
        user_input = {
            CONF_HOST: device["host"],
        }

        try:
            info = await validate_and_enrich_device(self.hass, user_input)
        except CannotConnect:
            return self.async_abort(reason="cannot_connect")
        except Exception:
            return self.async_abort(reason="unknown")

        return self.async_create_entry(
            title=info["title"],
            data=user_input
        )


class CannotConnect(HomeAssistantError):
    """Error to indicate we cannot connect."""


class InvalidAuth(HomeAssistantError):
    """Error to indicate there is invalid auth."""
