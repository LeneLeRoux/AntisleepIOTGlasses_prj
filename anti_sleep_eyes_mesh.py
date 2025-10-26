import time, sys, os
from pathlib import Path
import numpy as np
import cv2
import mediapipe as mp
import settings
from sound_manager import SoundManager

# Eye landmark indices for MediaPipe Face Mesh (refined landmarks)
LEFT  = [33, 160, 158, 133, 153, 144]   # [outer, upper1, lower1, inner, lower2, upper2]
RIGHT = [263, 387, 385, 362, 380, 373]

def euclid(a, b):
    return np.linalg.norm(np.array(a) - np.array(b))

def ear_for(pts):
    # EAR = (||p2-p6|| + ||p3-p5||) / (2 * ||p1-p4||)
    p1, p2, p3, p4, p5, p6 = pts
    return (euclid(p2,p6) + euclid(p3,p5)) / (2.0 * euclid(p1,p4) + 1e-9)

def main():
    cap = cv2.VideoCapture(getattr(settings, "CAMERA_INDEX", 0), cv2.CAP_DSHOW)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH,  getattr(settings, "FRAME_WIDTH", 640))
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, getattr(settings, "FRAME_HEIGHT", 480))
    if not cap.isOpened():
        print("Failed to open camera. Try CAMERA_INDEX = 1 in settings.py")
        return

    mp_face_mesh = mp.solutions.face_mesh
    mesh = mp_face_mesh.FaceMesh(
        static_image_mode=False,
        max_num_faces=1,
        refine_landmarks=True,
        min_detection_confidence=0.5,
        min_tracking_confidence=0.5
    )

    sound = SoundManager(mode=getattr(settings, "SOUND_MODE", "beep"),
                         file_path=getattr(settings, "SOUND_FILE_PATH", "assets/alert.wav"))
    below_since = None
    fps_t0, fps_count, fps_display = time.time(), 0, 0.0

    print("Running (Face Mesh)… Press Q to quit.")
    while True:
        ok, frame = cap.read()
        if not ok:
            print("Failed to read frame."); break

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        res = mesh.process(rgb)

        status, color = "OPEN", (0, 220, 0)
        earL = earR = ear = None
        eyes_ready = False

        if res.multi_face_landmarks:
            h, w, _ = frame.shape
            lm = res.multi_face_landmarks[0].landmark

            def pts(indices):
                return [(lm[i].x * w, lm[i].y * h) for i in indices]

            L = pts(LEFT)
            R = pts(RIGHT)

            earL = ear_for(L)
            earR = ear_for(R)
            ear  = (earL + earR) / 2.0
            eyes_ready = True

            # Debug points
            for p in L: cv2.circle(frame, (int(p[0]), int(p[1])), 2, (0,255,0), -1)
            for p in R: cv2.circle(frame, (int(p[0]), int(p[1])), 2, (0,255,0), -1)

        TH   = getattr(settings, "MESH_EAR_THRESHOLD", 0.23)
        HOLD = getattr(settings, "MESH_MIN_SECONDS", 0.6)

        if eyes_ready and ear is not None:
            if ear < TH:
                status, color = "CLOSED?", (0, 0, 255)
                if below_since is None:
                    below_since = time.time()
                elif time.time() - below_since >= HOLD:
                    sound.play()
                    below_since = time.time()  # rate limit
            else:
                below_since = None
                status, color = "OPEN", (0, 220, 0)
        else:
            below_since = None

        # FPS display
        fps_count += 1
        now = time.time()
        if now - fps_t0 >= 0.5:
            fps_display = fps_count / (now - fps_t0)
            fps_t0, fps_count = now, 0

        # HUD
        cv2.putText(frame, f"Eyes: {status}", (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
        if getattr(settings, "SHOW_DEBUG", True):
            dbg = f"EAR:{(ear or 0):.3f} L:{(earL or 0):.3f} R:{(earR or 0):.3f} th:{TH} hold:{HOLD}s fps:{fps_display:.1f}"
            cv2.putText(frame, dbg, (10, 55), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255,255,255), 2)

        cv2.imshow("Anti Sleep Eyes (Face Mesh)", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'): break

    cap.release(); cv2.destroyAllWindows()

if __name__ == "__main__":
    if getattr(settings, "DETECTOR", "mesh") != "mesh":
        print("settings.DETECTOR is not 'mesh' — set it to 'mesh' in settings.py.")
    main()
