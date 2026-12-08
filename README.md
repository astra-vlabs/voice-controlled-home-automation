# Voice-Controlled Home Automation System

Controls a light, a fan and a servo-driven door with typed commands, offline voice recognition on the PC,
or a Flutter mobile app. A microcontroller executes a fixed set of serial commands. The PC side runs either
an interactive CLI or a Flask server that the phone app talks to.

```
Flutter app (buttons / speech-to-text) ──HTTP──► main.py (Flask, :5000) ──┐
                                                                          ├──serial──► ESP32 (or Arduino Nano) ─► light, fan, door servo
app.py CLI (typed / Vosk offline voice) ─────────────────────────────────┘
```

## Command set

`LIGHT_ON`, `LIGHT_OFF`, `FAN_ON`, `FAN_OFF`, `DOOR_OPEN` (servo 180°), `DOOR_CLOSE` (servo 0°), one per
line. The ESP32 firmware also accepts `STATUS` and is case-insensitive.

Spoken or free-form text is mapped to a command by `map_intent()` in `app.py`. It finds a device word
(light/lights/lamp, fan, door) and an action word (on/open/start versus off/close/shut/stop), so phrases
such as "turn on the lights" or "please close the door" work.

## Components

| Path | Description |
|---|---|
| `Smart-Home-ESP/Smart-Home-ESP.ino` | **Current firmware** (ESP32, 115200 baud): relay module for light and fan (active-LOW) and a door servo (ESP32Servo) |
| `Smart-Home/Smart-Home.ino` | Earlier Arduino Nano firmware (9600 baud): LED, transistor-switched fan, SG90 servo. Wiring in `docs/wiring.md` |
| `app.py` | Interactive CLI: choose a COM port, type commands, `say` for one voice command, `listen` for continuous voice mode (Vosk, offline) |
| `main.py` | Flask bridge for the mobile app (reuses `app.py`'s intent mapping and serial functions) |
| `serial_check.py` | Diagnostic that tries common baud rates and prints the board's boot banner |
| `smart_home_app/` | Flutter app: login, control buttons, on-device speech-to-text, settings (server URL, credentials) |
| `vosk-model-small-en-us-0.15/` | Offline English speech model used by `app.py` |
| `docs/` | Project report, chapters 4–5, user guide, Nano wiring |
| `release/smart-home-v2.apk` | Prebuilt Android app |

## Hardware

**ESP32 (current)**

| Signal | GPIO |
|---|---|
| Light relay (IN2) | 21 |
| Fan relay (IN1) | 18 |
| Door servo | 23 |

**Arduino Nano (earlier version)**: LED via 220 Ω on D7, fan via 2N3904 (1 kΩ base resistor) on D8, SG90
servo on D9.

> **Baud rate:** `app.py` and `main.py` open the port at **115200**, which matches the ESP32 firmware. To
> use the Nano sketch (9600 baud), change `baud` in `app.py` `main()` and `BAUD` in `main.py`, or change
> `Serial.begin()` in the sketch. `serial_check.py` shows which rate the board is using.

## Installation

1. **Firmware**: in the Arduino IDE, install the ESP32 board package and the **ESP32Servo** library, then
   upload `Smart-Home-ESP/Smart-Home-ESP.ino`. (For the Nano, the standard **Servo** library is needed.)
2. **Python**:

   ```bash
   pip install -r requirements.txt     # pyserial, flask, flask-cors, vosk, sounddevice
   ```

   The Vosk model is already included. Voice libraries are imported lazily, so typed commands work without
   them.
3. **Mobile app**:

   ```bash
   cd smart_home_app
   flutter pub get
   flutter run
   ```

## Usage

### CLI with voice

```bash
python app.py
```

Pick the serial port, then type a command, `say`, `listen`, or `exit`.

### Mobile app via the Flask bridge

```bash
python main.py               # http://0.0.0.0:5000
```

| Environment variable | Effect |
|---|---|
| `SMART_HOME_PORT` | Serial port to connect to without prompting |
| `SMART_HOME_SIMULATE=1` | Run without hardware (commands are echoed as `[sim]`) |

Without `SMART_HOME_PORT`, the bridge lists the serial ports and asks you to choose one. If no port can be
opened, the server still starts, and you can connect later with `POST /connect`.

| Endpoint | Purpose |
|---|---|
| `GET /health` | Connection status, port, command list, simulate flag |
| `GET /ports` | Available serial ports |
| `POST /connect` `{"port": "COM5"}` | Connect to a port |
| `POST /command` `{"command": "LIGHT_ON"}` or `{"text": "turn on the fan"}` | Execute a command or recognised speech |

In the app, open **Settings** and set the server URL. The default is `http://10.0.2.2:5000` (Android
emulator). On a phone, use `http://<PC-LAN-IP>:5000`. The app login defaults to `admin` / `admin`, and
the credentials can be changed in Settings. This login is local to the app only.

## Diagnostics

```bash
python serial_check.py       # close app.py/main.py and the Serial Monitor first
```
