"""
object_detector.py - Разпознаване на обекти с YOLOv8 за S.Y.N.A.P.S.E

Архитектура: един thread — camera + YOLO заедно (~20 FPS на GPU)
Логика:
1. Обект стабилно видян 1.5с → ON(вентилатор) + ON(дифузер)
2. Двете работят ДОКАТО обектът е в кадър
3. Обект излиза → 5с grace period → OFF(дифузер) + OFF(вентилатор)
"""

import cv2
import os
import time
import threading
import logging
from ultralytics import YOLO

logger = logging.getLogger(__name__)

_BASE_DIR      = os.path.dirname(os.path.abspath(__file__))
PT_MODEL_PATH  = os.path.join(_BASE_DIR, 'yolov8n-oiv7.pt')
# TensorRT версия (2-3× по-бърза на Jetson). Създава се с:
#   yolo export model=yolov8n-oiv7.pt format=engine half=True
ENGINE_PATH    = os.path.join(_BASE_DIR, 'yolov8n-oiv7.engine')
STABLE_SECONDS = 1.5
GRACE_SECONDS  = 5.0
CONFIDENCE     = 0.25
FAN_ID         = 9

OBJECT_TO_DIFFUSER = {
    'Lavender (Plant)': 1,
    'Lemon':            2,
    'Cake':             3,
    'Flower':           4,
    'Rose':             5,
    'Houseplant':       6,
    'Coffee cup':       7,
    'Dessert':          8,
}

DIFFUSER_NAMES = {
    1:'Lavender', 2:'Lemon', 3:'Frankincense', 4:'Peppermint',
    5:'Rose', 6:'Eucalyptus', 7:'Grapefruit', 8:'Cinnamon'
}

GST_PIPELINE = (
    "nvarguscamerasrc sensor-id=0 "
    "wbmode=1 tnr-mode=2 tnr-strength=1 ee-mode=2 ee-strength=1 ! "
    "video/x-raw(memory:NVMM),width=1280,height=720,framerate=30/1 ! "
    "nvvidconv ! video/x-raw,format=BGRx ! videoconvert ! "
    "video/x-raw,format=BGR ! "
    "videobalance contrast=1.3 brightness=-0.05 saturation=1.6 ! "
    "appsink max-buffers=1 drop=true sync=false"
)


class ObjectDetector:
    def __init__(self, on_command):
        self.on_command = on_command
        self.model      = None
        self._model_lock = threading.Lock()
        self._thread    = None
        self._running   = False
        self._lock      = threading.Lock()

        self._stable_obj      = None
        self._stable_since    = 0.0
        self._active_diffuser = None
        self._active_obj      = None
        self._grace_started   = None

        self.current_detections = []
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
        logger.info("ObjectDetector стартиран")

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
            self._active_obj      = None

        self.current_detections = []
        self.current_frame_jpg  = None
        self._stable_obj        = None
        self._grace_started     = None
        self.status             = 'stopped'
        self.stability_pct      = 0
        logger.info("ObjectDetector спрян")

    def _send(self, device_id):
        try:
            self.on_command(device_id)
        except Exception as e:
            logger.error(f"Грешка при команда {device_id}: {e}")

    def preload(self):
        """Зарежда модела предварително (вика се във фонов thread при старт)."""
        try:
            self._ensure_model()
        except Exception as e:
            logger.error(f"Предварително зареждане на модела се провали: {e}")

    def _ensure_model(self):
        with self._model_lock:
            if self.model is not None:
                return
            import numpy as np
            dummy = np.zeros((720, 1280, 3), dtype=np.uint8)
            paths = [ENGINE_PATH, PT_MODEL_PATH] if os.path.exists(ENGINE_PATH) else [PT_MODEL_PATH]
            for path in paths:
                try:
                    logger.info(f"Зареждам модел {os.path.basename(path)}...")
                    model = YOLO(path, task='detect')
                    model(dummy, verbose=False, imgsz=640, device=0)  # GPU warm-up
                    self.model = model
                    logger.info("Модел зареден, GPU warm-up готов")
                    return
                except Exception as e:
                    logger.error(f"Моделът {os.path.basename(path)} не се зареди: {e}")
            raise RuntimeError("Нито един YOLO модел не се зареди")

    def _loop(self):
        try:
            self._ensure_model()
        except Exception:
            self.status   = 'error'
            self._running = False
            return

        # Отваряме камерата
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

            # YOLO inference
            try:
                results    = self.model(frame, verbose=False, conf=CONFIDENCE, imgsz=640, device=0)
                boxes      = results[0].boxes
                names      = results[0].names
                detections = []

                for box in boxes:
                    cls_id = int(box.cls[0])
                    name   = names[cls_id]
                    conf   = float(box.conf[0])
                    if name in OBJECT_TO_DIFFUSER:
                        detections.append({
                            'name':     name,
                            'conf':     round(conf * 100),
                            'diffuser': OBJECT_TO_DIFFUSER[name],
                            'aroma':    DIFFUSER_NAMES.get(OBJECT_TO_DIFFUSER[name], '?')
                        })

                self.current_detections = detections

                # Encode frame за UI
                annotated = results[0].plot()
                _, jpg = cv2.imencode('.jpg', annotated, [cv2.IMWRITE_JPEG_QUALITY, 80])
                self.current_frame_jpg = jpg.tobytes()

            except Exception as e:
                logger.error(f"YOLO грешка: {e}")
                continue

            # State machine
            if self._active_diffuser is None:
                self._handle_idle(detections, now)
            else:
                self._handle_active(detections, now)

        cap.release()

    def _handle_idle(self, detections, now):
        if detections:
            best = max(detections, key=lambda d: d['conf'])
            name = best['name']

            if self._stable_obj == name:
                elapsed = now - self._stable_since
                self.stability_pct = min(100, int(elapsed / STABLE_SECONDS * 100))

                if elapsed >= STABLE_SECONDS:
                    diffuser_id = OBJECT_TO_DIFFUSER[name]
                    logger.info(f"Задействам: {name} → дифузер {diffuser_id}")
                    self._send(FAN_ID)
                    time.sleep(0.4)
                    self._send(diffuser_id)
                    self._active_diffuser = diffuser_id
                    self._active_obj      = name
                    self._grace_started   = None
                    self._stable_obj      = None
                    self.stability_pct    = 0
                    self.status           = 'active'
            else:
                self._stable_obj   = name
                self._stable_since = now
                self.stability_pct = 0
        else:
            self._stable_obj   = None
            self.stability_pct = 0

    def _handle_active(self, detections, now):
        obj_visible = any(d['name'] == self._active_obj for d in detections)

        if obj_visible:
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
                self._active_obj      = None
                self._grace_started   = None
                self._stable_obj      = None
                self.stability_pct    = 0
                self.status           = 'running'

    def get_status(self):
        now = time.time()
        grace_remaining = 0
        if self._grace_started:
            grace_remaining = max(0, GRACE_SECONDS - (now - self._grace_started))

        return {
            'status':          self.status,
            'detections':      self.current_detections,
            'stable_object':   self._stable_obj,
            'stability_pct':   self.stability_pct,
            'active_object':   self._active_obj,
            'active_diffuser': self._active_diffuser,
            'grace_remaining': round(grace_remaining, 1),
        }
