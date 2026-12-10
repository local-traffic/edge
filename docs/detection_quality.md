# Testing the quality of detection, tracking and counting

## Counts against hand counts
`test_videos/<name>.expected.yaml` holds counts made by hand by the user (agents never write or change them, see
`CLAUDE.md`). Compare a run with them:
```bash
uv run python scripts/count_video.py test_videos/cars_6_bike.avi                     # one video, prints MISMATCH lines
uv run python scripts/count_video.py test_videos/cars_6_bike.avi --model_path yolov8l.pt
scripts/check.sh --full                                       # pipeline tests: every video that has an expected file
```
A count can be right by accident (a false IN and a missed car), so look at the crossings too.

## Crossings and track quality
`scripts/trace_crossings.py` runs the detector once per video and model (boxes down to 0.05 confidence, cached in
`test_results/crossings/<video>/`) and replays them through the app's tracker, movement check and line zones:
```bash
uv run python scripts/trace_crossings.py test_videos/car_slow.avi --model_type yolo --model_path yolov8l.pt
uv run python scripts/trace_crossings.py test_videos/car_slow.avi --images 295-325    # annotated frames
uv run python scripts/trace_crossings.py test_videos/car_slow.avi --model_type rfdetr --conf 0.2
```
It prints:
- `crossings`: frame, track id, class and direction of every counted crossing; check them against the video.
- `missed_crossings`: a track ends on one side of a line and a new id starts close by on the other side (the
  tracker lost the object at the line), so no crossing is counted.
- `ignored_side_changes`: parked objects whose box wobbles across a line; they are not counted.
- `moving_tracks`, `moving_track_mean_frames`, `moving_track_gap_frames`, `moving_id_switches`: how many pieces the
  moving objects were split into and how often their box was missing. Fewer is better.
- `detector_ms_per_frame` of the first run (the cached run keeps it).

In the annotated frames green boxes are moving tracks, grey ones not moving, thin red ones detections below the
confidence threshold (what the tracker never sees), yellow the line.

To compare detectors, run the script per model with `--summary_json` and put the summaries side by side. Results
of 2026-12-10 (RTX 3050, ByteTrack defaults, threshold 0.3, 4 test videos): YOLOv8l had the fewest id switches
(2) and gaps, YOLOv8x the right counts on cars_6_bike, YOLOv8n many id switches (28), RF-DETR Nano many false
crossings. No model detects the bike in cars_6_bike and biker as a bicycle, only its rider as a person.
