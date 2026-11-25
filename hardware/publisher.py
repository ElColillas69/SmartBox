import json
import os
import ssl
import sys
import time
from datetime import datetime, timezone

import paho.mqtt.client as mqtt
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))

DEVICE_ID = os.environ["DEVICE_ID"]
BASE = f"drybox/{DEVICE_ID}"
SIMULATE = os.getenv("SIMULATE", "0") == "1"
interval = int(os.getenv("PUBLISH_INTERVAL", "10"))
HUMIDITY_ALARM = float(os.getenv("HUMIDITY_ALARM", "60"))  # local buzzer alarm, works even offline


def build_hardware():
    if SIMULATE:
        from sensors import SimulatedBuzzer, SimulatedDHT22, SimulatedFSR

        return SimulatedDHT22(), SimulatedFSR(), SimulatedBuzzer()
    from sensors import BuzzerOut, DHT22Sensor, FSRSensor

    return (
        DHT22Sensor(int(os.getenv("DHT_PIN", "4"))),
        FSRSensor(int(os.getenv("FSR_CHANNEL", "0"))),
        BuzzerOut(int(os.getenv("BUZZER_PIN", "17"))),
    )


def main():
    global interval
    dht, fsr, buzzer = build_hardware()

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=DEVICE_ID)
    client.username_pw_set(os.environ["MQTT_USERNAME"], os.environ["MQTT_PASSWORD"])
    if os.getenv("MQTT_TLS", "1") == "1":
        client.tls_set(ca_certs=os.getenv("MQTT_CA_CERTS") or None,
                       tls_version=ssl.PROTOCOL_TLS_CLIENT)
    client.will_set(f"{BASE}/status", "offline", qos=1, retain=True)

    def on_connect(c, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            print("Connect failed:", reason_code, file=sys.stderr)
            return
        print("Connected to broker")
        c.publish(f"{BASE}/status", "online", qos=1, retain=True)
        c.subscribe(f"{BASE}/cmd", qos=1)

    def on_message(c, userdata, msg):
        global interval
        try:
            cmd = json.loads(msg.payload)
        except ValueError:
            return
        action = cmd.get("action")
        if action == "buzz":
            buzzer.beep(0.3, 3)  # "find my box" from the dashboard
        elif action == "interval":
            interval = max(2, min(3600, int(cmd.get("value", interval))))
            print("Interval now", interval)

    client.on_connect = on_connect
    client.on_message = on_message
    client.reconnect_delay_set(1, 60)
    client.connect(os.environ["MQTT_HOST"], int(os.getenv("MQTT_PORT", "8883")), keepalive=60)
    client.loop_start()

    try:
        while True:
            try:
                temp, hum = dht.read()
                pressure = fsr.read()
                payload = {
                    "device_id": DEVICE_ID,
                    "ts": datetime.now(timezone.utc).isoformat(),
                    "temperature": temp,
                    "humidity": hum,
                    "pressure": pressure,
                }
                client.publish(f"{BASE}/telemetry", json.dumps(payload), qos=1)
                print(payload)
                if hum > HUMIDITY_ALARM:
                    buzzer.beep(0.5, 2)  # edge alarm: cookies going soft
            except RuntimeError as e:
                print("Sensor error:", e, file=sys.stderr)
            time.sleep(interval)
    except KeyboardInterrupt:
        pass
    finally:
        client.publish(f"{BASE}/status", "offline", qos=1, retain=True).wait_for_publish(2)
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()