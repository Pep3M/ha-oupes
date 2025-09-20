import logging
import asyncio
from typing import Any, Dict, Optional

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import CONF_HOST
from .tcp_client import OupesTCPClient
from .udp_client import OupesUDPClient

_LOGGER = logging.getLogger(__name__)

class OupesDataCoordinator:
    """Class to manage fetching data from the Oupes power station."""

    def __init__(self, hass: HomeAssistant, config_entry: ConfigEntry):
        """Initialize the coordinator."""
        self.hass = hass
        self.config_entry = config_entry
        self._tcp_client: Optional[OupesTCPClient] = None
        self._tcp_task: Optional[asyncio.Task] = None
        self._udp_task: Optional[asyncio.Task] = None
        self._data: Dict[str, Any] = {}
        self._listeners: list = []

    async def async_start(self):
        """Start the TCP client and UDP polling."""
        self._tcp_task = asyncio.create_task(self._maintain_tcp_connection())
        
        # Start UDP client for RSSI polling
        self._udp_task = asyncio.create_task(self._periodic_udp_polling())
        _LOGGER.info("Started UDP polling for RSSI updates")

    async def async_stop(self):
        """Stop the TCP client and UDP polling."""
        if self._udp_task:
            self._udp_task.cancel()
            try:
                await self._udp_task
            except asyncio.CancelledError:
                pass
            self._udp_task = None
            _LOGGER.info("Stopped UDP polling")
            
        if self._tcp_task:
            self._tcp_task.cancel()
            try:
                await self._tcp_task
            except asyncio.CancelledError:
                pass
            self._tcp_task = None
            _LOGGER.info("Stopped Oupes TCP client")

    def _handle_data_update(self, data: Dict[str, Any]):
        """Handle incoming data from TCP client."""
        _LOGGER.debug("Received TCP data update: %s", data)
        self._data.update(data)
        
        # Notify all listeners of the update
        for update_callback in self._listeners:
            update_callback()

    async def _maintain_tcp_connection(self):
        while True:
            try:
                self._tcp_client = OupesTCPClient(
                    self.config_entry.data[CONF_HOST], 
                    self._handle_data_update
                )
                await self._tcp_client.listen()
            except asyncio.CancelledError:
                break
            except Exception as err:
                _LOGGER.warning("Error during TCP connection: %s", err)
                # Continue polling despite errors
                await asyncio.sleep(60)

    async def _periodic_udp_polling(self):
        """Periodically poll for UDP data updates."""
        while True:
            try:
                udp_client = OupesUDPClient(self._handle_udp_data_update)
                await udp_client.discover_devices(host=self.config_entry.data[CONF_HOST], timeout=5)
                # Wait 60 seconds before next poll
                await asyncio.sleep(60)
            except asyncio.CancelledError:
                break
            except Exception as err:
                _LOGGER.warning("Error during UDP polling: %s", err)
                # Continue polling despite errors
                await asyncio.sleep(60)

    def _handle_udp_data_update(self, data: Dict[str, Any]):
        """Handle incoming data from UDP client."""
        _LOGGER.debug("Received UDP data update: %s", data)
        self._data.update(data)
        
        # Notify all listeners of the update
        for update_callback in self._listeners:
            update_callback()

    def add_listener(self, update_callback):
        """Add a listener for data updates."""
        self._listeners.append(update_callback)

    def remove_listener(self, update_callback):
        """Remove a listener for data updates."""
        if update_callback in self._listeners:
            self._listeners.remove(update_callback)

    @property
    def data(self) -> Dict[str, Any]:
        """Return the current data."""
        return self._data

    @property
    def is_connected(self) -> bool:
        """Return True if connected to the power station."""
        return self._tcp_client.is_connected if self._tcp_client else False

    async def async_send_command(self, command: str) -> bool:
        """Send a command to the power station."""
        if self._tcp_client:
            return await self._tcp_client.send_command(command)
        return False
