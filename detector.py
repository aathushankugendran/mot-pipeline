# import the YOLO class from the ultralytics library which gives us our pre-trained detector
from ultralytics import YOLO

# import opencv which we use to read video frames and draw on them
import cv2

# define a Detector class to keep all detection logic in one place
class Detector:

    # constructor with default values so it works out of the box
    def __init__(self, model_size="yolov8n.pt", confidence=0.5, target_class="vehicle"):

        # load the YOLOv8 nano model, downloads automatically on first run if not cached
        self.model = YOLO(model_size)

        # store the confidence threshold, detections below this get ignored
        self.confidence = confidence

        # YOLO class IDs for vehicles:
        # 2 = car, 3 = motorcycle, 5 = bus, 7 = truck
        # we track all of these since they are all road vehicles
        self.vehicle_class_ids = {2, 3, 5, 7}

        # store the target class string for reference
        self.target_class = target_class

    # takes a single video frame and returns all detected boxes
    def detect(self, frame):

        # run YOLO on the frame, verbose=False silences the console output
        results = self.model(frame, verbose=False)[0]

        # empty list we'll fill with detected bounding boxes
        boxes = []

        # loop through every detection YOLO found in this frame
        for box in results.boxes:

            # get the class ID of this detection, convert to int
            class_id = int(box.cls[0])

            # get how confident YOLO is about this detection
            confidence = float(box.conf[0])

            # if tracking vehicles, accept cars, trucks, buses, motorcycles
            if self.target_class == "vehicle":

                # check if this detection is any kind of vehicle
                if class_id in self.vehicle_class_ids and confidence >= self.confidence:

                    # get the bounding box corners
                    x1, y1, x2, y2 = map(int, box.xyxy[0])

                    # add this box with its class id so we can label it correctly
                    boxes.append((x1, y1, x2, y2, confidence, class_id))

            # if tracking people keep the original person logic
            elif self.target_class == "person":

                # class 0 is person in YOLO
                if class_id == 0 and confidence >= self.confidence:

                    # get the bounding box corners
                    x1, y1, x2, y2 = map(int, box.xyxy[0])

                    # add this box with class id 0 for person
                    boxes.append((x1, y1, x2, y2, confidence, class_id))

        return boxes