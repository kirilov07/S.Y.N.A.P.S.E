"""
emotion_detector.py - Разпознаване на емоции с DeepFace за S.Y.N.A.P.S.E

Логика (подобно на object/color):
- Детектираме лице и dominant emotion
- Емоция стабилна STABLE_SECONDS → ON(вентилатор) + ON(дифузер)
- Държим активен докато емоцията остава същата
- При смяна/липса на лице → GRACE_SECONDS → OFF(дифузер) + OFF(вентилатор)

DeepFace по подразбиране има 7 емоции:
angry, disgust, fear, happy, sad, surprise, neutral

Мапваме ги към дифузери 1..7. Дифузер 8 не се използва в emotion режим.
"""

import cv2
import time
import threading
import logging

logger = logging.getLogger(__name__)

STABLE_SECONDS = 2.0
GRACE_SECONDS = 3.0
CONFIDENCE_MIN = 0.0  # DeepFace връща вероятности; може да вдигнем по-късно
FAN_ID = 9

# DeepFace emotion keys -> diffuser id
EMOTION_TO_DIFFUSER = {
    "happy": 1,
    "neutral": 2,
    "sad": 3,
    "surprise": 4,
    "angry": 5,
    "fear": 6,
    "disgust": 7,
}

DIFFUSER_NAMES = {
    1: "Lavender",
    2: "Lemon",
    3: "Frankincense",
    4: "Peppermint",
    5: "Rose",
    6: "Eucalyptus",
    7: "Grapefruit",
}

EMOTION_BG = {
    "happy": "Щастие",
    "neutral": "Неутрално",
    "sad": "Тъга",
    "surprise": "Изненада",
    "angry": "Гняв",
    "fear": "Страх",
    "disgust": "Отвращение",
}

GST_PIPELINE = (
    "nvarguscamerasrc sensor-id=0 "
    "wbmode=1 tnr-mode=2 tnr-strength=1 ee-mode=2 ee-strength=1 ! "
    "video/x-raw(memory:NVMM),width=1280,height=720,framerate=30/1 ! "
    "nvvidconv ! video/x-raw,format=BGRx ! videoconvert ! "
    "video/x-raw,format=BGR ! "
    "videobalance contrast=1.2 brightness=-0.02 saturation=1.4 ! "
    "appsink max-buffers=1 drop=true sync=false"
)


class EmotionDetector:
    def __init__(self, on_command):
        self.on_command = on_command
        self._thread = None
        self._running = False
        self._lock = threading.Lock()

        self._stable_emotion = None
        self._stable_since = 0.0
        self._active_emotion = None
        self._active_diffuser = None
        self._grace_started = None

        self.current_emotion = None  # {emotion, emotion_bg, confidence, region}
        self.current_frame_jpg = None
        self.status = "stopped"
        self.stability_pct = 0

        self._last_analyze_ts = 0.0
        self._detector_backend = "mediapipe"

        self._deepface_ready = False

    def start(self):
        with self._lock:
            if self._running:
                return
            self._running = True
            self.status = "running"
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        logger.info("EmotionDetector стартиран")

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
            self._active_emotion = None

        self.current_emotion = None
        self.current_frame_jpg = None
        self._stable_emotion = None
        self._grace_started = None
        self.status = "stopped"
        self.stability_pct = 0
        logger.info("EmotionDetector спрян")

    def _send(self, device_id: int):
        try:
            self.on_command(device_id)
        except Exception as e:
            logger.error(f"Грешка при команда {device_id}: {e}")

    def _ensure_deepface(self):
        if self._deepface_ready:
            return
        try:
            from deepface import DeepFace

            # Зареждаме emotion модела (без значение от кадър)
            DeepFace.build_model(model_name="Emotion", task="facial_attribute")
            self._deepface_ready = True
            logger.info("DeepFace Emotion model loaded")
        except Exception as e:
            logger.error(f"DeepFace init error: {e}")
            self._deepface_ready = False

    def _analyze(self, frame_bgr):
        """
        Връща:
          - None ако няма лице / грешка
          - dict: {emotion, emotion_bg, confidence, region:{x,y,w,h}}
        """
        if not self._deepface_ready:
            self._ensure_deepface()
            if not self._deepface_ready:
                return None

        try:
            from deepface import DeepFace

            # DeepFace работи с BGR np.array, но вътрешно конвертира
            res = DeepFace.analyze(
                img_path=frame_bgr,
                actions=["emotion"],
                detector_backend=self._detector_backend,
                enforce_detection=True,
                silent=True,
            )
            # DeepFace понякога връща list
            if isinstance(res, list):
                res = res[0] if res else None
            if not res:
                return None

            dom = res.get("dominant_emotion")
            emotions = res.get("emotion") or {}
            conf = float(emotions.get(dom, 0.0))
            region = res.get("region") or {}
            if not dom:
                return None
            return {
                "emotion": dom,
                "emotion_bg": EMOTION_BG.get(dom, dom),
                "confidence": round(conf, 1),
                "region": {
                    "x": int(region.get("x", 0)),
                    "y": int(region.get("y", 0)),
                    "w": int(region.get("w", 0)),
                    "h": int(region.get("h", 0)),
                },
            }
        except Exception:
            # Най-често: "Face could not be detected"
            return None

    def _loop(self):
        cap = cv2.VideoCapture(GST_PIPELINE, cv2.CAP_GSTREAMER)
        if not cap.isOpened():
            logger.warning("GStreamer не работи, опитвам V4L2...")
            cap = cv2.VideoCapture(0)
        if not cap.isOpened():
            logger.error("Камерата не се отвори!")
            self.status = "error"
            self._running = False
            return

        while self._running:
            ret, frame = cap.read()
            if not ret:
                time.sleep(0.033)
                continue

            now = time.time()

            # Анализираме по-рядко (за FPS/температура)
            analyze_due = (now - self._last_analyze_ts) >= 0.35
            if analyze_due:
                self._last_analyze_ts = now
                info = self._analyze(frame)
                if info and info["confidence"] >= CONFIDENCE_MIN:
                    self.current_emotion = info
                else:
                    self.current_emotion = None

            # Рисуваме overlay върху кадъра
            annotated = frame.copy()
            if self.current_emotion:
                r = self.current_emotion["region"]
                x, y, w, h = r["x"], r["y"], r["w"], r["h"]
                if w > 0 and h > 0:
                    cv2.rectangle(annotated, (x, y), (x + w, y + h), (0, 255, 170), 3)
                label = f'{self.current_emotion["emotion_bg"]} ({self.current_emotion["confidence"]}%)'
                cv2.putText(
                    annotated,
                    label,
                    (max(10, x), max(30, y - 10)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.9,
                    (0, 255, 170),
                    2,
                )
                # Показваме и избрания аромат/дифузер
                emo_key = self.current_emotion["emotion"]
                d_id = EMOTION_TO_DIFFUSER.get(emo_key)
                if d_id:
                    aroma = DIFFUSER_NAMES.get(d_id, "?")
                    cv2.putText(
                        annotated,
                        f"→ {aroma} (D{d_id})",
                        (10, annotated.shape[0] - 16),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.9,
                        (255, 255, 255),
                        2,
                    )

            # Encode за UI
            _, jpg = cv2.imencode(".jpg", annotated, [cv2.IMWRITE_JPEG_QUALITY, 80])
            self.current_frame_jpg = jpg.tobytes()

            # State machine
            if self._active_diffuser is None:
                self._handle_idle(now)
            else:
                self._handle_active(now)

        cap.release()

    def _handle_idle(self, now):
        if self.current_emotion:
            emo = self.current_emotion["emotion"]

            if emo == self._stable_emotion:
                elapsed = now - self._stable_since
                self.stability_pct = min(100, int(elapsed / STABLE_SECONDS * 100))

                if elapsed >= STABLE_SECONDS:
                    diffuser_id = EMOTION_TO_DIFFUSER.get(emo)
                    if not diffuser_id:
                        self._stable_emotion = None
                        self.stability_pct = 0
                        return

                    logger.info(f"Задействам емоция: {emo} → дифузер {diffuser_id}")
                    self._send(FAN_ID)
                    time.sleep(0.4)
                    self._send(diffuser_id)
                    self._active_diffuser = diffuser_id
                    self._active_emotion = emo
                    self._grace_started = None
                    self._stable_emotion = None
                    self.stability_pct = 0
                    self.status = "active"
            else:
                self._stable_emotion = emo
                self._stable_since = now
                self.stability_pct = 0
                self.status = "running"
        else:
            self._stable_emotion = None
            self.stability_pct = 0
            self.status = "running"

    def _handle_active(self, now):
        visible_same = self.current_emotion and self.current_emotion["emotion"] == self._active_emotion

        if visible_same:
            self._grace_started = None
            self.status = "active"
            return

        if self._grace_started is None:
            self._grace_started = now
            self.status = "grace"

        if now - self._grace_started >= GRACE_SECONDS:
            logger.info(f"Grace изтече — гася дифузер {self._active_diffuser}")
            self._send(self._active_diffuser)
            time.sleep(0.4)
            self._send(FAN_ID)
            self._active_diffuser = None
            self._active_emotion = None
            self._grace_started = None
            self._stable_emotion = None
            self.stability_pct = 0
            self.status = "running"

    def get_status(self):
        now = time.time()
        grace_remaining = 0
        if self._grace_started:
            grace_remaining = max(0, GRACE_SECONDS - (now - self._grace_started))

        ce = self.current_emotion
        return {
            "status": self.status,
            "current_emotion": ce,
            "stable_emotion": self._stable_emotion,
            "stability_pct": self.stability_pct,
            "active_emotion": self._active_emotion,
            "active_diffuser": self._active_diffuser,
            "active_aroma": DIFFUSER_NAMES.get(self._active_diffuser) if self._active_diffuser else None,
            "grace_remaining": round(grace_remaining, 1),
            "mapping": {
                k: {"diffuser": v, "aroma": DIFFUSER_NAMES.get(v, "?"), "bg": EMOTION_BG.get(k, k)}
                for k, v in EMOTION_TO_DIFFUSER.items()
            },
            "unused_diffuser": 8,
        }

