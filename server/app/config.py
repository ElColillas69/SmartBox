import os

from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))


def _require(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required setting {name} (see server/.env.example)")
    return value


SESSION_SECRET = _require("SESSION_SECRET")
DATA_ENCRYPTION_KEY = _require("DATA_ENCRYPTION_KEY")
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./drybox.db")

MQTT_HOST = os.getenv("MQTT_HOST", "localhost")
MQTT_PORT = int(os.getenv("MQTT_PORT", "8883"))
MQTT_USERNAME = os.getenv("MQTT_USERNAME", "")
MQTT_PASSWORD = os.getenv("MQTT_PASSWORD", "")
MQTT_CA_CERTS = os.getenv("MQTT_CA_CERTS") or None
MQTT_TLS = os.getenv("MQTT_TLS", "1") == "1"
MQTT_ENABLED = os.getenv("MQTT_ENABLED", "1") == "1"

HUMIDITY_MAX = float(os.getenv("HUMIDITY_MAX", "55"))
TEMP_MAX = float(os.getenv("TEMP_MAX", "28"))
COOKIE_PRESENT_PRESSURE = float(os.getenv("COOKIE_PRESENT_PRESSURE", "10"))
LEVEL_FULL_PRESSURE = float(os.getenv("LEVEL_FULL_PRESSURE", "40"))

COOKIE_SECURE = os.getenv("COOKIE_SECURE", "1") == "1"