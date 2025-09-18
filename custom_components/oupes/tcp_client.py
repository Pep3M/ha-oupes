"""TCP client for Oupes power station streaming data."""
import asyncio
import json
import logging
import time
from typing import Any, Callable, Dict, Optional

from .const import OUPES_TCP_PORT

_LOGGER = logging.getLogger(__name__)


class OupesTCPClient:
    """TCP client for receiving streaming data from Oupes power station."""

    def __init__(self, host: str, data_callback: Callable[[Dict[str, Any]], None]):
        """Initialize the TCP client."""
        self.host = host
        self.data_callback = data_callback
        self._reader: Optional[asyncio.StreamReader] = None
        self._writer: Optional[asyncio.StreamWriter] = None
        self._task: Optional[asyncio.Task] = None
        self._heartbeat_task: Optional[asyncio.Task] = None
        self._connected = False
        self._reconnect_delay = 5
        self._max_reconnect_delay = 300

    async def connect(self) -> bool:
        """Connect to the TCP server."""
        try:
            _LOGGER.info("Connecting to Oupes power station at %s", self.host)
            self._reader, self._writer = await asyncio.open_connection(self.host, OUPES_TCP_PORT)
            self._connected = True
            
            # Start heartbeat task to keep connection alive
            self._heartbeat_task = asyncio.create_task(self._send_heartbeat())
            
            _LOGGER.info("Successfully connected to Oupes power station")
            return True
        except Exception as err:
            _LOGGER.error("Failed to connect to %s - %s", self.host, err)
            self._connected = False
            return False

    async def disconnect(self):
        """Disconnect from the TCP server."""
        self._connected = False
        
        # Stop heartbeat task
        if self._heartbeat_task:
            self._heartbeat_task.cancel()
            try:
                await self._heartbeat_task
            except asyncio.CancelledError:
                pass
            self._heartbeat_task = None
        
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

        if self._writer:
            self._writer.close()
            try:
                await self._writer.wait_closed()
            except Exception:
                pass
            self._writer = None
            self._reader = None

        _LOGGER.info("Disconnected from Oupes power station")

    async def start_listening(self):
        """Start listening for data from the TCP server."""
        if self._task:
            return

        self._task = asyncio.create_task(self._listen_loop())

    async def _listen_loop(self):
        """Main listening loop with reconnection logic."""
        reconnect_delay = self._reconnect_delay

        while True:
            try:
                if not self._connected:
                    if await self.connect():
                        reconnect_delay = self._reconnect_delay
                    else:
                        _LOGGER.warning("Reconnection failed, retrying in %s seconds", reconnect_delay)
                        await asyncio.sleep(reconnect_delay)
                        reconnect_delay = min(reconnect_delay * 2, self._max_reconnect_delay)
                        continue

                # Listen for data
                await self._read_data()

            except asyncio.CancelledError:
                break
            except Exception as err:
                _LOGGER.error("Error in listen loop: %s", err)
                self._connected = False
                if self._writer:
                    self._writer.close()
                    self._writer = None
                    self._reader = None
                
                await asyncio.sleep(reconnect_delay)
                reconnect_delay = min(reconnect_delay * 2, self._max_reconnect_delay)

    async def _read_data(self):
        """Read and process data from the TCP stream."""
        if not self._reader:
            return

        try:
            while self._connected:
                try:
                    # Read line-delimited JSON data with 60 second timeout
                    line = await asyncio.wait_for(self._reader.readline(), timeout=60.0)
                    if not line:
                        _LOGGER.warning("Connection closed by server")
                        self._connected = False
                        break

                    try:
                        # Decode and parse JSON data
                        data_str = line.decode('utf-8').strip()
                        if data_str:
                            raw_data = json.loads(data_str)
                            _LOGGER.debug("Received raw data: %s", raw_data)
                            
                            # Process Oupes data format
                            processed_data = self._process_oupes_data(raw_data)
                            if processed_data:
                                # Call the callback with the processed data
                                if self.data_callback:
                                    self.data_callback(processed_data)
                                
                    except json.JSONDecodeError as err:
                        _LOGGER.warning("Failed to parse JSON data: %s - %s", data_str, err)
                    except Exception as err:
                        _LOGGER.error("Error processing data: %s", err)

                except asyncio.TimeoutError:
                    _LOGGER.warning("No data received for 60 seconds, reconnecting...")
                    self._connected = False
                    break

        except Exception as err:
            _LOGGER.error("Error reading data: %s", err)
            self._connected = False

    def _process_oupes_data(self, raw_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Process Oupes data format and convert to sensor data."""
        try:
            # Check if this is a valid Oupes message with cmd=10 (data message)
            if raw_data.get("cmd") != 10:
                _LOGGER.debug("Ignoring non-data message: cmd=%s", raw_data.get("cmd"))
                return None
            
            msg = raw_data.get("msg", {})
            attr_list = msg.get("attr", [])
            data_dict = msg.get("data", {})
            
            if not attr_list or not data_dict:
                _LOGGER.debug("No attr or data in message")
                return None
            
            # Import here to avoid circular import
            from .const import ATTR_MAPPING
            
            processed_data = {}
            
            # Process each attribute in the message
            for attr_id in attr_list:
                attr_str = str(attr_id)
                if attr_str in data_dict and attr_id in ATTR_MAPPING:
                    sensor_key = ATTR_MAPPING[attr_id]
                    raw_value = data_dict[attr_str]
                if sensor_key and raw_value is not None:
                    # Convert the value based on sensor type
                    processed_value = self._convert_sensor_value(sensor_key, raw_value)
                    processed_data[sensor_key] = processed_value
                    
                    # Special handling for switch_status - extract individual switch states
                    if sensor_key == "switch_status":
                        dc_switch = bool(raw_value & 0b010)  # Bit 2
                        ac_switch = bool(raw_value & 0b100)  # Bit 3
                        processed_data["dc_switch_status"] = dc_switch
                        processed_data["ac_switch_status"] = ac_switch
                        _LOGGER.debug("Decoded switch status: DC=%s, AC=%s", dc_switch, ac_switch)
                    
                    _LOGGER.debug("Mapped attr %s -> %s: %s", attr_id, sensor_key, processed_value)
            
            return processed_data
            
        except Exception as err:
            _LOGGER.error("Error processing Oupes data: %s", err)
            return None

    def _convert_sensor_value(self, sensor_key: str, raw_value: int) -> any:
        """Convert raw sensor value based on sensor type."""
        try:
            # Import here to avoid circular import
            from .const import BINARY_SENSOR_TYPES
            
            # Convert based on sensor type
            if sensor_key == "battery_temp_f":
                # Convert from Fahrenheit * 10 to Fahrenheit (e.g., 878 -> 87.8°F)
                return round(raw_value / 10.0, 1)
            elif sensor_key == "switch_status":
                # Decode 3-bit switch status and return descriptive text
                dc_switch = bool(raw_value & 0b010)  # Bit 2
                ac_switch = bool(raw_value & 0b100)  # Bit 3
                return f"DC: {'On' if dc_switch else 'Off'}, AC: {'On' if ac_switch else 'Off'}"
            elif sensor_key in BINARY_SENSOR_TYPES:
                # Convert to boolean for binary sensors
                if sensor_key == "fast_charging_status":
                    return bool(raw_value == 1)
                else:
                    return bool(raw_value)
            else:
                # Return raw value for other sensors
                return raw_value
                
        except Exception as err:
            _LOGGER.warning("Error converting value for %s: %s", sensor_key, err)
            return raw_value

    @property
    def is_connected(self) -> bool:
        """Return True if connected to the server."""
        return self._connected

    async def send_command(self, command: str) -> bool:
        """Send a command to the power station."""
        if not self._writer or not self._connected:
            _LOGGER.warning("Cannot send command - not connected")
            return False

        try:
            self._writer.write(f"{command}\n".encode('utf-8'))
            await self._writer.drain()
            _LOGGER.debug("Sent command: %s", command)
            return True
        except Exception as err:
            _LOGGER.error("Error sending command: %s", err)
            return False

    async def _send_heartbeat(self):
        """Send periodic heartbeat packets to keep connection alive."""
        while self._connected:
            try:
                # Wait 10 seconds between heartbeats
                await asyncio.sleep(10)
                
                if not self._connected:
                    break
                
                # Create heartbeat message
                heartbeat_msg = {
                    "cmd": 3,
                    "pv": 0,
                    "sn": str(int(time.time() * 1000)),
                    "msg": {
                        "data": {"84": 1},
                        "attr": [84]
                    }
                }
                
                # Send heartbeat
                message = json.dumps(heartbeat_msg)
                success = await self.send_command(message)
                
                if success:
                    _LOGGER.debug("Sent heartbeat packet")
                else:
                    _LOGGER.warning("Failed to send heartbeat packet")
                    self._connected = False
                    break
                    
            except asyncio.CancelledError:
                break
            except Exception as err:
                _LOGGER.error("Error in heartbeat loop: %s", err)
                self._connected = False
                break
