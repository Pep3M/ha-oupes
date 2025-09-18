"""UDP client for Oupes integration."""
import asyncio
import json
import logging
import socket
import time
from typing import Dict, List, Optional, Tuple, Callable

from .const import OUPES_UDP_PORT

_LOGGER = logging.getLogger(__name__)

DISCOVERY_TIMEOUT = 5


class OupesUDPClient:
    """Handle UDP communication with Oupes devices."""

    def __init__(self, data_callback: Optional[Callable] = None):
        """Initialize the UDP client."""
        self.data_callback = data_callback
        self._socket: Optional[socket.socket] = None
        self._polling_task: Optional[asyncio.Task] = None
        self._running = False

    async def discover_devices(self, host: str = None, timeout: int = DISCOVERY_TIMEOUT) -> List[Dict]:
        """Discover Oupes devices on the network via UDP broadcast."""
        discovered_devices = {}
        try:
            # Create UDP socket
            self._socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            if not host:
                self._socket.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            self._socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self._socket.settimeout(0.1)  # Non-blocking with short timeout
            
            # Bind to any available port
            self._socket.bind(('', 0))
            
            # Create discovery message
            discovery_msg = {
                "cmd": 0,
                "pv": 0,
                "sn": str(int(time.time() * 1000)),
                "msg": {}
            }
            
            message = json.dumps(discovery_msg).encode('utf-8')
            _LOGGER.info("Starting UDP discovery for Oupes devices...")
            
            # Send broadcast message
            self._socket.sendto(message, (host or '<broadcast>', OUPES_UDP_PORT))
            _LOGGER.debug("Sent discovery broadcast: %s", discovery_msg)
            
            # Listen for responses
            end_time = time.time() + timeout
            while time.time() < end_time:
                try:
                    data, addr = self._socket.recvfrom(1024)
                    response = json.loads(data.decode('utf-8'))
                    
                    _LOGGER.debug("Received response from %s: %s", addr, response)
                    
                    device_info = self._parse_device_info(response, addr[0])
                    if device_info:
                        discovered_devices[device_info['device_id']] = device_info
                        _LOGGER.info("Discovered Oupes device: %s at %s", 
                                       device_info['device_id'], device_info['host'])
                        if self.data_callback:
                            self.data_callback(device_info)
                    
                except socket.timeout:
                    # Continue listening
                    await asyncio.sleep(0.1)
                except json.JSONDecodeError as err:
                    _LOGGER.warning("Invalid JSON response from %s: %s", addr, err)
                except Exception as err:
                    _LOGGER.warning("Error processing response from %s: %s", addr, err)
            
            _LOGGER.info("Discovery completed. Found %d devices", len(discovered_devices))
            return list(discovered_devices.values())
        except Exception as err:
            _LOGGER.error("Error during device discovery: %s", err)
        finally:
            if self._socket:
                self._socket.close()
                self._socket = None

    def _parse_device_info(self, response: Dict, source_ip: str) -> Optional[Dict]:
        """Parse device information from discovery response."""
        try:
            msg = response.get("msg", {})
            
            # Extract device information
            device_info = {
                "host": msg.get("ip", source_ip),
                "port": 5555,  # Default TCP port
                "device_id": msg.get("did"),
                "device_type": msg.get("dtp"),
                "product_id": msg.get("pid"),
                "mac_address": msg.get("mac"),
                "rssi": msg.get("rssi"),
                "software_version": msg.get("sv"),
                "hardware_version": msg.get("hv"),
            }
            
            # Validate required fields
            if not device_info["host"] or not device_info["device_id"]:
                _LOGGER.warning("Missing required device information")
                return None
            
            return device_info
            
        except Exception as err:
            _LOGGER.error("Error parsing device info: %s", err)
            return None
