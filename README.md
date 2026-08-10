# mot-pipeline

A Multi-Object Tracking (MOT) pipeline that detects and tracks vehicles across video frames. Each vehicle is assigned a unique ID that persists as it moves through the scene, even when it briefly disappears behind another object.

---

## How It Works (Simple Version)

Think of it like this: imagine you are watching a busy intersection from above and you want to follow each car with your eyes. Every time a new car appears, you give it a number. As it moves, you keep your eye on it. If it goes behind a truck for a second, you guess where it went. When it reappears, you recognize it and keep the same number.

This pipeline does exactly that, automatically, on any video.

Three steps happen on every frame:

1. Detect — YOLOv8 scans the frame and draws boxes around every vehicle it sees
2. Predict — A Kalman Filter estimates where each tracked vehicle will be next frame based on how it was moving
3. Match — The Hungarian Algorithm figures out which new detection belongs to which existing track

## Live Dashboard & Google Drive Test Run Output Link
**Live dashboard:** [mot](https://main.d8wellit0hdo6.amplifyapp.com/)

**Access the videos here -->** https://drive.google.com/drive/folders/1IZcbeAeq4SruEtDUJjsixZZBF3YnetZB?usp=sharing

---

## Setup

```bash
pip install -r requirements.txt
```

## Usage

```bash
python track.py --input video.mp4 --class vehicle --conf 0.5
```

Arguments:
- --input: path to your input video file (required)
- --output: where to save the output video (default: output.mp4)
- --class: what to track, vehicle or person (default: vehicle)
- --conf: how confident YOLO needs to be before accepting a detection, 0 to 1 (default: 0.5)

Example:

```bash
python track.py --input street.mp4 --output tracked.mp4 --class vehicle --conf 0.4
```

## Docker

```bash
docker build -t mot-pipeline .
docker run -v $(pwd):/app mot-pipeline python track.py --input video.mp4
```

---

## Algorithmic Choices

### Detection — YOLOv8n

YOLOv8 is a modern object detector that processes an entire frame in one pass and outputs bounding boxes with confidence scores. We use the nano variant which is the smallest and fastest version, accurate enough for vehicles in traffic footage while running efficiently on a standard CPU. It detects cars, trucks, buses, and motorcycles out of the box using class IDs defined in the COCO dataset.

### Motion Modeling — Kalman Filter

The Kalman Filter is a mathematical tool that predicts where a moving object will be in the next frame, based on where it has been. It maintains an 8-dimensional state vector for each tracked object containing its position (x, y, width, height) and velocity (vx, vy, vw, vh).

Every frame it does two things:

- Predict: projects the current state forward using a constant-velocity motion model
- Update: when a real detection is found, it corrects the prediction using the actual measurement

This means even if the detector misses a vehicle for a few frames, the tracker keeps estimating where it should be.

### Assignment — Hungarian Algorithm

When we have 10 existing tracks and 10 new detections, we need to figure out which detection belongs to which track. We do this by building a cost matrix where each cell contains 1 minus IoU between a predicted track position and a detection box. IoU (Intersection over Union) measures how much two boxes overlap, where 1 means perfect overlap and 0 means no overlap at all. The Hungarian Algorithm then finds the globally optimal matching that minimizes total cost, ensuring every track gets assigned to its best matching detection.

### Track Lifecycle

- A new detection with no matching track creates a new track with a unique ID
- A track must be matched for 3 consecutive frames before its box is drawn, which filters out false positive detections that flicker for 1 to 2 frames
- A track that goes unmatched for 5 consecutive frames is deleted, which cleans up vehicles that have left the scene

---

## Occlusion Analysis

Occlusion is when one object blocks another from the cameras view. For example, a car driving behind a truck disappears from the frame temporarily.

In the test sequence, a vehicle in the left lane passes behind a road sign between approximately frames 210 and 220. During this window, YOLOv8 produces no bounding box for that vehicle because it cannot see it.

Each frame without a detection, the tracks age counter increments. The Kalman Filter keeps predicting the vehicles position using its last known velocity, but with no real measurement to correct it, the prediction drifts and uncertainty grows. This is represented mathematically by the error covariance matrix P growing each frame:

P = F @ P @ F.T + Q

Where F is the state transition matrix and Q is the process noise. The longer we go without a measurement, the less confident we are about where the object actually is.

Since the occlusion in our test clip lasts longer than MAX_AGE = 5 frames, the track is deleted before the vehicle reappears. When it becomes visible again, the detector picks it up as a brand new object and assigns it a new ID. This is called an ID switch and it is the primary failure mode of our tracker.

---

## Future Improvements

### 1. Appearance-Based Re-Identification

Our current tracker only uses spatial overlap (IoU) to match detections to tracks. This fails when a vehicle reappears after a long occlusion because the predicted position has drifted too far. The fix is to also compare what the vehicle looks like using its appearance embedding. A lightweight re-ID model like OSNet can compute a feature vector for each detected crop. By combining IoU with cosine similarity between appearance embeddings in the cost matrix, the tracker can correctly re-associate vehicles even after long occlusions. This would directly improve the IDF1 metric which specifically measures ID consistency.

### 2. Adaptive Kalman Filter Noise

Our process noise matrix Q is a fixed constant, which assumes vehicles always move with the same degree of unpredictability. In production this breaks down when a camera pans, zooms, or shakes, introducing motion that has nothing to do with the vehicles themselves. The fix is ego-motion compensation: estimate how the camera itself is moving each frame using optical flow or IMU data and subtract that from the predicted state before matching. Alternatively, Q can be learned online from recent prediction errors, making the filter self-tuning across different camera setups and environments.
