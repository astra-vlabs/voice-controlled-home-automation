"""Flask server for the Smart Home system.

The Flutter app sends either:
  - an exact button command  -> {"command": "LIGHT_ON"}
  - recognized speech text    -> {"text": "turn on the lights"}

This server "recognizes" the intent (reusing map_intent from app.py for the
speech case) and "executes" it by forwarding the canonical command to the
Arduino over serial (reusing send_command from app.py). The Arduino-side code
and the CLI in app.py are unchanged.

Run:
    pip install flask flask-cors pyserial
    python main.py
Then point the Flutter app at  http://<this-machine-ip>:5000

Env vars:
    SMART_HOME_PORT      preferred serial port (e.g. COM5). Auto-detected if unset.
    SMART_HOME_SIMULATE  set to 1/true to run without an Arduino (echoes commands).
"""

import os
import time
import threading

import serial
import serial.tools.list_ports
from flask import Flask, request, jsonify
from flask_cors import CORS

from app import map_intent, send_command, COMMANDS, choose_port

server = Flask(__name__)
CORS(server)  # allow the mobile app (different origin) to call us

BAUD = 115200
SIMULATE = os.environ.get("SMART_HOME_SIMULATE", "").lower() in ("1", "true", "yes")

# Single shared serial connection, guarded by a lock since Flask handles
# requests on multiple threads and the Arduino link is not reentrant.
_serial = None
_port = None
_lock = threading.Lock()


# ---------------------------------------------------------------------------
# Serial connection management
# ---------------------------------------------------------------------------
def open_serial(port):
    global _serial, _port
    close_serial()
    s = serial.Serial(port, BAUD, timeout=1)
    time.sleep(2)  # Arduino resets when the port opens
    _serial, _port = s, port
    return s


def close_serial():
    global _serial, _port
    if _serial is not None:
        try:
            _serial.close()
        except Exception:
            pass
    _serial, _port = None, None


def available_ports():
    return list(serial.tools.list_ports.comports())


def auto_connect():
    """Connect to SMART_HOME_PORT if set/present, else the only port if unique."""
    if SIMULATE:
        return None
    devices = [p.device for p in available_ports()]
    preferred = os.environ.get("SMART_HOME_PORT")
    if preferred and preferred in devices:
        return open_serial(preferred)
    if len(devices) == 1:
        return open_serial(devices[0])
    return None  # ambiguous or none — caller must POST /connect


def ensure_connected():
    if _serial is not None:
        return True
    return auto_connect() is not None


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@server.get("/health")
def health():
    return jsonify(
        ok=True,
        connected=_serial is not None,
        port=_port,
        simulate=SIMULATE,
        commands=sorted(COMMANDS),
    )


@server.get("/ports")
def ports():
    return jsonify(ports=[
        {"device": p.device, "description": p.description}
        for p in available_ports()
    ])


@server.post("/connect")
def connect():
    data = request.get_json(silent=True) or {}
    port = (data.get("port") or "").strip()
    if not port:
        return jsonify(ok=False, error="missing 'port'"), 400
    try:
        open_serial(port)
    except Exception as e:
        return jsonify(ok=False, error=str(e)), 500
    return jsonify(ok=True, port=_port)


@server.post("/command")
def command():
    """Accept a button command or recognized speech text, then execute it."""
    data = request.get_json(silent=True) or {}
    raw_cmd = (data.get("command") or "").strip().upper()
    text = (data.get("text") or "").strip()

    # Resolve to a canonical command.
    if raw_cmd:
        if raw_cmd not in COMMANDS:
            return jsonify(ok=False, error=f"unknown command '{raw_cmd}'"), 400
        cmd, source = raw_cmd, "button"
    elif text:
        cmd = map_intent(text)
        source = "voice"
        if cmd is None:
            return jsonify(ok=False, recognized=text,
                           error="could not map speech to a command"), 422
    else:
        return jsonify(ok=False, error="provide 'command' or 'text'"), 400

    # Execute.
    if SIMULATE:
        return jsonify(ok=True, command=cmd, source=source,
                       recognized=text or None, reply=[f"[sim] {cmd}"])

    if not ensure_connected():
        return jsonify(ok=False, command=cmd,
                       error="no serial connection; GET /ports then POST /connect"), 503

    try:
        with _lock:
            replies = send_command(_serial, cmd)
    except Exception as e:
        close_serial()  # drop a dead link so the next call can reconnect
        return jsonify(ok=False, command=cmd, error=f"serial error: {e}"), 500

    return jsonify(ok=True, command=cmd, source=source,
                   recognized=text or None, reply=replies)


def startup_connect():
    """Before the server starts, list serial ports and let the user pick one.

    Honors SMART_HOME_PORT (no prompt) and SMART_HOME_SIMULATE (no Arduino).
    If the user can't connect now, the server still starts — the port can be
    set later via POST /connect.
    """
    if SIMULATE:
        print("SIMULATE mode: no serial connection.")
        return
    if os.environ.get("SMART_HOME_PORT"):
        if auto_connect() is not None:
            print(f"Connected to {_port}.")
            return
        print(f"Could not open SMART_HOME_PORT; choose a port instead.")

    try:
        port = choose_port()  # prints the list and prompts for a selection
    except SystemExit:
        print("No serial ports found. Starting server anyway; "
              "use POST /connect once the Arduino is plugged in.")
        return

    try:
        open_serial(port)
        print(f"Connected to {port}.")
    except Exception as e:
        print(f"Could not open {port}: {e}\n"
              "Starting server anyway; use POST /connect to retry.")


if __name__ == "__main__":
    startup_connect()
    # host=0.0.0.0 so a phone on the same Wi-Fi can reach the server.
    print("\nStarting server on http://0.0.0.0:5000  (Ctrl+C to stop)")
    server.run(host="0.0.0.0", port=5000)
