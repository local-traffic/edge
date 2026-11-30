# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Real-time vehicle traffic detection system using YOLO/RF-DETR models with support for both PC (receiving video stream) and Raspberry Pi (direct camera capture). The system tracks vehicles, detects zone crossings, records events, and stores statistics in PostgreSQL and other backends.
Project has pyinfra deployment scripts

Knowledge graph of this project: `../knowledge_graph/AGENTS.md` in the umbrella repo `local-traffic/` (run from here:
`uv run --project ../tools/whylight wl outline`). Graph changes are committed in the umbrella repo, on a branch
with the same name as the edge branch. The device ↔ server contracts (`report_api_v1.md`, `pairing.md`,
`zone_lifecycle.md`) are in `../docs/`, the edge → server e2e test in `../e2e/`.


## 2. Naming Conventions (STRICT)
**Core Rule:** Variable and class names must be **domain-specific**, not structural. You are forbidden from using generic architectural nouns on their own.

### 🚫 Forbidden Names (Do NOT use these alone)
* `Manager`, `Handler`, `Helper`, `Service`, `Controller`
* `Data`, `Info`, `Item`, `Object`, `Value`, `Element`
* `Broadcaster`, `Listener`, `Observer`

### ✅ Required Naming Style
* **Structure + Domain:**
    * Bad: `Broadcaster`
    * Good: `AuctionBidBroadcaster` or `StockPriceStreamer`
    * Bad: `UserManager`
    * Good: `UserAuthenticationSession` or `AdminPrivilegeGuard`

* **Variables & Arguments:**
    * Bad: `data`, `res`, `payload`
    * Good: `incomingBidPayload`, `apiResponseJson`, `sanitizedUserInput`

* **Booleans:**
    * Must answer a specific question.
    * Bad: `valid`, `done`, `flag`
    * Good: `isEmailFormatValid`, `hasAuctionEnded`, `shouldRetryConnection`

* **Arrays/Collections:**
    * Must be plural and descriptive.
    * Bad: `list`, `items`
    * Good: `pendingApprovalQueues`, `verifiedUserList`

---

## 3. Coding Style & Behavior
* **Explicit over Implicit:** If a variable name requires a comment to explain what it holds, rename the variable instead.
* **No "YOLO" Coding:**
    * Always add type definitions (if applicable).
    * Do not leave "TODO" or incomplete mock logic unless explicitly asked.
* **Refactoring:** When asked to refactor, prioritize renaming generic terms to domain-specific terms first.


### Output
- Return code first. Explanation after, only if non-obvious.
- No inline prose. Use comments sparingly - only where logic is unclear.
- No boilerplate unless explicitly requested.

### Code Rules
- Simplest working solution. No over-engineering.
- No abstractions for single-use operations.
- No speculative features or "you might also want..."
- Read the file before modifying it. Never edit blind.
- No docstrings or type annotations on code not being changed.
- No error handling for scenarios that cannot happen.
- Three similar lines is better than a premature abstraction.

### Review Rules
- State the bug. Show the fix. Stop.
- No suggestions beyond the scope of the review.
- No compliments on the code before or after the review.

## Checks (run before finishing any change)

```bash
scripts/check.sh            # fast, ~15 s: ruff, unit tests + coverage, frontend lint + build
scripts/check.sh --full     # + video pipeline tests, changed lines >= 80 % covered vs main (~1-2 min)
scripts/check.sh --ui       # + Playwright UI tests against the app (frontend / Flask API changes)
scripts/check.sh --pi       # + whole suite on the rpi with Hailo (pyinfra run_tests.py)
```
Exit code 0 and `CHECK PASSED` = done. Failing steps print their log tail; full logs in `test_results/check/`,
coverage HTML in `test_results/coverage/`, UI screenshots in `test_results/ui/` (plus `<test>.trace.zip` for a
failed UI test: `uv run playwright show-trace <file>`).

Watching UI tests: `UI_HEADED=1 UI_SLOW_MO=300 uv run pytest tests/ui --ui -k zones`, or `PWDEBUG=1` to step
with the Playwright Inspector. `UI_BROWSER_PATH=/usr/bin/chromium` uses an installed Chromium instead of a
downloaded one (see `tests/ui/conftest.py`).

Single tests: `uv run pytest tests/test_zones.py -q`, pipeline with another detector:
`uv run pytest -m slow --model_type hailo --model_path yolov8n.hef`.

### Test videos and expected counts
- Pipeline tests run every `test_videos/<name>.<ext>` that has `test_videos/<name>.zones.yaml` next to it.
- `test_videos/<name>.expected.yaml` holds counts **counted by hand by the user**. Never edit these files.
  ```yaml
  tolerance: 0                 # optional, allowed difference per class
  known_failure: ""            # optional, non-empty = test xfails with this reason
  zones:
    Main Crossing:
      in: {car: 2}
      out: {car: 1, bicycle: 1}
    Road polygon:
      zone_enter: {car: 3}
  ```
- `test_videos/` is gitignored completely (videos of a real street, zones, expected counts): local only.

### Running the app as an agent
```bash
uv run python scripts/count_video.py test_videos/cars_2.avi    # headless counts (+ comparison with expected)
scripts/app.sh start [video] [model]    # app on http://localhost:9191 in test_results/app/, waits for the API
APP_FPS_LIMIT=5 scripts/app.sh start test_videos/biker.avi   # slower replay, e.g. for counting by hand
scripts/app.sh open /statistics         # open a page; start opens APP_PAGE (default /stream) only from a terminal
curl -s http://localhost:9191/api/zones # inspect / change zones, threshold, stats via the Flask API
scripts/app.sh logs | status | stop     # always stop when done
uv run python main.py --source <video> --report_json out.json --max_frames 300   # JSON counts + events
```
Headless runs must not write into the repo root: `count_video.py` and `app.sh` use their own run dirs, so the
real `zones.yaml`, `traffic_stats.db` and `snapshots/` stay untouched.

### Development setup
```bash
uv sync                                   # .venv with system site-packages (pyaudio comes from Debian)
(cd frontend && npm ci && npm run build)
```

### Frontend development (Vite dev server + Flask backend)
**When changing the frontend, start the backend and the Vite dev server (both in background) and check the change
in the browser at http://localhost:3000.** From the repo root:
```bash
uv run python main.py --web_stream --source test_videos/cars_2.avi --loop --model_path yolov8n.pt
npm --prefix frontend run dev
```
Vite proxies `/api/*`, `/video_feed` and `/metrics` to Flask on port 9090. Check the browser console for errors.

### Detection command examples
```bash
python main.py --source recordings/test.avi --loop                     # video file
python main.py --model_type hailo --model_path yolov8n.hef             # RPi 5 + AI Kit
python -c "import cv2; print(cv2.getBuildInformation())" | grep -i gstreamer   # GStreamer support in OpenCV
```

## Deployment to Raspberry Pi (pyinfra, user only)

Hosts are in `pyinfra/inventory.py` (local, from `inventory.example.py`). Agents never run these, see
"Autonomous work".
```bash
pyinfra pyinfra/inventory.py pyinfra/setup_host.py --limit rpi            # once per Pi
pyinfra pyinfra/inventory.py pyinfra/install_environment.py --limit rpi   # when dependencies change
pyinfra pyinfra/inventory.py pyinfra/upload_code.py --limit rpi           # code
pyinfra pyinfra/inventory.py pyinfra/deploy.py --limit rpi                # all-in-one, restarts local-traffic, checks /metrics
pyinfra pyinfra/inventory_docker.py pyinfra/install_environment.py -y     # Docker fresh-install test image
```
Add `--dry` to preview.

## Autonomous work (long unattended runs)

Claude may work for hours without the user. The `work-queue` skill (`.claude/skills/work-queue/SKILL.md`)
takes tasks from `plan/work_queue.md`. Rules for every session, attended or not:
- One branch per task from `main`; commit only after `scripts/check.sh --full` passes. Never merge or push:
  the user reviews and merges.
- Decide alone: code, tests, refactoring, plan notes, dependencies with permissive licenses.
- Wait for the user (write it in the queue, take the next task): new non-permissive dependency, deleting data or
  recordings, zone/threshold changes on a live Pi, anything in `plan/publish_public_repo.md`, changing
  `*.expected.yaml`, `.env`, `pyinfra/inventory.py`, `zones_rpi_*.yaml`.
- The only command that may touch the Pi is `scripts/check.sh --pi` (`run_tests.py --limit rpi`, host `rpi`).
- A changed count in the pipeline tests is a behaviour change: say so in the commit message.
- Regression tests go into the existing test file of the area, never a new file per bug.


#### References

- [Official Raspberry Pi AI Kit Documentation](https://www.raspberrypi.com/documentation/accessories/ai-kit.html)
- [Hailo RPi5 Examples Repository](https://github.com/hailo-ai/hailo-rpi5-examples)
- [Hailo Model Zoo](https://github.com/hailo-ai/hailo_model_zoo)
- [Hailo Community Forums](https://community.hailo.ai/)

## Architecture

### Core Design Pattern
The codebase follows a **modular, shared-core architecture**:

1. **Shared Processing Logic** (`backend/processing.py`): Main detection/tracking loop used by all platforms
2. **Unified Entry Point**: `main.py` handles both PC and RPi platforms through command-line arguments
3. **Video Source Abstraction** (`backend/video_source.py`): Unified interface for OpenCV sources, Pi Camera, and GStreamer
4. **Model Abstraction** (`backend/detectors/`): Modular detector package supporting YOLO, RF-DETR, Hailo, NCNN, and motion detection
5. **Event-Driven Architecture** (`backend/events/`): Events dispatched to listeners (DB, console, SSE, report)

### Key Architectural Concepts

**Processing Pipeline Flow:**
```
Video Source → Detector → Tracker (ByteTrack) → Motion Detectors → Zone Manager → Event Manager → Listeners
                                                                                                      ↓
                                                                  Ring Buffer → Event Video Writer ← Recording Trigger
```

**Video Source Abstraction:**
- `BaseVideoSource`: Abstract interface with `read()`, `release()`, `get_fps()`, `is_opened()`
- `OpenCVVideoSource`: Handles GStreamer streams, video files, webcams
- `PiCameraVideoSource`: Direct Pi Camera access via picamera2

**Detector Abstraction:**
- `BaseDetector`: Abstract interface with `predict(image, conf_threshold)`
- `YOLODetector`: Ultralytics YOLO models (yolov8n/s/m/l/x.pt)
- `RFDETRDetector`: RF-DETR transformer-based detector
- `HailoDetector`: Hardware-accelerated inference on Hailo-8L (RPi 5 AI Kit)

**Zone Detection System:**
- `LineZoneWrapper`: Robust line crossing detection using segment intersection (works at low framerates)
- `PolygonZoneWrapper`: Polygon zone entry/exit detection
- `ZoneManager`: Loads zones from YAML config, dispatches events

**Event System:**
- Events: `line_cross`, `zone_enter`, `zone_exit`
- Listeners implement `handle_event(event)` method
- Zones queue events per track; `EventManager` dispatches them when the track completes (with final speed) or at stream end
- Built-in listeners: `ConsoleEventListener`, `SQLiteHandler`, `PostgresHandler`, `EventBroadcaster` (SSE), `ZoneCountReport` (`--report_json`)

**Motion Detection:**
- `MovingObjectDetector`: Detects objects with significant displacement (centroid movement > threshold)
- Two separate `MovingObjectDetector` instances: one for visualization (30 frames), one for recording triggers (90 frames)

**Recording System:**
- `VideoRingBuffer`: Maintains pre-event buffer (5s on PC, 3s on RPi)
- `EventVideoWriter`: Triggered recording with pre/post-event buffers
- Recording triggered when object moves for full history length (90 frames)

### Configuration System

The system uses dataclass-based configs with platform-specific defaults:

- `ProcessingConfig`: Base configuration
- `PCConfig`: PC-optimized (yolov8s, 5s buffer, display enabled)
- `RPiConfig`: RPi-optimized (yolov8n, 3s buffer, display disabled)

Use `ProcessingConfig.from_args(args)` to create config from argparse namespace.

### Class ID Conventions

**IMPORTANT:** The codebase uses a unified class ID translation utility to ensure consistency across all detector types.

**Internal Model Formats:**
- **YOLO/Hailo/NCNN models**: 0-based class IDs (0=person, 1=bicycle, 2=car, 3=motorcycle, 5=bus, 7=truck)
- **RF-DETR models**: 1-based class IDs (1=person, 2=bicycle, 3=car, 4=motorcycle, 6=bus, 8=truck)
- **COCO_CLASSES dictionary**: 1-based class IDs (matches RF-DETR)

**Automatic Translation:**
All detectors use the `translate_class_ids_to_coco()` utility function to convert model-specific class IDs to the unified COCO 1-based format. This ensures:
- Correct class name lookups in `COCO_CLASSES` dictionary
- Consistent behavior across all detector types (YOLO, Hailo, NCNN, RF-DETR)
- No manual offset adjustments needed in zone configurations or event handlers

**For Developers:**
When adding new detector types, call `translate_class_ids_to_coco(detections)` before returning from `predict()` if the model uses 0-based indexing. Don't call it for models already using COCO 1-based format:

```python
# Example for 0-based model (YOLO, Hailo, NCNN)
from detector_utils import translate_class_ids_to_coco

def predict(self, image, conf_threshold=0.3):
    detections = self.model.predict(image)
    return translate_class_ids_to_coco(detections)  # Adds 1 to class IDs

# Example for 1-based model (RF-DETR, already COCO format)
def predict(self, image, conf_threshold=0.3):
    return self.model.predict(image)  # No translation needed
```

## Critical Implementation Details

### Zone Configuration (zones.yaml)

Zones are defined in YAML with geometry and optional class filters:

```yaml
zones:
  - name: "Main Crossing"
    type: "line"
    geometry: [[x1, y1], [x2, y2]]
    trigger_classes: ["car", "truck", "bicycle"]

  - name: "Parking Area"
    type: "polygon"
    geometry: [[x1, y1], [x2, y2], [x3, y3], [x4, y4]]
    trigger_classes: ["car"]
```

Load via `--zone_config zones.yaml` or set `ZONE_CONFIG` environment variable.

### Line Crossing Detection

The `LineZoneWrapper` uses **segment intersection** instead of simple point-in-line tests. This is critical for low-framerate scenarios (RPi) where objects may "jump" over lines between frames. The implementation:

1. Stores previous position for each tracker_id
2. Checks if segment (prev_pos → current_pos) intersects the line
3. Uses cross product method (`segments_intersect()`) for robust detection
4. Determines direction using `point_side_of_line()`
5. Marks tracker_id as crossed to prevent duplicate events

### GStreamer Pipeline

**On RPi (sender):**
```bash
rpicam-vid -t 0 --width 1280 --height 720 --framerate 30 --vflip --hflip \
  --inline --libav-format h264 -o - | \
  gst-launch-1.0 fdsrc ! h264parse ! rtph264pay config-interval=1 pt=96 ! \
  udpsink host=<PC_IP> port=9000
```

**On PC (receiver):**
```python
# In OpenCVVideoSource._get_gstreamer_pipeline()
"udpsrc port=9000 ! "
"application/x-rtp, media=(string)video, clock-rate=(int)90000, "
"encoding-name=(string)H264, payload=(int)96 ! "
"rtph264depay ! avdec_h264 ! videoconvert ! "
"video/x-raw, format=(string)BGR ! appsink drop=true"
```

### Environment Variables

Required for database storage:
```bash
POSTGRES_CONNECTION_STRING="postgresql://user:pass@host:port/dbname"
ZONE_CONFIG="zones.yaml"  # Optional, can also use --zone_config
```

### Web Streaming

Enable with `--web_stream --web_port 8080`. Access at `http://<device_ip>:8080/video_feed`.

The `WebStreamer` class runs a Flask server in a background thread serving MJPEG stream.

## Development Guidelines

### When Adding Features

1. **Shared Logic**: Add to `backend/processing.py` if used by all platforms
2. **Platform-Specific**: Modify `main.py` only if platform-specific behavior is needed (rare)
3. **Configuration**: Add new parameters to `ProcessingConfig` dataclass and update `add_common_args()`
4. **Event Listeners**: Implement `handle_event(event)` method and register with `EventManager`

### When Modifying Detection

- Detector classes must implement `predict(image, conf_threshold)` returning `supervision.Detections`
- YOLO expects BGR images, RF-DETR expects RGB
- Always use external ByteTrack for consistency across models

### When Adding Zone Types

1. Subclass `ZoneWrapper` from `backend/zones.py`
2. Implement `update(detections, event_manager, original_frame)`, `annotate(frame)`, `to_dict()`, `update_geometry()`
3. Add to the type dispatch in `ZoneManager.add_zone()`


### Performance Tuning

**Performance Benchmarks (Raspberry Pi 5 8GB + Hailo-8L):**

Tested with YOLOv8n model at 1280x720 resolution:
- **YOLO** (PyTorch): 5 fps - Standard Ultralytics inference
- **NCNN** (CPU optimized): 10 fps - 2x faster than PyTorch
- **Hailo** (AI Kit): 51 fps - 10x faster, hardware acceleration

**Recommendation**: Use Hailo for real-time applications on RPi 5 with AI Kit. NCNN is a good middle ground for RPi without Hailo hardware.

**RPi Optimizations:**
- Use yolov8n.pt (fastest YOLO nano model)
- Lower resolution: `--resolution 640x480`
- Reduce framerate: `--framerate 10`
- Use Hailo acceleration if available (51 fps vs 5 fps)

**PC Optimizations:**
- Use yolov8s/m for better accuracy
- Increase buffer sizes for longer pre-event capture
- Use RF-DETR for highest accuracy (slower)

## File Structure Reference

```
main.py                         # entry point (PC and RPi)
backend/
├── processing.py               # detection loop, ProcessingConfig, pipeline setup
├── detectors/                  # base, factory, yolo, rfdetr, ncnn, hailo, motion
├── video_source.py             # OpenCV / GStreamer / Pi Camera sources
├── zones.py                    # LineZoneWrapper, PolygonZoneWrapper
├── zone_manager.py             # loads/saves zones.yaml, perspective, camera and detection settings
├── track_manager.py, speed_calculator.py, perspective_transformation.py, stationary_utils.py
├── events/                     # event_manager, db_handler (SQLite/PostgreSQL), console_listener,
│                               # event_broadcaster (SSE), zone_count_report (--report_json)
├── video_utils.py              # ring buffer, event clip writer
├── snapshot_saver.py, decibel_meter.py, app_config.py
└── web_streamer.py             # Flask API + MJPEG stream + built frontend
frontend/                       # Vue 3 + PrimeVue (Sakai) web UI, eslint
scripts/                        # check.sh, app.sh, count_video.py
tests/                          # unit tests, test_video_pipeline.py (slow), ui/ (Playwright, --ui)
pyinfra/                        # Raspberry Pi deployment and run_tests.py
plan/                           # local plans and work_queue.md (gitignored)
zones.yaml, .env, requirements-rpi.txt, pyproject.toml
```

## Coding Standards for Generated Code

When generating or modifying code, follow these principles to ensure maintainability and clarity:

### 1. Minimize Internal State

**Principle:** Only store what's truly necessary to persist between operations. Avoid caching computed values or storing temporary data as instance variables.

**Bad - Unnecessary state:**
```python
class VehicleProcessor:
    def __init__(self):
        self.temp_detections = None
        self.last_count = 0
        self.cached_result = None

    def process(self, detections):
        self.temp_detections = detections
        self.last_count = len(detections)
        self.cached_result = self._analyze(self.temp_detections)
        return self.cached_result
```

**Good - Minimal state:**
```python
class VehicleProcessor:
    def __init__(self, model_config):
        self.model_config = model_config  # Only config persists

    def process(self, detections):
        return self._analyze(detections, self.model_config)
```

**Guidelines:**
- Pass data as function parameters, not instance variables
- Use `@property` for computed values instead of caching
- Question every `self.variable` - does it really need to persist?
- Prefer functional approaches where possible
- Code is the documentation, if readable enough the functionality doesnt need to be described indocumentation block, less is moree in this case

### 2. Use Specific, Descriptive Names

**Principle:** Variable names should reveal intent. Avoid generic names like `data`, `items`, `temp`, `result`.

**Bad - Generic names:**
```python
def process(data, flag):
    result = []
    for item in data:
        temp = item.value
        if flag and temp > 0:
            result.append(temp)
    return result
```

**Good - Specific names:**
```python
def filter_moving_vehicles(detections, include_stationary):
    vehicle_speeds = []
    for detection in detections:
        current_speed = detection.speed
        if include_stationary or current_speed > 0:
            vehicle_speeds.append(current_speed)
    return vehicle_speeds
```

**Naming Rules:**
- **Functions:** Use verbs (`calculate_speed`, `filter_zones`, `annotate_frame`)
- **Classes:** Use nouns (`ZoneManager`, `EventListener`, `VideoRingBuffer`)
- **Booleans:** Use questions (`is_active`, `has_crossing`, `should_record`)
- **Collections:** Pluralize (`detections`, `zone_events`, `tracked_vehicles`)
- **Avoid abbreviations** except standard ones (fps, url, id, api)


### 3. Eliminate Duplication (DRY)

**Principle:** Extract repeated logic into functions. Don't copy-paste code.

**Bad - Duplicated logic:**
```python
# In zone_manager.py
if vehicle_class in ["car", "truck", "bus", "motorcycle"]:
    heavy_vehicle_count += 1

# In event_handler.py
if vehicle_class in ["car", "truck", "bus", "motorcycle"]:
    record_heavy_vehicle_event(vehicle_class)

# In statistics.py
if vehicle_class in ["car", "truck", "bus", "motorcycle"]:
    update_heavy_vehicle_stats()
```

**Good - Extracted function:**
```python
# In vehicle_utils.py
def is_heavy_vehicle(vehicle_class):
    """Check if vehicle class is considered heavy for tracking purposes."""
    return vehicle_class in ["car", "truck", "bus", "motorcycle"]

# Usage everywhere:
if is_heavy_vehicle(vehicle_class):
    heavy_vehicle_count += 1
```

### 4. Add code comments only when they improve understanding, avoid banal comments

*** Bad ***
```python
    # Update in-memory settings
    self.camera_settings = settings
```

*** Good ***
```python
    self.camera_settings = settings
```

code speeks for itslef, doesnt need additional commment

**Guidelines:**
- If you write the same logic twice, extract it
- Create utility modules for shared functions
- Use composition over deep inheritance hierarchies

### 4. Reduce Complexity

**Principle:** Keep functions short, focused, and easy to understand. Avoid deep nesting.

**Function Guidelines:**
- **Length:** Aim for <20 lines; split longer functions
- **Parameters:** Max 3-4; use config objects if you need more
- **Single Responsibility:** One function does one thing
- **Early returns:** Reduce nesting with guard clauses



### 5. Project-Specific Patterns

When working with this codebase:

- **Always use `translate_class_ids_to_coco()`** for detector outputs to ensure consistent class ID format
- **Pass `supervision.Detections` objects** through the pipeline; don't extract and reconstruct
- **Event listeners should be stateless** when possible
- **Use dataclasses for configuration** objects, not dictionaries
- **Zone geometry** is always in pixel coordinates matching video resolution

### Quick Code Review Checklist

Before committing generated code, verify:

- [ ] Are all variable names specific and meaningful?
- [ ] Is any logic duplicated that could be extracted?
- [ ] Are functions <20 lines and doing one thing?
- [ ] Is state minimized to only what must persist?
- [ ] Are there magic numbers that should be named constants?
- [ ] Could any complex conditionals be extracted into named functions?
- [ ] Are there early returns to reduce nesting?


