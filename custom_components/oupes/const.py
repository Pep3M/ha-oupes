"""Constants for the Oupes integration."""

DOMAIN = "oupes"

# Configuration keys
CONF_HOST = "host"
CONF_SCAN_INTERVAL = "scan_interval"

# Default values
OUPES_TCP_PORT = 5555  # Updated to match real Oupes TCP port
OUPES_UDP_PORT = 6095

# Device information
MANUFACTURER = "Oupes"

MODEL_MAPPING = {
    "pba1j6": "Oupes Exodus 1500",
    "O44A5o": "Oupes Mega 1",
}

# Attribute ID to sensor mapping (based on observed data)
ATTR_MAPPING = {
    1: "switch_status",         # 3-bit switch status: bit 1 (unknown), bit 2 (DC), bit 3 (AC)
    3: "battery_level",         # Battery percentage (81 in data)
    4: "total_output_power",    # Total output wattage
    5: "ac_output_power",       # AC output wattage
    6: "dc_12v_output_power",   # 12V DC output wattage
    7: "pd_output_power",       # Power delivery output wattage
    8: "usb_output_power",      # USB output wattage
    21: "total_input_power",    # Total input wattage
    22: "ac_input_power",       # AC input wattage
    23: "pv_input_power",       # Photovoltaic input wattage
    30: "remaining_time",       # Remaining time in minutes
    32: "battery_temp_f",       # Battery temperature in Fahrenheit * 10
    105: "fast_charging_status", # Fast charging status (0=disabled, 1=enabled)
}

# Binary sensor types (boolean values)
BINARY_SENSOR_TYPES = {
    "fast_charging_status": {
        "name": "Fast Charging",
        "device_class": None,
        "icon": "mdi:lightning-bolt-circle",
    },
    "dc_switch_status": {
        "name": "DC Switch",
        "device_class": "power",
        "icon": "mdi:car-battery",
    },
    "ac_switch_status": {
        "name": "AC Switch", 
        "device_class": "power",
        "icon": "mdi:power-plug",
    },
}

# Regular sensor types (numeric/text values)
SENSOR_TYPES = {
    "switch_status": {
        "name": "Switch Status",
        "unit": None,
        "device_class": None,
        "state_class": None,
        "icon": "mdi:toggle-switch",
    },
    "battery_level": {
        "name": "Battery Level",
        "unit": "%",
        "device_class": "battery",
        "state_class": "measurement",
        "icon": "mdi:battery",
    },
    "total_output_power": {
        "name": "Total Output Power",
        "unit": "W",
        "device_class": "power",
        "state_class": "measurement",
        "icon": "mdi:flash",
    },
    "ac_output_power": {
        "name": "AC Output Power",
        "unit": "W",
        "device_class": "power",
        "state_class": "measurement",
        "icon": "mdi:power-plug",
    },
    "dc_12v_output_power": {
        "name": "12V DC Output Power",
        "unit": "W",
        "device_class": "power",
        "state_class": "measurement",
        "icon": "mdi:car-battery",
    },
    "pd_output_power": {
        "name": "Power Delivery Output Power",
        "unit": "W",
        "device_class": "power",
        "state_class": "measurement",
        "icon": "mdi:usb-c-port",
    },
    "usb_output_power": {
        "name": "USB Output Power",
        "unit": "W",
        "device_class": "power",
        "state_class": "measurement",
        "icon": "mdi:usb",
    },
    "total_input_power": {
        "name": "Total Input Power",
        "unit": "W",
        "device_class": "power",
        "state_class": "measurement",
        "icon": "mdi:flash-outline",
    },
    "ac_input_power": {
        "name": "AC Input Power",
        "unit": "W",
        "device_class": "power",
        "state_class": "measurement",
        "icon": "mdi:power-plug-outline",
    },
    "pv_input_power": {
        "name": "Solar Input Power",
        "unit": "W",
        "device_class": "power",
        "state_class": "measurement",
        "icon": "mdi:solar-power",
    },
    "remaining_time": {
        "name": "Remaining Time",
        "unit": "min",
        "device_class": "duration",
        "state_class": "measurement",
        "icon": "mdi:timer",
    },
    "battery_temp_f": {
        "name": "Battery Temperature",
        "unit": "°F",
        "device_class": "temperature",
        "state_class": "measurement",
        "icon": "mdi:thermometer",
    },
    "rssi": {
        "name": "Signal Strength",
        "unit": "dBm",
        "device_class": "signal_strength",
        "state_class": "measurement",
        "icon": "mdi:wifi-strength-2",
    },
}
