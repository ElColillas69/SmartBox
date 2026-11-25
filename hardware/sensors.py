import math
import random
import threading
import time


class DHT22Sensor:
    def __init__(self, pin: int):
        import board  # Adafruit Blinka maps GPIO numbers to board pins
        import adafruit_dht

        self._dht = adafruit_dht.DHT22(getattr(board, f"D{pin}"), use_pulseio=False)

    def read(self):
        """Return (temperature_c, humidity_pct). The DHT22 often fails a read, so retry."""
        for _ in range(5):
            try:
                t = self._dht.temperature
                h = self._dht.humidity
                if t is not None and h is not None:
                    return round(t, 1), round(h, 1)
            except RuntimeError:
                pass  # checksum / timing error, normal for DHT sensors
            time.sleep(2)
        raise RuntimeError("DHT22 read failed 5 times")


class FSRSensor:
    """FSR402 read through MCP3008 channel `channel` over SPI0 (CE0)."""

    def __init__(self, channel: int):
        from gpiozero import MCP3008

        self._adc = MCP3008(channel=channel)

    def read(self) -> float:
        # gpiozero gives 0.0-1.0; average 10 samples to smooth noise
        value = sum(self._adc.value for _ in range(10)) / 10
        return round(value * 100, 1)


class BuzzerOut:
    def __init__(self, pin: int):
        from gpiozero import Buzzer

        self._buzzer = Buzzer(pin)

    def beep(self, seconds: float = 1.0, times: int = 1):
        def run():
            for _ in range(times):
                self._buzzer.on()
                time.sleep(seconds)
                self._buzzer.off()
                time.sleep(0.2)
        threading.Thread(target=run, daemon=True).start()


class SimulatedDHT22:
    def read(self):
        t = 21 + 1.5 * math.sin(time.time() / 600) + random.uniform(-0.2, 0.2)
        h = 45 + 10 * math.sin(time.time() / 900) + random.uniform(-1, 1)
        return round(t, 1), round(h, 1)


class SimulatedFSR:
    def read(self) -> float:
        # cookies "in the box" for 5 minutes out of every 10, slowly eaten
        minute = int(time.time() // 60) % 10
        if minute < 5:
            return round(max(0.0, 70 - minute * 10 + random.uniform(-2, 2)), 1)
        return round(random.uniform(0, 2), 1)


class SimulatedBuzzer:
    def beep(self, seconds: float = 1.0, times: int = 1):
        print(f"BEEP x{times}")