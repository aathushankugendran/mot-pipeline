# Ariadne backend

Wraps your existing `track.py` CLI as a small web API so the Ariadne frontend can
upload a video, trigger a real run of your pipeline, and display the result.

## Setup

```bash
cd ariadne-backend
pip install -r requirements.txt

export MOT_PIPELINE_DIR=/absolute/path/to/your/MOT-Pipeline   # folder containing track.py
uvicorn main:app --reload --port 8000
```

Then open the Ariadne frontend, click the settings icon, and set **API base** to
`http://localhost:8000`.

## How it works

- `POST /api/track` — accepts a video upload, saves it, and kicks off a background
  job that runs `python track.py --input ... --output ... --class ... --conf ...`
  in your `MOT_PIPELINE_DIR`, exactly as documented in your project's own README.
- `GET /api/jobs/{id}` — the frontend polls this every 2s while processing.
- `GET /api/videos/{id}` — serves back the tracked output video once done.

This intentionally does **not** import your `detector.py` / `kalman_filter.py` /
`tracker.py` classes directly — it shells out to the CLI you've already built and
tested, so it keeps working even if those internals change.

## Getting real stats and an accurate ID-switch timeline

Right now the backend reports `fps` and `duration` (read directly from the output
video with OpenCV) but leaves `uniqueTracks`, `idSwitches`, and `occlusionEvents`
as `null`, and the timeline will be empty — because that data lives inside your
tracker's internal state, which the CLI doesn't currently expose.

To light those up, add a small export to `tracker.py`. Wherever a track is
created (a "new" ID), and wherever your occlusion logic decides a lost track has
exceeded `MAX_AGE` and gets deleted, log an event. Something like:

```python
# in Tracker.__init__
self.events = []

# when a new track is created
self.events.append({"time": current_frame / fps, "type": "new", "track_id": new_id})

# when your reappearing-after-occlusion logic assigns a *new* ID to what was
# probably the same vehicle (the ID-switch failure mode your README documents) —
# this is a judgment call specific to your tracker, e.g. a new track appearing
# within N frames and close in position to a recently deleted one
self.events.append({"time": current_frame / fps, "type": "switch"})
```

Then, at the end of `track.py`, after the tracker finishes, write it out next to
the output video:

```python
import json
from pathlib import Path

events_json = {
    "events": [e for e in tracker.events if e["type"] == "switch"],
    "stats": {
        "uniqueTracks": tracker.next_id,  # or however you count total IDs assigned
        "idSwitches": sum(1 for e in tracker.events if e["type"] == "switch"),
        "occlusionEvents": sum(1 for e in tracker.events if e["type"] == "switch"),
        "avgConfidence": avg_confidence,  # if you're tracking this already
    },
}
Path(args.output).with_suffix(".events.json").write_text(json.dumps(events_json))
```

The backend already checks for `<output>.events.json` and will use it
automatically the moment it exists — no changes needed on the API side.

## Notes

- Jobs are stored in memory (`JOBS` dict) — fine for local/demo use. If you ever
  deploy this somewhere with multiple workers, swap it for Redis or a database.
- `allow_origins=["*"]` in CORS is fine for local development. Lock it down to
  your actual frontend origin before putting this anywhere public.
- Processing timeout is set to 30 minutes per job (`timeout=1800` in
  `subprocess.run`) — adjust for longer clips.
