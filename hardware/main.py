"""Smart cookie dry box: runs on the Pi Zero.

Reads the FSR402 (pressure on the floor of the box, through the MCP3008) every
FSR402_INTERVAL_SECONDS and the DHT22 every DHT22_INTERVAL_SECONDS. Every
PUBLISH_EVERY_SECONDS, and straight away when cookies are put in or taken out,
it PUBLISHES a reading to
    drybox/<DEVICE_ID>/telemetry   {"temperature", "humidity", "pressure", "ts"}
and it SUBSCRIBES to
    drybox/<DEVICE_ID>/cmd         {"action": "buzz"} or {"action": "interval", "value": 30}
It also says "online"/"offline" on drybox/<DEVICE_ID>/status (offline is the Last Will).

The buzzer rings on its own while humidity is above HUMIDITY_ALARM_PERCENT, so the
alarm still works if the internet is down.

Setup on the Pi (once):
    sudo systemctl enable --now pigpiod        # the DHT22 code needs the pigpio daemon
    pip install -r requirements.txt
    cp .env.example .env                       # then fill in the broker details
    python main.py
"""
import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import paho.mqtt.client as mqtt
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

from actuators.buzzer import AlarmBuzzer  # noqa: E402
from sensors.dht22 import DHT22Sensor     # noqa: E402
from sensors.fsr402 import FSR402         # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
log = logging.getLogger("drybox-pi")

DEVICE_ID = os.getenv("DEVICE_ID", "drybox-01")
FSR402_INTERVAL = float(os.getenv("FSR402_INTERVAL_SECONDS", "2"))
DHT22_INTERVAL = float(os.getenv("DHT22_INTERVAL_SECONDS", "10"))
publish_every = float(os.getenv("PUBLISH_EVERY_SECONDS", "10"))
HUMIDITY_ALARM = float(os.getenv("HUMIDITY_ALARM_PERCENT", "60"))
# Same threshold as the server uses for "cookies inside" (COOKIE_PRESENT_PRESSURE)
COOKIES_THRESHOLD = float(os.getenv("COOKIES_THRESHOLD_PERCENT", "10"))

TELEMETRY = f"drybox/{DEVICE_ID}/telemetry"
COMMANDS = f"drybox/{DEVICE_ID}/cmd"
STATUS = f"drybox/{DEVICE_ID}/status"


def get_timestamp():
    return datetime.now(timezone.utc).isoformat()


def main() -> None:
    global publish_every
    fsr = FSR402(channel=0)
    dht = DHT22Sensor()
    buzzer = AlarmBuzzer(int(os.getenv("BUZZER_PIN", "27")))
    beep_until = 0.0  # the dashboard's "Beep buzzer" button rings it until this time

    def on_connect(client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            log.error("Broker refused the connection: %s", reason_code)
            return
        log.info("Connected as %s", DEVICE_ID)
        client.subscribe(COMMANDS, qos=1)              # (re)subscribe after every reconnect
        client.publish(STATUS, "online", qos=1, retain=True)

    def on_message(client, userdata, msg):
        nonlocal beep_until
        global publish_every
        try:
            command = json.loads(msg.payload)
            action = command["action"]
            if action == "buzz":
                beep_until = time.monotonic() + 3
                log.info("Command: buzz")
            elif action == "interval":
                publish_every = max(2.0, min(3600.0, float(command["value"])))
                log.info("Command: publish every %s s", publish_every)
        except (ValueError, KeyError, TypeError) as err:
            log.warning("Ignored bad command %r: %s", msg.payload, err)

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=DEVICE_ID)
    client.username_pw_set(os.getenv("MQTT_USERNAME", DEVICE_ID), os.getenv("MQTT_PASSWORD"))
    if os.getenv("MQTT_TLS", "false").lower() == "true":
        client.tls_set()
    # "Last will": if the Pi drops off without saying goodbye, the broker announces it.
    client.will_set(STATUS, "offline", qos=1, retain=True)
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect_async(os.environ["MQTT_HOST"], int(os.getenv("MQTT_PORT", "1883")))
    client.loop_start()

    latest_dht = None          # {"temperature_c": .., "humidity_percent": ..}
    cookies_inside = None
    pressure_percent = 0.0
    now = time.monotonic()
    next_fsr = next_dht = next_publish = now

    try:
        log.info("Dry box controller started (FSR402 + DHT22 + buzzer)")
        while True:
            now = time.monotonic()

            if now >= next_dht:
                reading = dht.read()                   # None if the DHT22 read failed
                if reading is None:
                    log.warning("DHT22 read failed, keeping the last reading")
                else:
                    latest_dht = reading
                next_dht = now + DHT22_INTERVAL

            if now >= next_fsr:
                raw = fsr.read_raw()
                pressure_percent = round((raw / 1023) * 100, 2)
                was_inside = cookies_inside
                cookies_inside = pressure_percent >= COOKIES_THRESHOLD
                if was_inside is not None and cookies_inside != was_inside:
                    log.info("Cookies %s (pressure %s%%)", "in" if cookies_inside else "out", pressure_percent)
                    next_publish = now                 # tell the server straight away
                next_fsr = now + FSR402_INTERVAL

            if now >= next_publish and latest_dht is not None:
                payload = {
                    "ts": get_timestamp(),
                    "temperature": latest_dht["temperature_c"],
                    "humidity": latest_dht["humidity_percent"],
                    "pressure": pressure_percent,
                }
                client.publish(TELEMETRY, json.dumps(payload), qos=1)
                log.info("Published %s", payload)
                next_publish = now + publish_every

            too_humid = latest_dht is not None and latest_dht["humidity_percent"] > HUMIDITY_ALARM
            buzzer.set(too_humid or now < beep_until)

            time.sleep(0.1)
    except KeyboardInterrupt:
        log.info("Dry box controller stopped")
    finally:
        client.publish(STATUS, "offline", qos=1, retain=True)
        client.loop_stop()
        client.disconnect()
        buzzer.close()
        fsr.close()
        dht.close()
        log.info("Hardware connections closed")


if __name__ == "__main__":
    main()