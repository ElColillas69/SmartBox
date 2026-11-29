# Dry box hardware (Raspberry Pi Zero)

## Quick start
```bash
cd ~/drybox/hardware
source venv/bin/activate
sudo pigpiod
python3 main.py
```

## Wiring

| Part | Pi pin | GPIO | Notes |
|------|--------|------|-------|
| DHT22 data | 7 | GPIO 4 | Temperature and humidity |
| MCP3008 (SPI) | 19, 21, 23, 24 | GPIO 10, 9, 11, 8 | Reads the FSR402 on channel 0 |
| Buzzer | 13 | GPIO 27 | Humidity alarm and "Beep buzzer" from the dashboard |

## Testing parts on their own
```bash
python3 sensors/fsr402.py
python3 sensors/dht22.py
python3 actuators/buzzer.py
```