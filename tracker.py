# import numpy for matrix operations used in IoU calculation
import numpy as np

# import linear_sum_assignment which is scipy's implementation of the hungarian algorithm
# this solves the optimal assignment problem between detections and existing tracks
from scipy.optimize import linear_sum_assignment

# import our custom kalman filter class
from kalman_filter import KalmanFilter

# define a single Track object that represents one tracked object across frames
class Track:

    # class level counter that increments every time a new track is created
    # this ensures every track gets a globally unique ID
    id_counter = 0

    # constructor creates a new track from an initial detection
    def __init__(self, bbox, class_id=2):

        # assign a unique ID to this track and increment the counter for the next track
        Track.id_counter += 1
        self.id = Track.id_counter

        # create a kalman filter instance dedicated to this track
        self.kf = KalmanFilter()

        # initialize the kalman filter with the first detected position
        self.kf.initialize(bbox)

        # count how many consecutive frames this track has been matched to a detection
        # we use this to avoid showing tracks that only appeared for one frame (false positives)
        self.hits = 1

        # count how many consecutive frames this track has NOT been matched to any detection
        # when this exceeds MAX_AGE we delete the track
        self.age = 0

        # store the most recent bounding box for drawing purposes
        self.bbox = bbox

        # store the class id so we can label car vs truck vs bus correctly
        # 2 = car, 3 = motorcycle, 5 = bus, 7 = truck
        self.class_id = class_id

    # called every frame this track is successfully matched to a detection
    def update(self, bbox, class_id=None):

        # update the kalman filter with the real detected position to correct our prediction
        self.kf.update(bbox)

        # store the new bounding box
        self.bbox = bbox

        # update class id if a new one is provided, keeps the label accurate
        if class_id is not None:
            self.class_id = class_id

        # increment hit count since we found a match this frame
        self.hits += 1

        # reset age to 0 because we just saw this object again
        self.age = 0

    # called every frame this track is NOT matched to any detection
    def predict(self):

        # ask the kalman filter to predict where the object will be next frame
        self.bbox = self.kf.predict()

        # increment age since we did not see this object this frame
        self.age += 1

    # returns whether this track is confirmed enough to display on screen
    def is_confirmed(self):

        # only show tracks that have been matched at least 3 times
        # this filters out false positive detections that appear for just 1-2 frames
        return self.hits >= 3


# define the main Tracker class that manages all active tracks across the video
class Tracker:

    # constructor sets up the tracker with tunable parameters
    def __init__(self, max_age=5, min_hits=3, iou_threshold=0.3):

        # maximum number of frames a track can go unmatched before being deleted
        # higher = tracker holds onto lost objects longer (good for long occlusions)
        self.max_age = max_age

        # minimum number of hits before a track is displayed on screen
        self.min_hits = min_hits

        # minimum IoU overlap required to consider a detection and track as a match
        # below this threshold they are considered different objects
        self.iou_threshold = iou_threshold

        # list of all currently active Track objects
        self.tracks = []

    # main method called every frame with the list of detections from YOLO
    def update(self, detections):

        # step 1: predict new positions for all existing tracks using their kalman filters
        for track in self.tracks:
            track.predict()

        # step 2: if there are no detections this frame, skip matching entirely
        if len(detections) == 0:

            # remove tracks that have been missing too long
            self.tracks = [t for t in self.tracks if t.age <= self.max_age]

            # return whatever confirmed tracks remain
            return self._get_confirmed_tracks()

        # step 3: build the IoU cost matrix between all tracks and all detections
        # rows = existing tracks, columns = new detections
        cost_matrix = self._build_cost_matrix(detections)

        # step 4: run the hungarian algorithm to find the optimal assignment
        # row_indices and col_indices are paired: track[row_i] matched to detection[col_i]
        row_indices, col_indices = linear_sum_assignment(cost_matrix)

        # step 5: process the matches, unmatched tracks, and unmatched detections
        matched_track_ids = set()
        matched_detection_ids = set()

        # loop through each matched pair from the hungarian algorithm
        for row, col in zip(row_indices, col_indices):

            # check if the IoU is actually good enough to count as a real match
            # hungarian algorithm always finds AN assignment, even bad ones, so we threshold
            if cost_matrix[row, col] < 1 - self.iou_threshold:

                # extract the class id from the detection tuple if it exists
                # detections are (x1, y1, x2, y2, confidence, class_id)
                det_class_id = int(detections[col][5]) if len(detections[col]) > 5 else None

                # update the matched track with the real detection position and class id
                self.tracks[row].update(detections[col][:4], det_class_id)

                # record which tracks and detections were successfully matched
                matched_track_ids.add(row)
                matched_detection_ids.add(col)

        # step 6: create new tracks for detections that weren't matched to any existing track
        for i, det in enumerate(detections):

            # if this detection was not matched to any track it is a new object
            if i not in matched_detection_ids:

                # extract class id from detection tuple if it exists
                det_class_id = int(det[5]) if len(det) > 5 else 2

                # create a brand new track starting at this detection's position and class id
                self.tracks.append(Track(det[:4], class_id=det_class_id))

        # step 7: remove tracks that have been missing for too long
        self.tracks = [t for t in self.tracks if t.age <= self.max_age]

        # step 8: return only the confirmed tracks for drawing on the video frame
        return self._get_confirmed_tracks()

    # builds a cost matrix where each cell is 1 - IoU(track_i, detection_j)
    # lower cost = better match, which is what the hungarian algorithm minimizes
    def _build_cost_matrix(self, detections):

        # initialize the cost matrix with ones (worst possible cost = no overlap)
        cost_matrix = np.ones((len(self.tracks), len(detections)), dtype=float)

        # fill in each cell with 1 - IoU so better matches have lower cost
        for i, track in enumerate(self.tracks):
            for j, det in enumerate(detections):

                # compute IoU between this track's predicted box and this detection's box
                iou = self._compute_iou(track.bbox, det[:4])

                # subtract from 1 because hungarian minimizes cost but we want to maximize IoU
                cost_matrix[i, j] = 1 - iou

        return cost_matrix

    # computes intersection over union between two bounding boxes
    # IoU measures how much two boxes overlap: 0 = no overlap, 1 = perfect overlap
    def _compute_iou(self, box1, box2):

        # unpack both boxes into their corner coordinates
        x1_1, y1_1, x2_1, y2_1 = box1
        x1_2, y1_2, x2_2, y2_2 = box2

        # find the coordinates of the intersection rectangle
        # the intersection starts at the maximum of the top-left corners
        inter_x1 = max(x1_1, x1_2)
        inter_y1 = max(y1_1, y1_2)

        # the intersection ends at the minimum of the bottom-right corners
        inter_x2 = min(x2_1, x2_2)
        inter_y2 = min(y2_1, y2_2)

        # compute intersection area, max with 0 to handle non-overlapping boxes
        inter_area = max(0, inter_x2 - inter_x1) * max(0, inter_y2 - inter_y1)

        # compute the area of each individual box
        area1 = (x2_1 - x1_1) * (y2_1 - y1_1)
        area2 = (x2_2 - x1_2) * (y2_2 - y1_2)

        # compute union area: total area covered by both boxes minus the overlap
        union_area = area1 + area2 - inter_area

        # avoid division by zero if both boxes have zero area
        if union_area == 0:
            return 0

        # return IoU: how much of the union is covered by the intersection
        return inter_area / union_area

    # returns only tracks that are confirmed and active enough to display
    def _get_confirmed_tracks(self):

        # filter to tracks that have enough hits to be considered real objects
        return [t for t in self.tracks if t.is_confirmed()]