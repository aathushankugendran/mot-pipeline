# import numpy for matrix math, all kalman filter equations run on numpy arrays
import numpy as np

# define the KalmanFilter class to track a single object's position and velocity
class KalmanFilter:

    # constructor initializes all the matrices the kalman filter needs
    def __init__(self):

        # state vector has 8 values: [x, y, w, h, vx, vy, vw, vh]
        # x, y = center of box, w, h = width and height, vx, vy, vw, vh = velocities
        self.state = None

        # state transition matrix F: tells the filter how the state evolves each frame
        # this encodes a constant velocity model: new position = old position + velocity
        self.F = np.array([
            [1, 0, 0, 0, 1, 0, 0, 0],  # x = x + vx
            [0, 1, 0, 0, 0, 1, 0, 0],  # y = y + vy
            [0, 0, 1, 0, 0, 0, 1, 0],  # w = w + vw
            [0, 0, 0, 1, 0, 0, 0, 1],  # h = h + vh
            [0, 0, 0, 0, 1, 0, 0, 0],  # vx = vx (velocity stays constant)
            [0, 0, 0, 0, 0, 1, 0, 0],  # vy = vy
            [0, 0, 0, 0, 0, 0, 1, 0],  # vw = vw
            [0, 0, 0, 0, 0, 0, 0, 1],  # vh = vh
        ], dtype=float)

        # measurement matrix H: maps state space to measurement space
        # we can only observe x, y, w, h directly (not velocities) so we extract just those 4
        self.H = np.array([
            [1, 0, 0, 0, 0, 0, 0, 0],  # observe x
            [0, 1, 0, 0, 0, 0, 0, 0],  # observe y
            [0, 0, 1, 0, 0, 0, 0, 0],  # observe w
            [0, 0, 0, 1, 0, 0, 0, 0],  # observe h
        ], dtype=float)

        # process noise covariance Q: how much we trust the motion model
        # higher values = we expect more unpredictable movement
        self.Q = np.eye(8, dtype=float) * 0.01

        # measurement noise covariance R: how much we trust the detector
        # higher values = we trust YOLO less and rely more on prediction
        self.R = np.eye(4, dtype=float) * 10

        # error covariance matrix P: represents our uncertainty about the current state
        # initialized high because we are very uncertain at the start
        self.P = np.eye(8, dtype=float) * 100

    # initialize the state when a new track is first created from a detection
    def initialize(self, bbox):

        # unpack the bounding box corners from YOLO format
        x1, y1, x2, y2 = bbox

        # convert from corner format to center format because kalman filter works better with centers
        cx = (x1 + x2) / 2  # center x
        cy = (y1 + y2) / 2  # center y
        w = x2 - x1         # width
        h = y2 - y1         # height

        # set initial state with zero velocities since we have no motion history yet
        self.state = np.array([cx, cy, w, h, 0, 0, 0, 0], dtype=float)

    # predict step: estimate where the object will be in the next frame
    def predict(self):

        # apply state transition: multiply F by current state to get predicted state
        # this moves the position forward by one step using the current velocity
        self.state = self.F @ self.state

        # update error covariance: uncertainty grows during prediction because we are guessing
        self.P = self.F @ self.P @ self.F.T + self.Q

        # return the predicted bounding box in corner format for IoU matching
        return self._state_to_bbox()

    # update step: correct our prediction using the actual detection from YOLO
    def update(self, bbox):

        # unpack the detected bounding box corners
        x1, y1, x2, y2 = bbox

        # convert detection to center format to match our state representation
        cx = (x1 + x2) / 2
        cy = (y1 + y2) / 2
        w = x2 - x1
        h = y2 - y1

        # pack into a measurement vector (only position, no velocity)
        measurement = np.array([cx, cy, w, h], dtype=float)

        # compute innovation: difference between what we measured and what we predicted
        innovation = measurement - self.H @ self.state

        # compute innovation covariance: combined uncertainty of prediction and measurement
        S = self.H @ self.P @ self.H.T + self.R

        # compute kalman gain: how much we trust the measurement vs our prediction
        # high gain = trust measurement more, low gain = trust prediction more
        K = self.P @ self.H.T @ np.linalg.inv(S)

        # correct the state by blending prediction and measurement using kalman gain
        self.state = self.state + K @ innovation

        # update error covariance: uncertainty shrinks after we get a real measurement
        self.P = (np.eye(8) - K @ self.H) @ self.P

    # helper method to convert internal state format back to corner bbox format for drawing
    def _state_to_bbox(self):

        # extract center and size from state vector
        cx, cy, w, h = self.state[:4]

        # convert back to corner format (x1, y1, x2, y2)
        x1 = int(cx - w / 2)
        y1 = int(cy - h / 2)
        x2 = int(cx + w / 2)
        y2 = int(cy + h / 2)

        return x1, y1, x2, y2