import datetime
import os
import select
import sys
import termios
import tty

import serial

PORT = "/dev/cu.usbmodem3101"
BAUD = 115200
LOG_DIR = "logs"
CENTRAL_LOG = "circuitpython.log"


def new_log_path() -> str:
    os.makedirs(LOG_DIR, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    return os.path.join(LOG_DIR, f"meranie_{stamp}.log")


def key_pressed() -> bool:
    """Vráti True, ak bola stlačená klávesa (neblokujúco), a vyprázdni vstup."""
    if select.select([sys.stdin], [], [], 0)[0]:
        sys.stdin.read(1)
        return True
    return False


def main() -> None:
    fd = sys.stdin.fileno()
    old_settings = termios.tcgetattr(fd)
    tty.setcbreak(fd)  # klávesy sa čítajú hneď, bez Enteru

    try:
        with (
            serial.Serial(PORT, BAUD, timeout=0.1) as ser,
            open(CENTRAL_LOG, "a", encoding="utf-8") as central,
        ):
            path = new_log_path()
            f = open(path, "a", encoding="utf-8")
            marker = f"--- Nové meranie: {path} ---\n"
            print(marker, end="")
            central.write(f"{datetime.datetime.now().isoformat()} {marker}")
            central.flush()

            try:
                while True:
                    if key_pressed():
                        f.close()
                        path = new_log_path()
                        f = open(path, "a", encoding="utf-8")
                        marker = f"--- Nové meranie: {path} ---\n"
                        print("\n" + marker, end="")
                        central.write(f"{datetime.datetime.now().isoformat()} {marker}")
                        central.flush()

                    line = ser.readline().decode("utf-8", errors="replace")
                    if line:
                        stamped = f"{datetime.datetime.now().isoformat()} {line}"
                        print(stamped, end="")
                        f.write(stamped)
                        f.flush()
                        central.write(stamped)
                        central.flush()
            finally:
                f.close()
    except KeyboardInterrupt:
        pass
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)


if __name__ == "__main__":
    main()
