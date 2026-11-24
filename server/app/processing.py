from . import config

_state: dict[str, dict] = {}


def analyse(data: dict) -> dict:
    pressure = float(data.get("pressure", 0))
    humidity = float(data.get("humidity", 0))
    temp = float(data.get("temperature", 0))
    present = pressure >= config.COOKIE_PRESENT_PRESSURE
    if not present:
        level = "empty"
    elif pressure < config.LEVEL_FULL_PRESSURE:
        level = "running low"
    else:
        level = "full"
    return {
        "cookies_present": present,
        "level": level,
        "too_humid": humidity > config.HUMIDITY_MAX,
        "too_hot": temp > config.TEMP_MAX,
    }


def events_for(device_id: str, data: dict, result: dict) -> list[tuple[str, str]]:
    """Compare with the previous state and return (kind, message) pairs for changes."""
    prev = _state.get(device_id)
    if prev and prev["too_humid"] and data["humidity"] > config.HUMIDITY_MAX - 2:
        result["too_humid"] = True
    _state[device_id] = result
    if prev is None:
        return []
    events = []
    if result["cookies_present"] and not prev["cookies_present"]:
        events.append(("cookies_in", f"Cookies added (pressure {data['pressure']}%)"))
    elif prev["cookies_present"] and not result["cookies_present"]:
        events.append(("cookies_out", "Box is empty"))
    if result["too_humid"] and not prev["too_humid"]:
        events.append(("humid", f"Humidity high: {data['humidity']}% (max {config.HUMIDITY_MAX}%)"))
    elif prev["too_humid"] and not result["too_humid"]:
        events.append(("humid_ok", f"Humidity back to normal: {data['humidity']}%"))
    if result["too_hot"] and not prev["too_hot"]:
        events.append(("hot", f"Temperature high: {data['temperature']} C"))
    return events


def validate(data: dict) -> dict:
    """Reject anything that is not a sane reading (never trust the network)."""
    out = {
        "temperature": float(data["temperature"]),
        "humidity": float(data["humidity"]),
        "pressure": float(data["pressure"]),
        "ts": str(data.get("ts", ""))[:40],
    }
    if not (-40 <= out["temperature"] <= 85 and 0 <= out["humidity"] <= 100 and 0 <= out["pressure"] <= 100):
        raise ValueError("reading out of range")
    return out