# app/detector.py
import time
import threading
from collections import deque
import json

import cv2
import numpy as np

# Quiet TF/MediaPipe noise (optional)
import os
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "2"
try:
    from absl import logging as absl_logging
    absl_logging.set_verbosity(absl_logging.ERROR)
except Exception:
    pass

try:
    import mediapipe as mp
    _HAS_MP = True
except Exception:
    _HAS_MP = False

import settings
from sound_manager import SoundManager

LEFT  = [33, 160, 158, 133, 153, 144]
RIGHT = [263, 387, 385, 362, 380, 373]

def euclid(a, b): return np.linalg.norm(np.array(a) - np.array(b))
def ear_for(pts):
    p1, p2, p3, p4, p5, p6 = pts
    return (euclid(p2, p6) + euclid(p3, p5)) / (2.0 * euclid(p1, p4) + 1e-9)

class AntiSleepDetector:
    """
    Background camera loop that computes EAR via MediaPipe.
    Exposes: latest JPEG, live metrics (eye_prob/closure%), alerts queue, thresholds.
    """
    def __init__(self):
        self.running = False
        self._lock = threading.Lock()
        self._thread = None

        # outputs
        self.frame_jpeg = None
        self.connected = False
        self.last_event = None
        self.fps = 0.0
        self.battery = None  # reserved for devices

        # metrics
        self.ear = 0.0
        self.eye_prob = 0.0   # 0..1 "closed-ness"
        self.closure_pct = 0  # 0..100 integer
        self.tilt_deg = 0.0   # placeholder

        # thresholds
        self.ear_th        = float(getattr(settings, "MESH_EAR_THRESHOLD", 0.23))
        self.min_closed_s  = float(getattr(settings, "MESH_MIN_SECONDS", 0.6))

        # sound
        self._sound = SoundManager(
            mode=getattr(settings, "SOUND_MODE", "beep"),
            file_path=getattr(settings, "SOUND_FILE_PATH", "assets/alert.wav"),
            volume=100
        )

        self._hold_start = None
        self._fps_times = deque(maxlen=30)

        # alerts ring buffer (latest first)
        self._alerts = deque(maxlen=200)

    # ---------- control ----------
    def start(self):
        if self.running:
            return
        self.running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self.running = False

    def set_thresholds(self, ear_th=None, min_closed_s=None):
        if ear_th is not None:
            self.ear_th = float(ear_th)
        if min_closed_s is not None:
            self.min_closed_s = float(min_closed_s)

    # ---------- data access ----------
    def get_status(self):
        with self._lock:
            return {
                "connected": self.connected,
                "fps": round(self.fps, 1),
                "last_event": self.last_event,
                "battery": self.battery,
                "ear_threshold": round(self.ear_th, 3),
                "min_closed_s": self.min_closed_s,
            }

    def get_stream_payload(self):
        with self._lock:
            return {
                "eye": float(max(0.0, min(1.0, self.eye_prob))),  # 0..1
                "closurePct": int(self.closure_pct),             # 0..100
                "tiltDeg": float(self.tilt_deg),
                "ear": float(self.ear),
                "drowsy": bool(self.eye_prob >= 0.85),
            }

    def get_alerts(self, n=50):
        with self._lock:
            return list(self._alerts)[:n]

    def get_jpeg(self):
        with self._lock:
            return self.frame_jpeg

    # ---------- internal ----------
    def _add_alert(self, level, title, msg):
        payload = {
            "ts": int(time.time() * 1000),
            "level": level,                # "low" | "med" | "high"
            "title": title,
            "msg": msg
        }
        with self._lock:
            self._alerts.appendleft(payload)
            self.last_event = f"{title}: {msg}"

    def _loop(self):
        cap = cv2.VideoCapture(getattr(settings, "CAMERA_INDEX", 0), cv2.CAP_DSHOW)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH,  getattr(settings, "FRAME_WIDTH", 640))
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, getattr(settings, "FRAME_HEIGHT", 480))
        if not cap.isOpened():
            with self._lock:
                self.connected = False
                self.last_event = "Camera open failed"
            self.running = False
            return

        with self._lock:
            self.connected = True
            self.last_event = "Camera connected"

        mp_face_mesh = None
        if _HAS_MP:
            mp_face_mesh = mp.solutions.face_mesh.FaceMesh(
                static_image_mode=False,
                max_num_faces=1,
                refine_landmarks=True,
                min_detection_confidence=0.5,
                min_tracking_confidence=0.5
            )
        else:
            self._add_alert("low", "Mediapipe missing", "Falling back (no face landmarks)")

        while self.running:
            ok, frame = cap.read()
            if not ok:
                time.sleep(0.02)
                continue

            frame = cv2.flip(frame, 1)
            ear = None
            status = "OPEN"
            color = (0, 220, 0)

            if mp_face_mesh is not None:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                res = mp_face_mesh.process(rgb)
                if res.multi_face_landmarks:
                    h, w, _ = frame.shape
                    lm = res.multi_face_landmarks[0].landmark
                    def pts(ids): return [(lm[i].x * w, lm[i].y * h) for i in ids]
                    L = pts(LEFT); R = pts(RIGHT)
                    earL = ear_for(L); earR = ear_for(R)
                    ear = (earL + earR) / 2.0
                    for p in L+R:
                        cv2.circle(frame, (int(p[0]), int(p[1])), 1, (0,255,0), -1)

            # map EAR → closed-ness (heuristic around threshold)
            if ear is not None:
                eye_prob = max(0.0, min(1.0, (self.ear_th - ear + 0.10) / 0.20))
                closure_pct = int(round(eye_prob * 100))
                if ear < self.ear_th:
                    status, color = "CLOSED?", (0,0,255)
                    if self._hold_start is None:
                        self._hold_start = time.time()
                    elif (time.time() - self._hold_start) >= self.min_closed_s:
                        self._sound.play()
                        self._add_alert("med", "Drowsiness", "Eyes closed")
                        self._hold_start = time.time()  # rate limit
                else:
                    self._hold_start = None
                    status, color = "OPEN", (0,220,0)
            else:
                eye_prob = 0.0
                closure_pct = 0
                self._hold_start = None

            # HUD
            cv2.putText(frame, f"Eyes: {status}", (10,25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
            dbg = f"EAR:{(ear or 0):.3f} th:{self.ear_th:.2f} hold:{self.min_closed_s:.1f}s"
            if getattr(settings, "SHOW_DEBUG", True):
                cv2.putText(frame, dbg, (10,50), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255,255,255), 2)

            ok, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
            if ok:
                with self._lock:
                    self.frame_jpeg = buf.tobytes()
                    self.ear = float(ear or 0.0)
                    self.eye_prob = float(eye_prob)
                    self.closure_pct = int(closure_pct)

            # FPS
            now = time.time()
            self._fps_times.append(now)
            if len(self._fps_times) >= 2:
                dt = self._fps_times[-1] - self._fps_times[0]
                if dt > 0:
                    with self._lock:
                        self.fps = (len(self._fps_times) - 1) / dt

        cap.release()
        with self._lock:
            self.connected = False
            self.last_event = "Camera stopped"
