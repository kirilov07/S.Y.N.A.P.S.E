import serial
import time


class ArduinoBridge:
    def __init__(self, port='/dev/ttyACM0', baudrate=115200):
        self.port = port
        self.baudrate = baudrate
        self.ser = None

    def connect(self):
        print("Свързване...")
        self.ser = serial.Serial(self.port, self.baudrate, timeout=1)
        time.sleep(2.5)
        self.ser.reset_input_buffer()
        print("Arduino е готов!")

    def send_command(self, number):
        """
        Изпраща команда към Arduino и чака отговор.

        Поправка: вместо фиксиран sleep(0.1) + един read,
        сега чакаме до 600ms в цикъл за да сме сигурни че
        Arduino е завършило патърна (max 400ms) и е отговорило.
        """
        if not self.ser:
            return "Няма връзка"

        # Изчистваме стария буфер преди нова команда
        self.ser.reset_input_buffer()

        command = str(number) + "\n"
        self.ser.write(command.encode())

        # Чакаме отговор — Arduino отговаря след ~240-400ms
        # Timeout: 600ms = достатъчно за deactivation pattern (400ms) + резерв
        response = ""
        deadline = time.time() + 0.6  # 600ms максимум

        while time.time() < deadline:
            if self.ser.in_waiting:
                line = self.ser.readline().decode(errors='ignore').strip()
                if line:
                    response = line
                    break  # Получихме отговор — излизаме веднага
            time.sleep(0.01)  # Не пилеем CPU в busy-wait

        return response if response else "Няма отговор"

    def disconnect(self):
        if self.ser:
            self.ser.close()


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
