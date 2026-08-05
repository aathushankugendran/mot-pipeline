"""
Ariadne backend — wraps MOT-Pipeline's track.py as a web API.

Runs the existing CLI (`python track.py --input ... --output ... --class ... --conf ...`)
as a subprocess per job, so it works regardless of how detector.py / kalman_filter.py /
tracker.py are structured internally.

Setup:
    pip install -r requirements.txt
    export MOT_PIPELINE_DIR=/path/to/your/MOT-Pipeline   # folder containing track.py
    uvicorn main:app --reload --port 8000

Then point the frontend's "API base" setting at http://localhost:8000.

Optional — real stats/timeline instead of estimates:
    See the note in run_job() below. If your tracker.py writes a small events.json
    next to the output video, this backend will use it directly for exact ID-switch
    timestamps instead of falling back to a rough estimate.
"""

import json
import os
import subprocess
import uuid
from pathlib import Path
from typing import Optional

import cv2
from fastapi import BackgroundTasks, FastAPI, File, Form, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

MOT_PIPELINE_DIR = Path(os.environ.get("MOT_PIPELINE_DIR", ".")).resolve()
TRACK_SCRIPT = MOT_PIPELINE_DIR / "track.py"

WORK_DIR = Path(os.environ.get("ARIADNE_WORK_DIR", "./ariadne_jobs")).resolve()
WORK_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Ariadne backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten this to your frontend's origin before deploying anywhere public
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory job store. Fine for a portfolio demo; swap for redis/db if this ever
# needs to survive a restart or run across multiple workers.
JOBS: dict[str, dict] = {}


class JobStatus(BaseModel):
    status: str  # "processing" | "done" | "error"
    result_url: Optional[str] = None
    stats: Optional[dict] = None
    events: Optional[list] = None
    message: Optional[str] = None


def probe_video(path: Path) -> dict:
    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
    frame_count = cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0.0
    cap.release()
    duration = (frame_count / fps) if fps else 0.0
    return {"fps": fps, "frame_count": int(frame_count), "duration": duration}


def run_job(job_id: str, input_path: Path, output_path: Path, track_class: str, confidence: float):
    JOBS[job_id]["status"] = "processing"
    try:
        result = subprocess.run(
            [
                "python", str(TRACK_SCRIPT),
                "--input", str(input_path),
                "--output", str(output_path),
                "--class", track_class,
                "--conf", str(confidence),
            ],
            cwd=str(MOT_PIPELINE_DIR),
            capture_output=True,
            text=True,
            timeout=1800,
        )

        if result.returncode != 0 or not output_path.exists():
            JOBS[job_id] = {
                "status": "error",
                "message": (result.stderr or "track.py exited with an error")[-2000:],
            }
            return

        probe = probe_video(output_path)

        # --- Real stats hook -------------------------------------------------
        # If tracker.py is extended to write `<output>.events.json` alongside the
        # output video — a list of {"time": float, "type": "switch"} entries for
        # every ID-switch event — we use that directly for exact numbers and an
        # accurate timeline. Until then, we fall back to an honest "unknown"
        # rather than inventing numbers.
        events_path = output_path.with_suffix(".events.json")
        events = []
        stats = {
            "uniqueTracks": None,
            "idSwitches": None,
            "occlusionEvents": None,
            "avgConfidence": None,
            "fps": round(probe["fps"], 1),
            "duration": round(probe["duration"], 1),
        }
        if events_path.exists():
            try:
                payload = json.loads(events_path.read_text())
                events = payload.get("events", [])
                stats.update(payload.get("stats", {}))
            except (json.JSONDecodeError, OSError):
                pass  # fall back to the defaults above rather than crashing the job

        JOBS[job_id] = {
            "status": "done",
            "result_url": f"/api/videos/{job_id}",
            "stats": stats,
            "events": events,
        }
    except subprocess.TimeoutExpired:
        JOBS[job_id] = {"status": "error", "message": "Tracking timed out after 30 minutes."}
    except Exception as e:  # noqa: BLE001 — surface any unexpected failure to the frontend
        JOBS[job_id] = {"status": "error", "message": str(e)}


@app.post("/api/track")
async def track(
    background_tasks: BackgroundTasks,
    video: UploadFile = File(...),
    track_class: str = Form("vehicle"),
    confidence: float = Form(0.5),
):
    job_id = uuid.uuid4().hex
    job_dir = WORK_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    input_path = job_dir / f"input_{video.filename}"
    output_path = job_dir / "tracked.mp4"

    with open(input_path, "wb") as f:
        f.write(await video.read())

    JOBS[job_id] = {"status": "queued"}
    background_tasks.add_task(run_job, job_id, input_path, output_path, track_class, confidence)

    return {"job_id": job_id}


@app.get("/api/jobs/{job_id}", response_model=JobStatus)
async def job_status(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        return JobStatus(status="error", message="Unknown job id.")
    return JobStatus(**job)


@app.get("/api/videos/{job_id}")
async def get_video(job_id: str):
    path = WORK_DIR / job_id / "tracked.mp4"
    if not path.exists():
        return {"error": "Video not found or not ready yet."}
    return FileResponse(path, media_type="video/mp4")
