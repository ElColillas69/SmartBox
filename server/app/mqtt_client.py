import json
import logging
import ssl

import paho.mqtt.client as mqtt

from . import config, processing
from .db import Device, Event, Reading, SessionLocal, utcnow

log = logging.getLogger("drybox.mqtt")
client: mqtt.Client | None = None


def handle_message(topic: str, payload: bytes):
    parts = topic.split("/")
    if len(parts) != 3 or parts[0] != "drybox":
        return
    device_id, kind = parts[1], parts[2]
    with SessionLocal() as db:
        device = db.get(Device, device_id)
        if device is None:
            log.warning("Ignoring message from unregistered device %s", device_id)
            return
        if kind == "status":
            online = payload.decode(errors="ignore") == "online"
            if online != device.online:
                db.add(Event(device_id=device_id, kind="online" if online else "offline",
                             message="Device connected" if online else "Device went offline"))
            device.online = online
            device.last_seen = utcnow()
        elif kind == "telemetry":
            try:
                data = processing.validate(json.loads(payload))
            except (ValueError, KeyError, TypeError) as e:
                log.warning("Bad telemetry from %s: %s", device_id, e)
                return
            result = processing.analyse(data)
            reading = Reading(device_id=device_id)
            reading.set_data({**data, **result})
            db.add(reading)
            for ev_kind, msg in processing.events_for(device_id, data, result):
                db.add(Event(device_id=device_id, kind=ev_kind, message=msg))
            device.online = True
            device.last_seen = utcnow()
        db.commit()


def _on_connect(c, userdata, flags, reason_code, properties):
    if reason_code.is_failure:
        log.error("MQTT connect failed: %s", reason_code)
        return
    log.info("MQTT connected")
    c.subscribe([("drybox/+/telemetry", 1), ("drybox/+/status", 1)])


def _on_message(c, userdata, msg):
    try:
        handle_message(msg.topic, msg.payload)
    except Exception:  # never let one bad message kill the network thread
        log.exception("Error handling %s", msg.topic)


def start():
    global client
    if not config.MQTT_ENABLED:
        return
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="drybox-server")
    client.username_pw_set(config.MQTT_USERNAME, config.MQTT_PASSWORD)
    if config.MQTT_TLS:
        client.tls_set(ca_certs=config.MQTT_CA_CERTS, tls_version=ssl.PROTOCOL_TLS_CLIENT)
    client.on_connect = _on_connect
    client.on_message = _on_message
    client.reconnect_delay_set(1, 30)
    client.connect_async(config.MQTT_HOST, config.MQTT_PORT, keepalive=60)
    client.loop_start()


def stop():
    if client:
        client.loop_stop()
        client.disconnect()


def send_command(device_id: str, command: dict) -> bool:
    if client is None or not client.is_connected():
        return False
    client.publish(f"drybox/{device_id}/cmd", json.dumps(command), qos=1)
    return True