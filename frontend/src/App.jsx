import React, { useState, useRef, useEffect, useCallback } from "react";
import { Upload, Play, AlertTriangle, Settings2, Film, Gauge, X, Loader2 } from "lucide-react";

const DEMO_STATS = {
  uniqueTracks: 14,
  idSwitches: 3,
  occlusionEvents: 3,
  avgConfidence: 0.81,
  fps: 27.4,
  duration: 18.6,
};

const DEMO_EVENTS = [
  { time: 3.2, type: "switch" },
  { time: 9.8, type: "switch" },
  { time: 14.1, type: "switch" },
];

export default function App() {
  const [apiBase, setApiBase] = useState("http://localhost:8000");
  const [showSettings, setShowSettings] = useState(false);
  const [file, setFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState(null);
  const [trackClass, setTrackClass] = useState("vehicle");
  const [confidence, setConfidence] = useState(0.5);
  const [status, setStatus] = useState("idle"); // idle | uploading | processing | done | error
  const [errorMsg, setErrorMsg] = useState("");
  const [jobId, setJobId] = useState(null);
  const [resultUrl, setResultUrl] = useState(null);
  const [stats, setStats] = useState(null);
  const [events, setEvents] = useState([]);
  const [dragActive, setDragActive] = useState(false);
  const [demoMode, setDemoMode] = useState(false);

  const videoRef = useRef(null);
  const pollRef = useRef(null);

  useEffect(() => {
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  const handleFile = useCallback((f) => {
    if (!f || !f.type.startsWith("video/")) return;
    setDemoMode(false);
    setFile(f);
    setPreviewUrl(URL.createObjectURL(f));
    setStatus("idle");
    setResultUrl(null);
    setStats(null);
    setEvents([]);
    setErrorMsg("");
  }, []);

  const onDrop = (e) => {
    e.preventDefault();
    setDragActive(false);
    const f = e.dataTransfer.files?.[0];
    handleFile(f);
  };

  const pollJob = useCallback(
    (id) => {
      pollRef.current = setInterval(async () => {
        try {
          const res = await fetch(`${apiBase}/api/jobs/${id}`);
          if (!res.ok) throw new Error(`Server returned ${res.status}`);
          const data = await res.json();
          if (data.status === "done") {
            clearInterval(pollRef.current);
            setStatus("done");
            setResultUrl(`${apiBase}${data.result_url}`);
            setStats(data.stats || null);
            setEvents(data.events || []);
          } else if (data.status === "error") {
            clearInterval(pollRef.current);
            setStatus("error");
            setErrorMsg(data.message || "Tracking failed on the server.");
          }
        } catch (err) {
          clearInterval(pollRef.current);
          setStatus("error");
          setErrorMsg(
            `Couldn't reach the backend at ${apiBase}. Is it running? (${err.message})`
          );
        }
      }, 2000);
    },
    [apiBase]
  );

  const runTracking = async () => {
    if (!file) return;
    setStatus("uploading");
    setErrorMsg("");
    try {
      const form = new FormData();
      form.append("video", file);
      form.append("track_class", trackClass);
      form.append("confidence", String(confidence));

      const res = await fetch(`${apiBase}/api/track`, {
        method: "POST",
        body: form,
      });
      if (!res.ok) throw new Error(`Server returned ${res.status}`);
      const data = await res.json();
      setJobId(data.job_id);
      setStatus("processing");
      pollJob(data.job_id);
    } catch (err) {
      setStatus("error");
      setErrorMsg(
        `Couldn't reach the backend at ${apiBase}. Is it running? (${err.message})`
      );
    }
  };

  const loadDemo = () => {
    setFile(null);
    setPreviewUrl(null);
    setResultUrl(null);
    setDemoMode(true);
    setStatus("done");
    setStats(DEMO_STATS);
    setEvents(DEMO_EVENTS);
  };

  const reset = () => {
    setFile(null);
    setPreviewUrl(null);
    setResultUrl(null);
    setStats(null);
    setEvents([]);
    setStatus("idle");
    setErrorMsg("");
    setDemoMode(false);
  };

  const duration = stats?.duration || 20;
  const activeVideoUrl = resultUrl || previewUrl;

  const seekTo = (t) => {
    if (videoRef.current) {
      videoRef.current.currentTime = t;
      videoRef.current.play().catch(() => {});
    }
  };

  const isBusy = status === "uploading" || status === "processing";

  return (
    <div className="ariadne-root">
      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=Inter:wght@400;500;600;700&display=swap');

        .ariadne-root {
          --ink: #0A0D12;
          --panel: #12161D;
          --panel-2: #171C25;
          --border: #232A36;
          --amber: #E8A33D;
          --cyan: #4FD1C5;
          --switch: #E8574A;
          --fog: #7C8494;
          --paper: #EDEFF3;
          background: var(--ink);
          color: var(--paper);
          font-family: 'Inter', ui-sans-serif, system-ui, sans-serif;
          min-height: 100%;
          padding: 32px 24px 48px;
          box-sizing: border-box;
        }
        .ariadne-root * { box-sizing: border-box; }
        .mono { font-family: 'IBM Plex Mono', ui-monospace, monospace; }

        .a-shell { max-width: 960px; margin: 0 auto; }

        .a-header {
          display: flex; align-items: baseline; justify-content: space-between;
          margin-bottom: 28px; gap: 16px; flex-wrap: wrap;
        }
        .a-wordmark {
          font-size: 15px; letter-spacing: 0.28em; font-weight: 600;
          color: var(--paper); text-transform: uppercase;
        }
        .a-tagline { color: var(--fog); font-size: 13px; margin-top: 4px; }
        .a-header-right { display: flex; align-items: center; gap: 10px; }

        .icon-btn {
          background: var(--panel); border: 1px solid var(--border);
          color: var(--fog); border-radius: 8px; padding: 8px;
          display: flex; align-items: center; cursor: pointer;
          transition: color .15s, border-color .15s;
        }
        .icon-btn:hover { color: var(--paper); border-color: #35404F; }

        .a-settings {
          background: var(--panel); border: 1px solid var(--border);
          border-radius: 10px; padding: 14px 16px; margin-bottom: 20px;
          display: flex; align-items: center; gap: 10px; flex-wrap: wrap;
        }
        .a-settings label { font-size: 12px; color: var(--fog); }
        .a-settings input {
          background: var(--ink); border: 1px solid var(--border); color: var(--paper);
          border-radius: 6px; padding: 6px 10px; font-size: 13px; flex: 1; min-width: 200px;
        }

        .a-main {
          display: grid; grid-template-columns: 1fr 220px; gap: 16px;
        }
        @media (max-width: 720px) { .a-main { grid-template-columns: 1fr; } }

        .a-stage {
          background: var(--panel); border: 1px solid var(--border);
          border-radius: 14px; overflow: hidden; position: relative;
          aspect-ratio: 16 / 9; display: flex; align-items: center; justify-content: center;
        }
        .a-stage video { width: 100%; height: 100%; object-fit: contain; background: #000; }

        .dropzone {
          width: 100%; height: 100%; display: flex; flex-direction: column;
          align-items: center; justify-content: center; gap: 10px; cursor: pointer;
          border: 1.5px dashed var(--border); border-radius: 14px; padding: 24px;
          color: var(--fog); transition: border-color .15s, color .15s;
        }
        .dropzone.active { border-color: var(--amber); color: var(--amber); }
        .dropzone strong { color: var(--paper); font-weight: 500; }

        .a-badge {
          position: absolute; top: 12px; left: 12px; padding: 4px 10px;
          border-radius: 999px; font-size: 11px; letter-spacing: .05em;
          text-transform: uppercase; display: flex; align-items: center; gap: 6px;
        }
        .badge-demo { background: rgba(232,163,61,0.15); color: var(--amber); border: 1px solid rgba(232,163,61,0.3); }
        .badge-live { background: rgba(79,209,197,0.15); color: var(--cyan); border: 1px solid rgba(79,209,197,0.3); }

        .a-overlay-spin {
          position: absolute; inset: 0; background: rgba(10,13,18,0.72);
          display: flex; flex-direction: column; align-items: center; justify-content: center;
          gap: 10px; color: var(--paper); font-size: 13px;
        }
        .spin { animation: spin 1s linear infinite; }
        @keyframes spin { to { transform: rotate(360deg); } }

        .a-error {
          background: rgba(232,87,74,0.1); border: 1px solid rgba(232,87,74,0.35);
          color: var(--switch); border-radius: 10px; padding: 12px 14px; font-size: 13px;
          margin-top: 12px; display: flex; gap: 8px; align-items: flex-start;
        }

        .a-side {
          background: var(--panel); border: 1px solid var(--border); border-radius: 14px;
          padding: 16px; display: flex; flex-direction: column; gap: 14px;
        }
        .a-side h3 {
          font-size: 11px; letter-spacing: .12em; text-transform: uppercase;
          color: var(--fog); margin: 0 0 2px;
        }
        .stat-row { display: flex; justify-content: space-between; align-items: baseline; }
        .stat-label { font-size: 12px; color: var(--fog); }
        .stat-value { font-size: 18px; font-weight: 600; }
        .stat-value.amber { color: var(--amber); }
        .stat-value.switch { color: var(--switch); }
        .stat-value.cyan { color: var(--cyan); }
        .stat-empty { color: var(--fog); font-size: 12px; line-height: 1.5; }
        .legend { display: flex; flex-direction: column; gap: 6px; font-size: 12px; color: var(--fog); }
        .legend-dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; margin-right: 6px; }

        .a-timeline-wrap { margin-top: 14px; }
        .a-timeline-label { font-size: 11px; color: var(--fog); margin-bottom: 6px; display: flex; justify-content: space-between; }
        .a-timeline {
          position: relative; height: 28px; background: var(--panel-2);
          border: 1px solid var(--border); border-radius: 8px; cursor: pointer;
        }
        .a-tick {
          position: absolute; top: 3px; width: 2px; height: 22px;
          background: var(--switch); border-radius: 2px; cursor: pointer;
        }
        .a-tick:hover { width: 4px; }

        .a-controls {
          display: flex; align-items: center; gap: 14px; margin-top: 16px; flex-wrap: wrap;
        }
        .a-select, .a-conf {
          background: var(--panel); border: 1px solid var(--border); color: var(--paper);
          border-radius: 8px; padding: 8px 12px; font-size: 13px;
        }
        .a-conf-wrap { display: flex; align-items: center; gap: 8px; font-size: 12px; color: var(--fog); }
        .a-conf-wrap input[type=range] { accent-color: var(--amber); }
        .a-conf-val { color: var(--paper); font-family: 'IBM Plex Mono', monospace; width: 34px; }

        .a-run {
          background: var(--amber); color: #1A1206; border: none; border-radius: 8px;
          padding: 9px 18px; font-weight: 600; font-size: 13px; cursor: pointer;
          display: flex; align-items: center; gap: 8px; margin-left: auto;
          transition: filter .15s;
        }
        .a-run:hover { filter: brightness(1.08); }
        .a-run:disabled { background: var(--border); color: var(--fog); cursor: not-allowed; }

        .a-secondary {
          background: transparent; color: var(--fog); border: 1px solid var(--border);
          border-radius: 8px; padding: 9px 14px; font-size: 13px; cursor: pointer;
        }
        .a-secondary:hover { color: var(--paper); border-color: #35404F; }

        .a-footnote { color: var(--fog); font-size: 12px; margin-top: 24px; line-height: 1.6; }
        .a-footnote b { color: var(--paper); font-weight: 500; }
      `}</style>

      <div className="a-shell">
        <div className="a-header">
          <div>
            <div className="a-wordmark">MOT-Pipeline</div>
            <div className="a-tagline">live multi-object tracking — YOLOv8 + Kalman + Hungarian</div>
          </div>
          <div className="a-header-right">
            <button className="icon-btn" onClick={() => setShowSettings((s) => !s)} title="Backend settings">
              <Settings2 size={16} />
            </button>
          </div>
        </div>

        {showSettings && (
          <div className="a-settings">
            <label>API base</label>
            <input
              value={apiBase}
              onChange={(e) => setApiBase(e.target.value)}
              placeholder="http://localhost:8000"
            />
          </div>
        )}

        <div className="a-main">
          <div>
            <div className="a-stage">
              {(demoMode || status === "done") && (
                <div className={`a-badge ${demoMode ? "badge-demo" : "badge-live"}`}>
                  {demoMode ? "sample data" : <><Film size={12} /> tracked</>}
                </div>
              )}

              {activeVideoUrl ? (
                <video ref={videoRef} src={activeVideoUrl} controls muted={demoMode} />
              ) : demoMode ? (
                <div className="dropzone" style={{ border: "none", cursor: "default" }}>
                  <Film size={28} />
                  <strong>Sample run loaded</strong>
                  <span style={{ fontSize: 12 }}>
                    Connect a backend and upload a clip to see real footage.
                  </span>
                </div>
              ) : (
                <label
                  className={`dropzone ${dragActive ? "active" : ""}`}
                  onDragOver={(e) => { e.preventDefault(); setDragActive(true); }}
                  onDragLeave={() => setDragActive(false)}
                  onDrop={onDrop}
                >
                  <Upload size={22} />
                  <div><strong>Drop a video</strong> or click to browse</div>
                  <span style={{ fontSize: 12 }}>MP4, MOV — processed frame by frame</span>
                  <input
                    type="file"
                    accept="video/*"
                    style={{ display: "none" }}
                    onChange={(e) => handleFile(e.target.files?.[0])}
                  />
                </label>
              )}

              {isBusy && (
                <div className="a-overlay-spin">
                  <Loader2 className="spin" size={22} />
                  {status === "uploading" ? "Uploading clip…" : "Detecting → predicting → matching…"}
                </div>
              )}
            </div>

            {errorMsg && (
              <div className="a-error">
                <AlertTriangle size={15} style={{ flexShrink: 0, marginTop: 1 }} />
                <span>{errorMsg}</span>
              </div>
            )}

            {events.length > 0 && (
              <div className="a-timeline-wrap">
                <div className="a-timeline-label">
                  <span>0:00</span>
                  <span>{Math.floor(duration / 60)}:{String(Math.round(duration % 60)).padStart(2, "0")}</span>
                </div>
                <div className="a-timeline">
                  {events.map((ev, i) => (
                    <div
                      key={i}
                      className="a-tick"
                      style={{ left: `${(ev.time / duration) * 100}%` }}
                      title={`ID switch at ${ev.time.toFixed(1)}s`}
                      onClick={() => seekTo(ev.time)}
                    />
                  ))}
                </div>
              </div>
            )}

            <div className="a-controls">
              <select className="a-select" value={trackClass} onChange={(e) => setTrackClass(e.target.value)} disabled={isBusy}>
                <option value="vehicle">Track: vehicle</option>
                <option value="person">Track: person</option>
              </select>
              <div className="a-conf-wrap">
                <Gauge size={14} />
                confidence
                <input
                  type="range" min="0.1" max="0.9" step="0.05"
                  value={confidence}
                  onChange={(e) => setConfidence(parseFloat(e.target.value))}
                  disabled={isBusy}
                />
                <span className="a-conf-val">{confidence.toFixed(2)}</span>
              </div>

              {(file || resultUrl || demoMode) && (
                <button className="a-secondary" onClick={reset} disabled={isBusy}>
                  <X size={13} style={{ marginRight: 4, display: "inline" }} />
                  Reset
                </button>
              )}
              {!demoMode && !resultUrl && (
                <button className="a-secondary" onClick={loadDemo} disabled={isBusy}>
                  View sample
                </button>
              )}
              <button className="a-run" onClick={runTracking} disabled={!file || isBusy}>
                {isBusy ? <Loader2 className="spin" size={14} /> : <Play size={14} />}
                Run tracking
              </button>
            </div>
          </div>

          <div className="a-side">
            <div>
              <h3>Readout</h3>
              {stats ? (
                <>
                  <div className="stat-row"><span className="stat-label">Unique tracks</span><span className="stat-value">{stats.uniqueTracks}</span></div>
                  <div className="stat-row"><span className="stat-label">ID switches</span><span className="stat-value switch">{stats.idSwitches ?? "—"}</span></div>
                  <div className="stat-row"><span className="stat-label">Occlusions</span><span className="stat-value switch">{stats.occlusionEvents ?? "—"}</span></div>
                  <div className="stat-row"><span className="stat-label">Avg confidence</span><span className="stat-value amber">{stats.avgConfidence?.toFixed(2)}</span></div>
                  <div className="stat-row"><span className="stat-label">FPS</span><span className="stat-value cyan">{stats.fps?.toFixed(1)}</span></div>
                </>
              ) : (
                <p className="stat-empty">Run a clip to see track counts, ID switches, and throughput here.</p>
              )}
            </div>

            <div>
              <h3>Legend</h3>
              <div className="legend">
                <div><span className="legend-dot" style={{ background: "var(--amber)" }} />Confirmed detection</div>
                <div><span className="legend-dot" style={{ background: "var(--cyan)" }} />Kalman prediction only</div>
                <div><span className="legend-dot" style={{ background: "var(--switch)" }} />ID switch / thread break</div>
              </div>
            </div>
          </div>
        </div>

        <p className="a-footnote">
          This pipeline runs live: YOLOv8 detection → Kalman-filter motion prediction →
          Hungarian-algorithm assignment. Every vehicle keeps its ID as it moves — until
          it's occluded for too long, and a new ID is assigned on reappearance (an ID switch).
          The timeline above marks exactly where that happens.
        </p>
      </div>
    </div>
  );
}
