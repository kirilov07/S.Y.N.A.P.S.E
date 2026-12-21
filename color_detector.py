"""
color_detector.py - Разпознаване на цвят с камера за S.Y.N.A.P.S.E

Логика:
- Анализира доминиращия цвят в централната зона на frame-а
- 3-5 секунди стабилен цвят → задейства дифузер
- Обект излиза/цветът се сменя → 3с grace → OFF
"""

import cv2
import time
import threading
import logging
import numpy as np

logger = logging.getLogger(__name__)

STABLE_SECONDS = 4.0
GRACE_SECONDS  = 3.0
FAN_ID         = 9
BROWN_MAX_V    = 150   # под тази яркост оранжевият тон се брои за кафяв

# HSV маппинг: (H_min, H_max, S_min, V_min) → дифузер
# Hue е 0-179 в OpenCV
COLOR_MAP = [
    {'name': 'Червен',      'diffuser': 5, 'aroma': 'Rose',         'h_ranges': [(0,10), (165,179)], 's_min': 80, 'v_min': 60,  'hex': '#e74c3c'},
    {'name': 'Оранжев',     'diffuser': 2, 'aroma': 'Lemon',        'h_ranges': [(11,25)],           's_min': 80, 'v_min': 60,  'hex': '#e67e22'},
    {'name': 'Жълт',        'diffuser': 2, 'aroma': 'Lemon',        'h_ranges': [(26,38)],           's_min': 70, 'v_min': 80,  'hex': '#f1c40f'},
    {'name': 'Зелен',       'diffuser': 4, 'aroma': 'Peppermint',   'h_ranges': [(39,85)],           's_min': 60, 'v_min': 50,  'hex': '#2ecc71'},
    {'name': 'Син',         'diffuser': 6, 'aroma': 'Eucalyptus',   'h_ranges': [(86,130)],          's_min': 60, 'v_min': 50,  'hex': '#3498db'},
    {'name': 'Лилав',       'diffuser': 1, 'aroma': 'Lavender',     'h_ranges': [(131,164)],         's_min': 50, 'v_min': 50,  'hex': '#9b59b6'},
    {'name': 'Бял',         'diffuser': 3, 'aroma': 'Frankincense', 'h_ranges': [(0,179)],           's_min': 0,  'v_min': 180, 'hex': '#ecf0f1', 'white': True},
    {'name': 'Кафяв',       'diffuser': 7, 'aroma': 'Grapefruit',   'h_ranges': [(5,20)],            's_min': 60, 'v_min': 30,  'hex': '#795548', 'dark': True},
    {'name': 'Тъмен',       'diffuser': 8, 'aroma': 'Cinnamon',     'h_ranges': [(0,179)],           's_min': 0,  'v_min': 0,   'hex': '#212121', 'black': True},
]

GST_PIPELINE = (
    "nvarguscamerasrc sensor-id=0 "
    "wbmode=1 tnr-mode=2 tnr-strength=1 ee-mode=2 ee-strength=1 ! "
    "video/x-raw(memory:NVMM),width=1280,height=720,framerate=30/1 ! "
    "nvvidconv ! video/x-raw,format=BGRx ! videoconvert ! "
    "video/x-raw,format=BGR ! "
    "videobalance contrast=1.3 brightness=-0.05 saturation=1.6 ! "
    "appsink max-buffers=1 drop=true sync=false"
)


def detect_dominant_color(frame):
    """Анализира доминиращия цвят в централната 40% зона на frame-а."""
    h, w = frame.shape[:2]
    # Централна зона 40% от frame-а
    y1, y2 = int(h * 0.3), int(h * 0.7)
    x1, x2 = int(w * 0.3), int(w * 0.7)
    roi = frame[y1:y2, x1:x2]

    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)

    # Средни стойности
    mean_h = float(np.mean(hsv[:,:,0]))
    mean_s = float(np.mean(hsv[:,:,1]))
    mean_v = float(np.mean(hsv[:,:,2]))

    # Проверяваме специални случаи
    # Бял
    if mean_s < 40 and mean_v > 180:
        return {'name': 'Бял', 'diffuser': 3, 'aroma': 'Frankincense', 'hex': '#ecf0f1',
                'h': mean_h, 's': mean_s, 'v': mean_v}
    # Тъмен/Черен
    if mean_v < 40:
        return {'name': 'Тъмен', 'diffuser': 8, 'aroma': 'Cinnamon', 'hex': '#212121',
                'h': mean_h, 's': mean_s, 'v': mean_v}
    # Сив (ниска наситеност)
    if mean_s < 40:
        return None  # Сивото не задейства нищо

    # Кафяв = тъмен оранжево-червен тон. Проверяваме преди оранжевото/червеното,
    # иначе цикълът по-долу никога не стига до него.
    if 5 <= mean_h <= 25 and mean_s >= 60 and mean_v < BROWN_MAX_V:
        brown = next(c for c in COLOR_MAP if c.get('dark'))
        return {**brown, 'h': mean_h, 's': mean_s, 'v': mean_v}

    # Цветни случаи
    for color in COLOR_MAP:
        if color.get('white') or color.get('black') or color.get('dark'):
            continue
        for h_min, h_max in color['h_ranges']:
            if h_min <= mean_h <= h_max and mean_s >= color['s_min'] and mean_v >= color['v_min']:
                return {**color, 'h': mean_h, 's': mean_s, 'v': mean_v}

    return None


class ColorDetector:
    def __init__(self, on_command):
        self.on_command = on_command
        self._thread    = None
        self._running   = False
        self._lock      = threading.Lock()

        self._stable_color    = None
        self._stable_since    = 0.0
        self._active_diffuser = None
        self._active_color    = None
        self._grace_started   = None

        self.current_color      = None
        self.current_frame_jpg  = None
        self.status             = 'stopped'
        self.stability_pct      = 0

    def start(self):
        with self._lock:
            if self._running:
                return
            self._running = True
            self.status   = 'running'
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        logger.info("ColorDetector стартиран")

    def stop(self):
        with self._lock:
            self._running = False
        if self._thread:
            self._thread.join(timeout=15)  # камерата (Argus) се освобождава за няколко секунди

        if self._active_diffuser:
            self._send(self._active_diffuser)
            time.sleep(0.4)
            self._send(FAN_ID)
            self._active_diffuser = None
            self._active_color    = None

        self.current_color     = None
        self.current_frame_jpg = None
        self._stable_color     = None
        self._grace_started    = None
        self.status            = 'stopped'
        self.stability_pct     = 0
        logger.info("ColorDetector спрян")

    def _send(self, device_id):
        try:
            self.on_command(device_id)
        except Exception as e:
            logger.error(f"Грешка: {e}")

    def _loop(self):
        cap = cv2.VideoCapture(GST_PIPELINE, cv2.CAP_GSTREAMER)
        if not cap.isOpened():
            logger.warning("GStreamer не работи, опитвам V4L2...")
            cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            logger.error("Камерата не се отвори!")
            self.status   = 'error'
            self._running = False
            return

        while self._running:
            ret, frame = cap.read()
            if not ret:
                time.sleep(0.033)
                continue

            now = time.time()

            # Детектираме цвят
            color = detect_dominant_color(frame)
            self.current_color = color

            # Рисуваме централния правоъгълник
            h, w = frame.shape[:2]
            y1, y2 = int(h * 0.3), int(h * 0.7)
            x1, x2 = int(w * 0.3), int(w * 0.7)

            if color:
                # Конвертираме hex към BGR
                hex_c = color['hex'].lstrip('#')
                r, g, b = int(hex_c[0:2],16), int(hex_c[2:4],16), int(hex_c[4:6],16)
                cv2.rectangle(frame, (x1,y1), (x2,y2), (b,g,r), 4)
                cv2.putText(frame, f"{color['name']} → {color['aroma']}",
                           (x1, y1-10), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (b,g,r), 2)
                # Прогрес бар
                if self._stable_color == color['name'] and self.status == 'running':
                    elapsed = now - self._stable_since
                    pct = min(1.0, elapsed / STABLE_SECONDS)
                    bar_w = int((x2-x1) * pct)
                    cv2.rectangle(frame, (x1, y2+5), (x1+bar_w, y2+15), (b,g,r), -1)
            else:
                cv2.rectangle(frame, (x1,y1), (x2,y2), (128,128,128), 2)
                cv2.putText(frame, "Няма цвят",
                           (x1, y1-10), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (128,128,128), 2)

            # Encode за UI
            _, jpg = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
            self.current_frame_jpg = jpg.tobytes()

            # State machine
            if self._active_diffuser is None:
                self._handle_idle(color, now)
            else:
                self._handle_active(color, now)

        cap.release()

    def _handle_idle(self, color, now):
        if color:
            name = color['name']
            if self._stable_color == name:
                elapsed = now - self._stable_since
                self.stability_pct = min(100, int(elapsed / STABLE_SECONDS * 100))
                if elapsed >= STABLE_SECONDS:
                    diffuser_id = color['diffuser']
                    logger.info(f"Задействам: {name} → дифузер {diffuser_id}")
                    self._send(FAN_ID)
                    time.sleep(0.4)
                    self._send(diffuser_id)
                    self._active_diffuser = diffuser_id
                    self._active_color    = name
                    self._grace_started   = None
                    self._stable_color    = None
                    self.stability_pct    = 0
                    self.status           = 'active'
            else:
                self._stable_color = name
                self._stable_since = now
                self.stability_pct = 0
        else:
            self._stable_color = None
            self.stability_pct = 0

    def _handle_active(self, color, now):
        color_matches = color and color['name'] == self._active_color
        if color_matches:
            self._grace_started = None
            self.status         = 'active'
        else:
            if self._grace_started is None:
                self._grace_started = now
                self.status         = 'grace'
            if now - self._grace_started >= GRACE_SECONDS:
                logger.info(f"Grace изтече — гася дифузер {self._active_diffuser}")
                self._send(self._active_diffuser)
                time.sleep(0.4)
                self._send(FAN_ID)
                self._active_diffuser = None
                self._active_color    = None
                self._grace_started   = None
                self._stable_color    = None
                self.stability_pct    = 0
                self.status           = 'running'

    def get_status(self):
        now = time.time()
        grace_remaining = 0
        if self._grace_started:
            grace_remaining = max(0, GRACE_SECONDS - (now - self._grace_started))
        return {
            'status':           self.status,
            'current_color':    self.current_color,
            'stable_color':     self._stable_color,
            'stability_pct':    self.stability_pct,
            'active_color':     self._active_color,
            'active_diffuser':  self._active_diffuser,
            'grace_remaining':  round(grace_remaining, 1),
        }
