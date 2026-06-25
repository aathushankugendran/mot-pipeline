# import argparse to handle command line arguments like --input and --class
import argparse

# import opencv for reading and writing video files
import cv2

# import our custom detector class that wraps YOLOv8
from detector import Detector

# import our custom tracker class that manages all active tracks
from tracker import Tracker

# import our drawing utilities for visualizing tracks on frames
from utils import draw_all_tracks

# define a function to parse command line arguments so the script is configurable
def parse_args():

    # create an argument parser with a description of what the script does
    parser = argparse.ArgumentParser(description="Multi-Object Tracking Pipeline")

    # add the input video argument, required so the user must always specify a video
    parser.add_argument("--input", type=str, required=True, help="path to input video file")

    # add the output video argument with a default name so it's optional
    parser.add_argument("--output", type=str, default="output.mp4", help="path to save the output video")

    # add the target class argument so the user can track persons or cars
    parser.add_argument("--class", type=str, default="vehicle", dest="target_class", help="object class to track: person or vehicle")

    # add the confidence threshold argument so the user can tune detection sensitivity
    parser.add_argument("--conf", type=float, default=0.5, help="minimum confidence threshold for detections")

    # parse and return the arguments
    return parser.parse_args()

# main function that runs the full tracking pipeline on a video
def main():

    # parse the command line arguments the user provided
    args = parse_args()

    # initialize the YOLO detector with the user specified class and confidence
    detector = Detector(confidence=args.conf, target_class=args.target_class)

    # initialize the tracker that will manage all tracks across frames
    tracker = Tracker(max_age=5, min_hits=3, iou_threshold=0.3)

    # open the input video file using opencv
    cap = cv2.VideoCapture(args.input)

    # check that the video file opened successfully
    if not cap.isOpened():
        print(f"error: could not open video file {args.input}")
        return

    # get the video properties so we can write the output with the same settings
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    # read the fps from the input video
    fps = cap.get(cv2.CAP_PROP_FPS)

    # force fps to 30 if opencv reads it incorrectly or returns an invalid value
    if fps <= 0 or fps > 120:
        fps = 30.0

    # get total frame count for progress reporting
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    # print video info so the user knows what they are processing
    print(f"processing video: {args.input}")
    print(f"resolution: {width}x{height} | fps: {fps} | total frames: {total_frames}")

    # use avc1 codec which is H.264 and plays natively on mac without speed issues
    fourcc = cv2.VideoWriter_fourcc(*"avc1")

    # create a video writer to save the output video with the corrected fps
    out = cv2.VideoWriter(args.output, fourcc, fps, (width, height))

    # initialize a frame counter to track progress
    frame_count = 0

    # loop through every frame in the video until it ends
    while True:

        # read the next frame from the video
        # ret is False when the video ends
        ret, frame = cap.read()

        # break out of the loop if there are no more frames
        if not ret:
            break

        # increment the frame counter
        frame_count += 1

        # print progress every 30 frames so the user knows the pipeline is running
        if frame_count % 30 == 0:
            print(f"processing frame {frame_count}/{total_frames}")

        # run YOLO detection on the current frame to get bounding boxes
        detections = detector.detect(frame)

        # pass detections to the tracker to update all active tracks
        # the tracker returns only confirmed tracks ready to be drawn
        active_tracks = tracker.update(detections)

        # draw all active tracks onto the frame with their bounding boxes and IDs
        frame = draw_all_tracks(frame, active_tracks)

        # write the annotated frame to the output video
        out.write(frame)

    # release the video reader and writer to free up resources
    cap.release()
    out.release()

    # print a completion message with the output file location
    print(f"done! output saved to: {args.output}")

# only run main if this script is executed directly, not when imported as a module
if __name__ == "__main__":
    main()