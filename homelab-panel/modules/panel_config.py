"""Compare the active panel settings with the ones this version uses."""

from modules.panel_mqtt import STATUS_TOPIC_KEYS

CONFIG_SETTINGS = {
    "WOL_BROADCAST", "WEB_SERVER_CONFIG", "STATE_CACHE_CONFIG", "MQTT_CONFIG",
    "HOME_ASSISTANT_CONFIG", "WEB_AUTH_CONFIG", "MQTT_ONLINE_TTL_SECONDS",
    "STATUS_MONITOR_INTERVAL_SECONDS", "PAGE_REFRESH_SECONDS", "PANEL_HISTORY_MAX_ENTRIES",
    "PANEL_JOB_MAX_ENTRIES", "DASHBOARD_JOB_PAGE_SIZE",
}
DEVICE_SETTINGS = {"REMOTE_DEVICES", "LOCAL_SERVER"}

# A nested dictionary describes a group, a list with one entry a list of groups.
# WEB_SERVER_CONFIG and STATE_CACHE_CONFIG check their own names.
CONFIG_KEYS = {
    "MQTT_CONFIG": dict.fromkeys((
        "host", "port", "keepalive", "user", "pass", "qos",
        "client_id_panel_status", "panel_control_topic", "log_payloads")),
    "HOME_ASSISTANT_CONFIG": dict.fromkeys((
        "enabled", "discovery_prefix", "state_prefix", "availability_topic",
        "status_topic", "status_online_payload", "qos", "retain")),
    "WEB_AUTH_CONFIG": dict.fromkeys((
        "enabled", "username", "password", "secret_key", "session_cookie_secure")),
}
REMOTE_DEVICE_KEYS = {
    "title": None,
    "expected_state_default": None,
    "wol": {
        **dict.fromkeys(("enabled", "label", "mac", "ip", "confirm")),
        "retry": dict.fromkeys(("enabled", "interval_seconds", "max_attempts", "wait_for_mqtt_seconds")),
    },
    "status": dict.fromkeys(STATUS_TOPIC_KEYS),
    "confirmation": dict.fromkeys(("shutdown_timeout_seconds", "reboot_timeout_seconds")),
    "mqtt_controls": {
        "title": None,
        "topic": None,
        "buttons": [dict.fromkeys((
            "id", "label", "payload", "category", "confirmation", "job_timeout_seconds",
            "color", "icon", "confirm"))],
    },
}
LOCAL_SERVER_KEYS = {
    "title": None,
    "name": None,
    "buttons": [dict.fromkeys(("id", "label", "script", "color", "icon", "confirm"))],
}


def unknown_keys(value, known, path):
    """List the full names of keys in value, at any depth, that this version does not use."""
    if isinstance(known, list):
        items = value if isinstance(value, list) else []
        return [name for index, item in enumerate(items)
                for name in unknown_keys(item, known[0], f"{path}[{index}]")]
    if not isinstance(known, dict) or not isinstance(value, dict):
        return []
    found = []
    for key, item in value.items():
        name = f"{path}[{key!r}]"
        found += unknown_keys(item, known[key], name) if key in known else [name]
    return found


def check_settings(config, devices) -> None:
    """Stop with one clear error when settings are missing or not used by this version.

    An ignored name is dangerous: a typo or a removed protection would otherwise look active.
    """
    problems = [f"config.py: {name} is missing" for name in sorted(CONFIG_SETTINGS - vars(config).keys())]
    problems += [f"devices.py: {name} is missing" for name in sorted(DEVICE_SETTINGS - vars(devices).keys())]
    problems += [f"config.py: {name} is not used by this version" for name in sorted(vars(config))
                 if name.isupper() and not name.startswith("_") and name not in CONFIG_SETTINGS]
    for name, known in CONFIG_KEYS.items():
        problems += [f"config.py: {key} is not used by this version"
                     for key in unknown_keys(getattr(config, name, None), known, name)]
    remote_devices = getattr(devices, "REMOTE_DEVICES", None)
    found = unknown_keys(getattr(devices, "LOCAL_SERVER", None), LOCAL_SERVER_KEYS, "LOCAL_SERVER")
    for device_id, device in (remote_devices.items() if isinstance(remote_devices, dict) else ()):
        found += unknown_keys(device, REMOTE_DEVICE_KEYS, f"REMOTE_DEVICES[{device_id!r}]")
    problems += [f"devices.py: {key} is not used by this version" for key in found]
    if problems:
        raise ValueError("Homelab Panel did not start, because the settings do not fit this version:\n- "
                         + "\n- ".join(problems)
                         + "\nCompare your files in homelab-panel/configs/ with the example files there."
                           " Your own helper names in config.py must be lowercase or start with '_'.")
