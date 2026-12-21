import glob
import os
import threading
import time

import serial


class ArduinoBridge:
    """
    Serial връзка към Arduino с автоматично повторно свързване.

    - Ако Arduino не е включено при старт, приложението пак тръгва;
      всяка следваща команда опитва да се свърже отново (най-често на 5 с).
    - Ако кабелът се извади по време на работа, връзката се затваря и
      следващата команда търси Arduino отново (и на нов порт, напр. ttyACM1).
    - SYNAPSE_ARDUINO_PORT в .env фиксира порта (без автоматично търсене).
    """

    RETRY_SECONDS = 5

    def __init__(self, port=None, baudrate=115200):
        self.fixed_port = port or os.environ.get("SYNAPSE_ARDUINO_PORT", "").strip() or None
        self.port = self.fixed_port or '/dev/ttyACM0'
        self.baudrate = baudrate
        self.ser = None
        self._lock = threading.Lock()
        self._last_attempt = 0.0

    @property
    def connected(self) -> bool:
        return bool(self.ser and self.ser.is_open)

    def _candidate_ports(self):
        if self.fixed_port:
            return [self.fixed_port]
        ports = [self.port] + sorted(glob.glob('/dev/ttyACM*')) + sorted(glob.glob('/dev/ttyUSB*'))
        return list(dict.fromkeys(ports))  # без повторения, запазва реда

    def connect(self) -> bool:
        """Опитва да се свърже. Връща True при успех; не хвърля грешка."""
        with self._lock:
            self._last_attempt = time.time()
            last_error = None
            for port in self._candidate_ports():
                try:
                    print(f"Свързване към Arduino ({port})...")
                    ser = serial.Serial(port, self.baudrate, timeout=1)
                    time.sleep(2.5)  # Arduino се рестартира при отваряне на порта
                    ser.reset_input_buffer()
                    self.ser = ser
                    self.port = port
                    print("Arduino е готов!")
                    return True
                except (serial.SerialException, OSError) as e:
                    last_error = e
            self.ser = None
            print(f"Arduino не е намерено ({last_error}). Ще опитам отново при следваща команда.")
            return False

    def _ensure_connected(self) -> bool:
        if self.connected:
            return True
        if time.time() - self._last_attempt < self.RETRY_SECONDS:
            return False
        return self.connect()

    def _drop_connection(self):
        try:
            if self.ser:
                self.ser.close()
        except Exception:
            pass
        self.ser = None

    def send_command(self, number):
        """
        Изпраща команда към Arduino и чака отговор (до 600 ms —
        Arduino отговаря след ~240-400 ms, след като завърши патърна).
        """
        if not self._ensure_connected():
            return "Няма връзка"

        try:
            # Изчистваме стария буфер преди нова команда
            self.ser.reset_input_buffer()
            self.ser.write((str(number) + "\n").encode())

            response = ""
            deadline = time.time() + 0.6
            while time.time() < deadline:
                if self.ser.in_waiting:
                    line = self.ser.readline().decode(errors='ignore').strip()
                    if line:
                        response = line
                        break
                time.sleep(0.01)  # Не пилеем CPU в busy-wait
            return response if response else "Няма отговор"
        except (serial.SerialException, OSError) as e:
            # Кабелът е изваден / устройството изчезна → ще се свържем отново по-късно
            print(f"Връзката с Arduino прекъсна: {e}")
            self._drop_connection()
            return "Няма връзка"

    def disconnect(self):
        self._drop_connection()


if __name__ == "__main__":
    bridge = ArduinoBridge()
    bridge.connect()
    print("Пали разпрашител 1...")
    print(bridge.send_command(1))
    time.sleep(2)
    print("Гаси разпрашител 1...")
    print(bridge.send_command(1))
    bridge.disconnect()
    print("Готово!")
