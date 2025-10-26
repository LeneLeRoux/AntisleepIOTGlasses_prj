#  .\venv\Scripts\python.exe -m uvicorn app.server:app --host 127.0.0.1 --port 8000
# server.py
import asyncio
import json
from typing import List

from fastapi import FastAPI
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.detector import AntiSleepDetector

app = FastAPI(title="AntiSleep SDK Server")

# Single detector instance
detector = AntiSleepDetector()
detector.start()


# Status & thresholds
@app.get("/api/status")
async def api_status():
    return JSONResponse(detector.get_status())

@app.post("/api/thresholds")
async def api_thresholds(payload: dict):
    """
    Frontend sends:
      { blinkClosure: %, windowMs: ms, headTiltDeg: deg }
    We map blinkClosure(40..95%) → EAR threshold (~0.28..0.18) heuristically
    and windowMs → min_closed_s.
    """
    blink_pct = float(payload.get("blinkClosure", 75))
    ear_th = 0.28 - (blink_pct - 40) * (0.10 / 55.0)  # 40% -> 0.28, 95% -> 0.18 approx
    min_ms = float(payload.get("windowMs", 600))

    detector.set_thresholds(
        ear_th=max(0.10, min(0.35, ear_th)),
        min_closed_s=max(0.1, min_ms / 1000.0),
    )
    return JSONResponse({
        "ok": True,
        "effective": {
            "ear_threshold": detector.ear_th,
            "min_closed_s": detector.min_closed_s
        }
    })


# Connect / Disconnect (UI toggles)
@app.post("/api/connect")
async def api_connect():
    detector.start()
    return JSONResponse(detector.get_status())

@app.post("/api/disconnect")
async def api_disconnect():
    detector.stop()
    return JSONResponse(detector.get_status())


# Alerts API (optional fetch)
@app.get("/api/alerts")
async def api_alerts(limit: int = 50):
    """
    Return recent alerts so the UI could fetch them on load if desired.
    The live stream also pushes alerts inline.
    """
    items: List[dict] = detector.get_alerts(n=max(1, min(200, limit)))
    return JSONResponse({"alerts": items})


# Live data stream (SSE)
@app.get("/api/stream")
async def api_stream():
    """
    SSE stream that sends live metrics every ~100 ms and emits at most ONE alert
    per new event (based on its timestamp).
    """
    async def event_gen():
        last_alert_ts = 0  
        while True:
            data = detector.get_stream_payload()
            msg = {
                "eye": data.get("eye", 0.0),
                "closurePct": data.get("closurePct", 0),
                "tiltDeg": data.get("tiltDeg", 0.0),
                "ear": data.get("ear", 0.0),
                "drowsy": data.get("drowsy", False),
            }

            # Checks detector's alert ring buffer for a new alert
            recent = detector.get_alerts(n=1)
            if recent:
                latest = recent[0]          # newest alert lives at index 0
                if latest.get("ts", 0) > last_alert_ts:
                    msg["alert"] = latest   # emit ONCE
                    last_alert_ts = latest["ts"]

            yield f"data: {json.dumps(msg)}\n\n"
            await asyncio.sleep(0.10)  # ~10 Hz
    return StreamingResponse(event_gen(), media_type="text/event-stream")


# Optional MJPEG video stream
@app.get("/video")
async def video_stream():
    """
    MJPEG stream so you can embed a live frame in the UI with:
      <img src="/video" />
    """
    async def gen():
        boundary = b"--frame"
        while True:
            frame = detector.get_jpeg()
            if frame:
                yield boundary + b"\r\nContent-Type: image/jpeg\r\n\r\n" + frame + b"\r\n"
            await asyncio.sleep(0.03)  # ~30 FPS max
    return StreamingResponse(gen(), media_type="multipart/x-mixed-replace; boundary=frame")
app.mount("/", StaticFiles(directory="web", html=True), name="web")
