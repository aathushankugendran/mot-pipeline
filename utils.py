# import opencv for drawing boxes and text on video frames
import cv2

# import numpy for color generation math
import numpy as np

# maps YOLO class IDs to human readable vehicle labels
CLASS_LABELS = {
    0: "Person",
    2: "Car",
    3: "Motorcycle",
    5: "Bus",
    7: "Truck"
}

# generates a unique BGR color for each track ID
def get_color(track_id):

    # multiply by a large prime to spread colors far apart
    np.random.seed(track_id * 9973)

    # generate a random BGR color between 50 and 255 to avoid dark colors
    color = tuple(int(c) for c in np.random.randint(50, 255, size=3))

    return color

# draws a bounding box and ID label on the frame for a single tracked object
def draw_track(frame, bbox, track_id, class_id=2):

    # unpack the bounding box corners
    x1, y1, x2, y2 = bbox

    # get a unique consistent color for this track ID
    color = get_color(track_id)

    # get the human readable label for this class ID, default to Vehicle
    label_text = CLASS_LABELS.get(class_id, "Vehicle")

    # combine the vehicle type and track ID into one label
    label = f"{label_text} ID:{track_id}"

    # draw the bounding box rectangle on the frame
    cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)

    # get the size of the label text for the background rectangle
    (text_w, text_h), baseline = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)

    # draw a filled rectangle behind the text for readability
    cv2.rectangle(frame, (x1, y1 - text_h - baseline - 4), (x1 + text_w, y1), color, -1)

    # draw the label text in white over the colored background
    cv2.putText(frame, label, (x1, y1 - baseline - 2), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

    return frame

# draws all active tracked objects onto a single frame
def draw_all_tracks(frame, tracks):

    # loop through every confirmed active track
    for track in tracks:

        # get class id if available, default to car
        class_id = getattr(track, "class_id", 2)

        # draw this track's box and label onto the frame
        draw_track(frame, track.bbox, track.id, class_id)

    return frame