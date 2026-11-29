import os
import threading
import time

from gpiozero import PWMOutputDevice

TONE_HZ = int(os.getenv("BUZZER_TONE_HZ", "2000"))


class AlarmBuzzer:
    def __init__(self, pin: int = 27):
        self.buzzer = PWMOutputDevice(pin, frequency=TONE_HZ)
        self.ringing = False
        self._stop = threading.Event()
        self._thread = None

    def _beep_loop(self) -> None:
        while not self._stop.is_set():
            self.buzzer.value = 0.5
            if self._stop.wait(0.5):
                break
            self.buzzer.value = 0
            self._stop.wait(0.5)
        self.buzzer.value = 0

    def set(self, ringing: bool) -> None:
        if ringing and not self.ringing:
            self._stop.clear()
            self._thread = threading.Thread(target=self._beep_loop, daemon=True)
            self._thread.start()
        elif not ringing and self.ringing:
            self._stop.set()
            if self._thread:
                self._thread.join()
        self.ringing = ringing

    def close(self) -> None:
        self.set(False)
        self.buzzer.close()


if __name__ == "__main__":
    pin = int(os.getenv("BUZZER_PIN", "27"))
    buzzer = AlarmBuzzer(pin)
    print(f"Beeping the buzzer on GPIO {pin} for 5 seconds...")
    buzzer.set(True)
    time.sleep(5)
    buzzer.close()
    print("Done.")