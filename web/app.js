/* global React, ReactDOM */
const { useEffect, useState } = React;

/** ======== CONFIG ======== **/
const API_BASE = "/api";         // same-origin FastAPI
const STREAM_URL = "/api/stream"; // SSE endpoint

/** ======== SMALL UTIL ======== **/
const fmt = (v) => (v == null ? "—" : String(v));
const cls = (...xs) => xs.filter(Boolean).join(" ");

/** ======== HEADER ======== **/
function Header() {
  return (
    <header className="as-header">
      <div className="as-header__brand">
        <div className="as-logo">ASG</div>
        <div>
          <h1 className="as-title">Anti-Sleep Glasses • Dashboard</h1>
          <p className="as-subtitle">IR eye-blink + head movement • CNN/LSTM • Real-time alerts</p>
        </div>
      </div>
    </header>
  );
}

/** ======== STATUS BAR ======== **/
function StatusBar({ status, model, battery }) {
  return (
    <section className="as-status">
      <div className={cls("as-chip", status?.connected ? "is-ok" : "is-warn")}>
        <span className="dot" /> {status?.connected ? "Device Connected" : "Device Disconnected"}
      </div>
      <div className="as-chip"><span className="dot dot--muted" /> Model: {fmt(model?.name)}</div>
      <div className="as-chip"><span className="dot dot--muted" /> Battery: {fmt(battery)}%</div>
      <div className="as-chip"><span className="dot dot--muted" /> FPS: {fmt(status?.fps)}</div>
      <div className="as-chip"><span className="dot dot--muted" /> Last Event: {fmt(status?.last_event)}</div>
    </section>
  );
}

/** ======== DEVICE CONTROLS ======== **/
function DeviceControls({ onConnect, onDisconnect, loading, status }) {
  return (
    <div className="as-card">
      <div className="as-card__header">
        <h3 className="as-card__title">Device</h3>
        <p className="as-card__desc">Connect and configure thresholds</p>
      </div>
      <div className="as-card__body">
        <div className="as-row">
          <button className="as-btn as-btn--primary" onClick={onConnect} disabled={loading || status?.connected}>
            {loading ? "Connecting…" : "Connect"}
          </button>
          <button className="as-btn" onClick={onDisconnect} disabled={loading || !status?.connected}>
            Disconnect
          </button>
        </div>
        <small className="as-muted">
          Uses Bluetooth/Wi-Fi to the glasses and local Python service for inference & alerts.
        </small>
      </div>
    </div>
  );
}

/** ======== THRESHOLDS ======== **/
function Thresholds({ thresholds, setThresholds, onSave }) {
  const update = (k) => (e) => setThresholds((t) => ({ ...t, [k]: Number(e.target.value) }));

  return (
    <div className="as-card">
      <div className="as-card__header">
        <h3 className="as-card__title">Detection Thresholds</h3>
        <p className="as-card__desc">Tune blink closure and hold window</p>
      </div>
      <div className="as-card__body">
        <div className="as-field">
          <label>Blink Closure (%)</label>
          <input type="range" className="as-range" min="40" max="95" value={thresholds.blinkClosure} onChange={update("blinkClosure")} />
          <div className="as-range__value">{thresholds.blinkClosure}%</div>
        </div>
        <div className="as-field">
          <label>Microsleep Window (ms)</label>
          <input type="range" className="as-range" min="200" max="1200" step="50" value={thresholds.windowMs} onChange={update("windowMs")} />
          <div className="as-range__value">{thresholds.windowMs} ms</div>
        </div>
        <div className="as-field">
          <label>Head Tilt (°)</label>
          <input type="range" className="as-range" min="5" max="40" value={thresholds.headTiltDeg} onChange={update("headTiltDeg")} />
          <div className="as-range__value">{thresholds.headTiltDeg}°</div>
        </div>
        <button className="as-btn as-btn--primary" onClick={onSave}>Save Thresholds</button>
      </div>
    </div>
  );
}

/** ======== MODEL SELECTOR ======== **/
function ModelSelector({ model, setModel, onLoad }) {
  const [name, setName] = useState(model?.name || "CNN-LSTM");
  return (
    <div className="as-card">
      <div className="as-card__header">
        <h3 className="as-card__title">Model</h3>
        <p className="as-card__desc">Select and (re)load the on-device model</p>
      </div>
      <div className="as-card__body">
        <div className="as-field">
          <label>Model Preset</label>
          <select className="as-input" value={name} onChange={(e) => setName(e.target.value)}>
            <option>CNN-LSTM</option>
            <option>CNN</option>
            <option>LSTM</option>
          </select>
        </div>
        <div className="as-row">
          <button className="as-btn as-btn--primary" onClick={() => onLoad(name)}>Load Model</button>
          <small className="as-muted">Supports TensorFlow/PyTorch export for edge.</small>
        </div>
      </div>
    </div>
  );
}

/** ======== LIVE FEED ======== **/
function LiveFeed({ streamData, playingGif, setPlayingGif }) {
  return (
    <div className="as-card">
      <div className="as-card__header">
        <h3 className="as-card__title">Live Indicators</h3>
        <p className="as-card__desc">Real-time blink & head movement</p>
      </div>
      <div className="as-card__body">
        <div className="as-grid-2">
          <div className="as-panel">
            <h4>Eye</h4>
            <div className="as-meter">
              <div className="as-meter__bar" style={{ width: `${Math.round((streamData?.eye ?? 0) * 100)}%` }} />
            </div>
            <p className="as-muted">Blink probability: {Math.round((streamData?.eye ?? 0) * 100)}%</p>
            {playingGif && (
              <video
                className="as-gif"
                src="./animation.mp4"
                autoPlay
                muted
                playsInline
                onEnded={() => setPlayingGif(false)}
              />
            )}
          </div>
          <div className="as-panel">
            <h4>Head Tilt</h4>
            <div className="as-meter">
              <div className="as-meter__bar" style={{ width: `${Math.min(100, Math.abs(streamData?.tiltDeg ?? 0) * 2)}%` }} />
            </div>
            <p className="as-muted">Tilt: {Math.round(streamData?.tiltDeg ?? 0)}°</p>
          </div>
        </div>
      </div>
    </div>
  );
}

/** ======== ALERTS & LOG ======== **/
function Alerts({ alerts, onClear }) {
  return (
    <div className="as-card">
      <div className="as-card__header">
        <h3 className="as-card__title">Alerts</h3>
        <p className="as-card__desc">Audio/visual warnings for drowsiness</p>
      </div>
      <div className="as-card__body">
        <div className="as-alerts">
          {alerts.length === 0 && <div className="as-empty">No alerts yet</div>}
          {alerts.map((a, i) => (
            <div key={i} className={cls("as-alert", a.level === "high" && "is-danger", a.level === "med" && "is-warn")}>
              <strong>{a.title}</strong>
              <span>{a.msg}</span>
              <time>{new Date(a.ts).toLocaleTimeString()}</time>
            </div>
          ))}
        </div>
        <div className="as-row">
          <button className="as-btn" onClick={onClear}>Clear Alerts</button>
        </div>
      </div>
    </div>
  );
}

function SessionLog({ log }) {
  return (
    <div className="as-card">
      <div className="as-card__header">
        <h3 className="as-card__title">Session Log</h3>
        <p className="as-card__desc">Events & metrics for review</p>
      </div>
      <div className="as-card__body">
        <div className="as-log">
          {log.length === 0 && <div className="as-empty">No events</div>}
          {log.map((l, i) => (
            <div key={i} className="as-log__row">
              <time>{new Date(l.ts).toLocaleTimeString()}</time>
              <code>{l.type}</code>
              <span>{l.msg}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

/** ======== MAIN APP ======== **/
function App() {
  const [status, setStatus] = useState(null);
  const [model, setModel] = useState({ name: "CNN-LSTM" });
  const [battery, setBattery] = useState(null);
  const [loading, setLoading] = useState(false);
  const [thresholds, setThresholds] = useState({ blinkClosure: 75, windowMs: 600, headTiltDeg: 15 });
  const [streamData, setStreamData] = useState(null);
  const [playingGif, setPlayingGif] = useState(false);
  const [alerts, setAlerts] = useState([]);
  const [log, setLog] = useState([]);

  // Load initial status
  useEffect(() => {
    fetch(`${API_BASE}/status`).then(r => r.json()).then((j) => {
      setStatus(j);
      setBattery(j?.battery);
    }).catch(() => {});
  }, []);

  // Start SSE stream
  useEffect(() => {
  const es = new EventSource("/api/stream");
  es.onmessage = (e) => {
    try {
      const data = JSON.parse(e.data);
      setStreamData(data);

      // Progress bar (blink closure %)
      if ((data.closurePct ?? 0) >= thresholds.blinkClosure) {
        setPlayingGif(true);
        setTimeout(() => setPlayingGif(false), 1200);
      }

      // ✅ Only add alerts when the server sends one (one per event)
      if (data.alert) {
        setAlerts((a) => [
          {
            title: data.alert.title || "Drowsiness",
            msg: data.alert.msg || "Eyes closed",
            level: data.alert.level || "med",
            ts: data.alert.ts || Date.now()
          },
          ...a
        ].slice(0, 5)); // show only 5 latest alerts
      }

      // Log entry for debugging
      setLog((l) => [
        { ts: Date.now(), type: "STREAM", msg: JSON.stringify({ closurePct: data.closurePct, ear: data.ear }) },
        ...l
      ].slice(0, 300));
    } catch {}
  };

  es.onerror = () => { /* silently ignore errors */ };
  return () => es.close();
}, [thresholds.blinkClosure]);

  const connect = async () => {
    setLoading(true);
    try {
      const r = await fetch(`${API_BASE}/connect`, { method: "POST" });
      const j = await r.json();
      setStatus(j);
      setLog((l) => [{ ts: Date.now(), type: "INFO", msg: "Device connected" }, ...l]);
    } catch (e) {
      setLog((l) => [{ ts: Date.now(), type: "ERROR", msg: "Connect failed" }, ...l]);
    } finally {
      setLoading(false);
    }
  };

  const disconnect = async () => {
    setLoading(true);
    try {
      await fetch(`${API_BASE}/disconnect`, { method: "POST" });
      setStatus((s) => ({ ...s, connected: false }));
      setLog((l) => [{ ts: Date.now(), type: "INFO", msg: "Device disconnected" }, ...l]);
    } catch {
      setLog((l) => [{ ts: Date.now(), type: "ERROR", msg: "Disconnect failed" }, ...l]);
    } finally {
      setLoading(false);
    }
  };

  const saveThresholds = async () => {
    try {
      await fetch(`${API_BASE}/thresholds`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(thresholds),
      });
      setLog((l) => [{ ts: Date.now(), type: "INFO", msg: `Thresholds saved: ${JSON.stringify(thresholds)}` }, ...l]);
    } catch {
      setLog((l) => [{ ts: Date.now(), type: "ERROR", msg: "Saving thresholds failed" }, ...l]);
    }
  };

  const loadModel = async (name) => {
    try {
      const r = await fetch(`${API_BASE}/model/select`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name }),
      });
      const j = await r.json();
      setModel(j);
      setLog((l) => [{ ts: Date.now(), type: "INFO", msg: `Model loaded: ${name}` }, ...l]);
    } catch {
      setLog((l) => [{ ts: Date.now(), type: "ERROR", msg: "Model load failed" }, ...l]);
    }
  };

  const clearAlerts = () => setAlerts([]);

  return (
    <div className="as-shell">
      <Header />
      <StatusBar status={status} model={model} battery={battery} />
      <main className="as-main">
        <div className="as-col">
          <DeviceControls onConnect={connect} onDisconnect={disconnect} loading={loading} status={status} />
          <Thresholds thresholds={thresholds} setThresholds={setThresholds} onSave={saveThresholds} />
          <ModelSelector model={model} setModel={setModel} onLoad={loadModel} />
        </div>
        <div className="as-col">
          <LiveFeed streamData={streamData} playingGif={playingGif} setPlayingGif={setPlayingGif} />
          <Alerts alerts={alerts} onClear={clearAlerts} />
          <SessionLog log={log} />
        </div>
      </main>
      <footer className="as-footer">
        <span>AI-Powered Anti-Sleep Glasses • Real-time alerts & dashboard integration</span>
      </footer>
    </div>
  );
}

const root = ReactDOM.createRoot(document.getElementById("root"));
root.render(<App />);
