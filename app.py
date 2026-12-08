import os
import sys
import json
import queue
import serial
import serial.tools.list_ports
import time

# ---- Voice (offline) dependencies ----
# pip install vosk sounddevice
# These are imported lazily inside listen_once() so the typed-command flow
# still works even if the voice libraries / model aren't installed yet.

# Folder of the downloaded Vosk model (next to this script by default).
MODEL_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "vosk-model-small-en-us-0.15",
)
SAMPLE_RATE = 16000          # Vosk small en model expects 16 kHz mono
LISTEN_TIMEOUT = 6.0         # max seconds to wait for a spoken command

# The fixed command set the Arduino understands (keep in sync with Smart-Home.ino).
COMMANDS = {
    "LIGHT_ON", "LIGHT_OFF",
    "FAN_ON", "FAN_OFF",
    "DOOR_OPEN", "DOOR_CLOSE",
}

# Cached Vosk model so we only load it from disk once.
_vosk_model = None


def list_ports():
    ports = serial.tools.list_ports.comports()
    if not ports:
        print("No serial ports found. Is the Arduino plugged in?")
        return []
    print("\nAvailable serial ports:")
    for i, p in enumerate(ports):
        print(f"  [{i}] {p.device} - {p.description}")
    return ports


def choose_port():
    ports = list_ports()
    if not ports:
        exit(1)

    while True:
        choice = input(f"\nSelect port [0-{len(ports)-1}]: ").strip()
        if choice.isdigit() and 0 <= int(choice) < len(ports):
            return ports[int(choice)].device
        print("Invalid choice, try again.")


def send_command(arduino, cmd):
    """Send a command over serial and return the Arduino's reply lines.

    Still prints replies so the CLI behaves as before; the returned list lets
    the Flask server (main.py) relay the device's response to the app.
    """
    arduino.write((cmd + "\n").encode())
    time.sleep(0.1)
    replies = []
    while arduino.in_waiting:
        line = arduino.readline().decode(errors="replace").strip()
        if line:
            replies.append(line)
            print(line)
    return replies


# ---------------------------------------------------------------------------
# Intent mapping: loose recognized speech -> one of the fixed Arduino commands.
# Keep this in sync with the command set in Smart-Home.ino.
# ---------------------------------------------------------------------------
def map_intent(text):
    """Map free-form recognized text to a fixed command, or None if unclear.

    Strategy: find a *device* word and an *action* word independently, then
    combine. This handles "turn on the lights", "fan off please",
    "please close the door" etc. without an exhaustive phrase table.
    """
    if not text:
        return None
    t = " " + text.lower().strip() + " "

    # Which device is being addressed?
    if any(w in t for w in (" light", " lights", " lamp")):
        device = "LIGHT"
    elif " fan" in t:
        device = "FAN"
    elif " door" in t:
        device = "DOOR"
    else:
        return None

    # Which action? Order matters: check "off"/"close" before "on"/"open"
    # so "turn off" isn't caught by a bare "on" substring.
    turn_off = any(w in t for w in (" off", " close", " shut", " stop"))
    turn_on = any(w in t for w in (" on", " open", " start"))

    if device == "DOOR":
        if any(w in t for w in (" close", " shut")):
            return "DOOR_CLOSE"
        if " open" in t:
            return "DOOR_OPEN"
        # fall through to generic on/off below
        if turn_off:
            return "DOOR_CLOSE"
        if turn_on:
            return "DOOR_OPEN"
        return None

    # LIGHT / FAN
    if turn_off:
        return f"{device}_OFF"
    if turn_on:
        return f"{device}_ON"
    return None


# ---------------------------------------------------------------------------
# Voice capture (offline, Vosk). Captures a single utterance on demand.
# ---------------------------------------------------------------------------
def _get_model():
    global _vosk_model
    if _vosk_model is None:
        from vosk import Model
        if not os.path.isdir(MODEL_PATH):
            raise FileNotFoundError(
                f"Vosk model not found at:\n  {MODEL_PATH}\n"
                "Download a model (e.g. vosk-model-small-en-us-0.15) and "
                "unzip it there, or edit MODEL_PATH."
            )
        print("Loading voice model (first time only)...")
        _vosk_model = Model(MODEL_PATH)
    return _vosk_model


def listen_once():
    """Record one spoken phrase from the mic and return recognized text.

    Returns the recognized string (possibly empty). Raises on missing deps so
    the caller can fall back to typed input gracefully.
    """
    import sounddevice as sd
    from vosk import KaldiRecognizer

    model = _get_model()
    rec = KaldiRecognizer(model, SAMPLE_RATE)

    audio_q = queue.Queue()

    def callback(indata, frames, time_info, status):
        if status:
            print(status, file=sys.stderr)
        audio_q.put(bytes(indata))

    print("Listening... speak now.")
    start = time.monotonic()
    with sd.RawInputStream(samplerate=SAMPLE_RATE, blocksize=8000,
                           dtype="int16", channels=1, callback=callback):
        while True:
            try:
                data = audio_q.get(timeout=LISTEN_TIMEOUT)
            except queue.Empty:
                break
            if rec.AcceptWaveform(data):
                result = json.loads(rec.Result())
                text = result.get("text", "").strip()
                if text:
                    return text
            # Stop if we've been listening too long without a final result.
            if time.monotonic() - start > LISTEN_TIMEOUT:
                break

    # Flush whatever partial we have at timeout.
    final = json.loads(rec.FinalResult()).get("text", "").strip()
    return final


def handle_voice(arduino):
    """Capture one voice command, confirm the mapping, and send it."""
    try:
        text = listen_once()
    except ImportError:
        print("Voice libs missing. Install with: pip install vosk sounddevice")
        return
    except FileNotFoundError as e:
        print(e)
        return

    if not text:
        print("Didn't catch anything. Try again.")
        return

    print(f'Heard: "{text}"')
    cmd = map_intent(text)
    if cmd is None:
        print("Couldn't map that to a command. Try e.g. 'turn on the lights'.")
        return

    print(f"-> {cmd}")
    send_command(arduino, cmd)


# Window (seconds) within which two SPACE presses count as a "double-tap".
DOUBLE_TAP_WINDOW = 0.6


def _double_space_pressed(state):
    """Non-blocking keyboard poll (Windows). True on a SPACE double-tap.

    Drains any buffered keystrokes each call. Two spaces within
    DOUBLE_TAP_WINDOW seconds trigger the switch; any other key resets.
    """
    import msvcrt
    while msvcrt.kbhit():
        ch = msvcrt.getwch()
        if ch == " ":
            now = time.monotonic()
            if now - state["last_space"] <= DOUBLE_TAP_WINDOW:
                state["last_space"] = 0.0
                return True
            state["last_space"] = now
        else:
            # Any non-space key cancels a pending single space.
            state["last_space"] = 0.0
    return False


def continuous_listen(arduino):
    """Keep recognizing and executing voice commands until the user switches
    back to typing (double-tap SPACE on Windows, or Ctrl+C as a fallback).

    Reuses send_command() and map_intent(); the mic stream stays open across
    utterances so there's no per-command startup delay.
    """
    try:
        import sounddevice as sd
        from vosk import KaldiRecognizer
    except ImportError:
        print("Voice libs missing. Install with: pip install vosk sounddevice")
        return
    try:
        model = _get_model()
    except FileNotFoundError as e:
        print(e)
        return

    try:
        import msvcrt  # noqa: F401  (Windows-only; presence enables double-tap)
        have_kb = True
    except ImportError:
        have_kb = False

    rec = KaldiRecognizer(model, SAMPLE_RATE)
    audio_q = queue.Queue()

    def callback(indata, frames, time_info, status):
        if status:
            print(status, file=sys.stderr)
        audio_q.put(bytes(indata))

    print("\n[Voice mode] Listening continuously — speak your commands.")
    if have_kb:
        print("Double-tap SPACE to switch back to typing.\n")
    else:
        print("Press Ctrl+C to switch back to typing.\n")

    state = {"last_space": 0.0}
    try:
        with sd.RawInputStream(samplerate=SAMPLE_RATE, blocksize=8000,
                               dtype="int16", channels=1, callback=callback):
            while True:
                if have_kb and _double_space_pressed(state):
                    break
                try:
                    # Short timeout keeps the keyboard check responsive
                    # even between audio blocks.
                    data = audio_q.get(timeout=0.2)
                except queue.Empty:
                    continue
                if rec.AcceptWaveform(data):
                    text = json.loads(rec.Result()).get("text", "").strip()
                    if not text:
                        continue
                    print(f'Heard: "{text}"')
                    cmd = map_intent(text)
                    if cmd is None:
                        print("  (no matching command — ignored)")
                        continue
                    print(f"  -> {cmd}")
                    send_command(arduino, cmd)
    except KeyboardInterrupt:
        pass

    print("\nBack to typing mode.")


def main():
    port = choose_port()
    baud = 115200

    print(f"\nConnecting to {port} at {baud} baud...")
    arduino = serial.Serial(port, baud, timeout=1)
    time.sleep(2)  # wait for Arduino to reset after connection opens
    print("Connected.\n")

    print("Type a command (LIGHT_ON, LIGHT_OFF, FAN_ON, FAN_OFF, DOOR_OPEN, DOOR_CLOSE)")
    print("Type 'listen' for continuous voice mode, 'say' for one command, or 'exit' to quit")
    while True:
        cmd = input("> ").strip()
        low = cmd.lower()
        if low == "exit":
            break
        if low in ("listen", "voice"):
            continuous_listen(arduino)
            continue
        if low == "say":
            handle_voice(arduino)
            continue
        if cmd:
            send_command(arduino, cmd)

    arduino.close()
    print("Connection closed.")


if __name__ == "__main__":
    main()
