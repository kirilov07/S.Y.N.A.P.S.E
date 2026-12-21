"""
liquid_tracker.py - Следи нивото на течността в разпрашителите.

Логика:
- Всеки разпрашител има капацитет CAPACITY_SECONDS активна работа
- Когато разпрашител се пали - записваме start_time
- Когато се гаси - смятаме изтеклото време и го изваждаме от оставащото
- Данните се запазват в levels.json (запазват се при рестарт)
"""

import json
import os
import time
from threading import Lock

# Капацитет: 180 минути = 10800 секунди активна работа
CAPACITY_SECONDS = 180 * 60

# Прагове за warning и блокиране
WARNING_THRESHOLD = 0.15  # 15%
BLOCK_THRESHOLD = 0.05    # 5%

# Файлът, в който запазваме нивата
LEVELS_FILE = os.path.join(os.path.dirname(__file__), 'levels.json')


class LiquidTracker:
    def __init__(self):
        self.lock = Lock()
        self.levels = {}        # {1: остатък_в_секунди, 2: ..., 8: ...}
        self.active_since = {}  # {1: timestamp_когато_е_включен}
        self._load()

    def _load(self):
        """Зарежда нивата от файла. Ако няма файл - всичко на 100%."""
        if os.path.exists(LEVELS_FILE):
            try:
                with open(LEVELS_FILE, 'r') as f:
                    data = json.load(f)
                    self.levels = {int(k): v for k, v in data.items()}
                    print(f"Заредени нива: {self._get_percentages()}")
                    return
            except Exception as e:
                print(f"Грешка при зареждане на levels.json: {e}")

        # По подразбиране всеки разпрашител е на 100%
        self.levels = {i: CAPACITY_SECONDS for i in range(1, 9)}
        self._save()

    def _save(self):
        """Запазва нивата във файла."""
        try:
            with open(LEVELS_FILE, 'w') as f:
                json.dump(self.levels, f, indent=2)
        except Exception as e:
            print(f"Грешка при запис на levels.json: {e}")

    def _get_percentages(self):
        """Връща речник с проценти за всички разпрашители."""
        return {i: round(self.levels.get(i, CAPACITY_SECONDS) / CAPACITY_SECONDS * 100, 1)
                for i in range(1, 9)}

    def can_activate(self, diffuser_id):
        """
        Проверява дали разпрашителят може да се включи.
        Връща (True/False, "съобщение").
        """
        if diffuser_id < 1 or diffuser_id > 8:
            return True, "OK"  # Вентилаторът няма tracking

        with self.lock:
            remaining = self.levels.get(diffuser_id, CAPACITY_SECONDS)
            percentage = remaining / CAPACITY_SECONDS

            if percentage <= BLOCK_THRESHOLD:
                return False, f"Разпрашител {diffuser_id} е на {percentage*100:.1f}% - моля презаредете"

            return True, "OK"

    def on_activated(self, diffuser_id):
        """Записва момента на включване."""
        if diffuser_id < 1 or diffuser_id > 8:
            return

        with self.lock:
            self.active_since[diffuser_id] = time.time()

    def on_deactivated(self, diffuser_id):
        """Изчислява изтеклото време и обновява нивото."""
        if diffuser_id < 1 or diffuser_id > 8:
            return

        with self.lock:
            if diffuser_id not in self.active_since:
                return  # Не е било включено - нищо за смятане

            elapsed = time.time() - self.active_since[diffuser_id]
            del self.active_since[diffuser_id]

            current = self.levels.get(diffuser_id, CAPACITY_SECONDS)
            new_level = max(0, current - elapsed)
            self.levels[diffuser_id] = new_level

            self._save()
            print(f"Разпрашител {diffuser_id}: -{elapsed:.1f}s, остава {new_level:.1f}s ({new_level/CAPACITY_SECONDS*100:.1f}%)")

    def get_levels(self):
        """Връща текущите нива (с отчитане на активните в момента)."""
        with self.lock:
            now = time.time()
            result = {}
            for i in range(1, 9):
                base = self.levels.get(i, CAPACITY_SECONDS)
                # Ако е активен - изваждаме изтеклото време от началото
                if i in self.active_since:
                    elapsed = now - self.active_since[i]
                    base = max(0, base - elapsed)

                percentage = round(base / CAPACITY_SECONDS * 100, 1)
                status = "ok"
                if percentage <= BLOCK_THRESHOLD * 100:
                    status = "blocked"
                elif percentage <= WARNING_THRESHOLD * 100:
                    status = "warning"

                result[i] = {
                    "percentage": percentage,
                    "remaining_seconds": round(base, 1),
                    "status": status,
                    "active": i in self.active_since
                }
            return result

    def reset(self, diffuser_ids):
        """Ресетва избраните разпрашители на 100%."""
        with self.lock:
            for d_id in diffuser_ids:
                if 1 <= d_id <= 8:
                    self.levels[d_id] = CAPACITY_SECONDS
                    # Ако е активен - презаписваме start_time на сега
                    if d_id in self.active_since:
                        self.active_since[d_id] = time.time()
            self._save()
            print(f"Ресетвани разпрашители: {diffuser_ids}")

    def reset_all(self):
        """Ресетва всички 8 разпрашителя."""
        self.reset(list(range(1, 9)))


# Тестваме директно
if __name__ == "__main__":
    tracker = LiquidTracker()
    print("Текущи нива:", tracker.get_levels())

    print("\nПали разпрашител 1...")
    tracker.on_activated(1)
    time.sleep(2)
    print("Гаси разпрашител 1...")
    tracker.on_deactivated(1)

    print("Текущи нива:", tracker.get_levels())
