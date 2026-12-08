"""Diagnostic: find which baud rate / settings the Arduino actually uses.

Run with the Arduino plugged in and NOTHING else using the port
(close the Serial Monitor and exit app.py / main.py first).

    python serial_check.py

It opens the port at several common baud rates, lets the board reset,
and prints the boot banner it reads. The baud that prints readable text
like "Smart Home Ready" is the correct one.
"""

import time
import serial
import serial.tools.list_ports

BAUDS = [9600, 115200, 57600, 38400, 19200, 4800]


def pick_port():
    ports = list(serial.tools.list_ports.comports())
    if not ports:
        print("No serial ports found. Is the Arduino plugged in?")
        raise SystemExit(1)
    if len(ports) == 1:
        print(f"Using {ports[0].device} - {ports[0].description}")
        return ports[0].device
    for i, p in enumerate(ports):
        print(f"  [{i}] {p.device} - {p.description}")
    return ports[int(input("Select port: "))].device


def try_baud(port, baud):
    try:
        ser = serial.Serial()
        ser.port = port
        ser.baudrate = baud
        ser.timeout = 1
        ser.open()                 # opening usually resets the board
        # Force a reset via DTR so we reliably capture the boot banner.
        ser.setDTR(False)
        time.sleep(0.1)
        ser.setDTR(True)
        time.sleep(2.0)            # let the Arduino boot
        raw = ser.read(200)
        ser.close()
    except Exception as e:
        return None, str(e)
    return raw, None


def main():
    port = pick_port()
    print(f"\nTesting {port} at several baud rates...\n")
    best = None
    for baud in BAUDS:
        raw, err = try_baud(port, baud)
        if err:
            print(f"{baud:>6}: ERROR -> {err}")
            continue
        text = raw.decode("ascii", errors="replace").strip()
        printable = sum(32 <= b < 127 or b in (10, 13) for b in raw)
        ratio = printable / len(raw) if raw else 0
        tag = ""
        if raw and ratio > 0.9:
            tag = "  <-- looks CORRECT (clean text)"
            if best is None:
                best = baud
        print(f"{baud:>6}: {repr(text)[:90]}{tag}")

    print()
    if best:
        print(f"==> Use baud {best}. If that's not 9600, tell Claude to set "
              f"the code to {best}.")
    else:
        print("==> No baud produced clean text. The board may not be sending "
              "a banner, or DTR auto-reset isn't wired. Try pressing the "
              "Arduino reset button just before running this.")


if __name__ == "__main__":
    main()
