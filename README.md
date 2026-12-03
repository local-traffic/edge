# local-traffic edge

Part of [local-traffic](https://github.com/local-traffic): [edge](https://github.com/local-traffic/edge) · [server](https://github.com/local-traffic/server) · [window mount](https://github.com/local-traffic/rpi5-window-camera-mount) · [dev-workspace](https://github.com/local-traffic/dev-workspace) · [localtraffic.live](https://localtraffic.live)

The app on the Raspberry Pi of local-traffic: it counts the traffic in your street and measures speed and noise.
Privacy first: video is processed on the device and never leaves it.

- **Count traffic** on lines (with direction) and in polygon zones, per class: car, truck, bus, motorcycle, bicycle, person
- **Measure speed** after a one-time [camera perspective & speed calibration](#camera-perspective--speed-calibration)
- **Web UI** to draw zones, watch the live stream, browse snapshots of detections and view traffic charts
- **Runs at the edge**: 51 fps on a Raspberry Pi 5 with the Hailo AI Kit, or on any PC
- **Any detector**: YOLO, RF-DETR, Hailo, NCNN or plain motion detection, tracked with ByteTrack
- **Records clips** of moving objects with pre-event buffer, and optionally the noise level in dB(A)
- **Your data stays local** in SQLite. Optionally [pair the device](#publishing-on-localtrafficlive) with
  [localtraffic.live](https://localtraffic.live) to put its counts on the public map

Planned features: see [local-traffic](https://github.com/local-traffic) (Planned).


<img src="docs/images/live-view.png" alt="Live view with zones, tracked vehicles and the event feed" width="720">


## Quick start (PC)

Needs [uv](https://docs.astral.sh/uv/) and Node.js. Tested on Linux with Python 3.13.

```bash
git clone https://github.com/local-traffic/edge.git && cd edge
uv sync
(cd frontend && npm ci && npm run build)
uv run python main.py --web_stream --source 0 --model_path yolov8n.pt
```

Open **http://localhost:9090**. Replace `--source 0` (webcam) with a video of a street, `--source traffic.mp4 --loop`, to try it without a camera.
The YOLO model downloads on first run. Draw a counting line in **Live View → Zone Tools** and watch the events come in.

## Raspberry Pi

```bash
python main.py --web_stream                                          # Pi Camera, YOLO on CPU
python main.py --web_stream --model_type hailo --model_path yolov8n.hef   # with the AI Kit
```

| Backend on RPi 5 (YOLOv8n, 1280x720) | FPS |
|---|---|
| YOLO (PyTorch, CPU) | 5 |
| NCNN (CPU) | 10 |
| **Hailo-8L AI Kit** | **51** |

Installation, Hailo setup, streaming from the Pi to a PC and one-command deployment with pyinfra: see **[Raspberry Pi setup](#raspberry-pi-setup)** below.

## Statistics

<img src="docs/images/statistics.png" alt="Traffic over time per zone" width="560">

## Configuration

### Command line

| Argument | Default | Description |
|---|---|---|
| `--source` | `picamera` | `picamera`, `gstreamer`, a video file, or a webcam index (`0`) |
| `--loop` | off | Loop a video file |
| `--web_stream` | off | Serve the web UI |
| `--web_port` | `9090` | Web UI port |
| `--model_type` | `yolo` | `yolo`, `rfdetr`, `hailo`, `ncnn`, `motion` |
| `--model_path` | `yolov8s.pt` | Model weights (`.pt`, `.hef`, NCNN folder) |
| `--conf_thresh` | `0.3` | Detection confidence threshold |
| `--ncnn_vulkan` | off | NCNN on the GPU via Vulkan |
| `--tracker` | `bytetrack` | `bytetrack` or `ocsort` |
| `--zone_config` | `zones.yaml` | Zone definitions |
| `--record_events` | off | Save video clips of moving objects |
| `--buffer_size` | `3.0` | Seconds recorded before an event |
| `--post_event` | `5.0` | Seconds recorded after an event |
| `--max_recording_time` | `20.0` | Maximum clip length in seconds |
| `--audio_device` | none | Audio input index for noise measurement (needs `pyaudio`) |
| `--resolution` | `1280x720` | Pi Camera resolution |
| `--framerate` | `15` | Pi Camera framerate |
| `--vflip`, `--hflip` | off | Flip the Pi Camera image |
| `--fps_limit` | `0` | Limit replay FPS of video files (0 = no limit) |

`python main.py --help` lists all options.

### Zones

Zones are easiest to draw in the web UI (Live View → Zone Tools); they are saved to the zone file. By hand:

```yaml
zones:
  - name: "Main Crossing"
    type: "line"
    geometry: [[0.55, 0.63], [0.94, 0.42]]
    trigger_classes: ["car", "truck", "bicycle", "person"]

  - name: "Parking"
    type: "polygon"
    geometry: [[0.47, 0.28], [0.63, 0.28], [0.70, 0.42], [0.55, 0.42]]
    trigger_classes: ["car", "truck"]
```

Coordinates are fractions of the frame width and height (0-1), so a zone file works at any resolution.
Lines count crossings in both directions, polygons report enter and exit.

### Camera perspective & speed calibration

Speed needs a mapping from image pixels to meters on the road. In the web UI open **Setting → Camera Perspective & Speed Calibration**:

1. Drag the 4 corner handles onto a rectangle on the road plane whose size you know: road markings, parking spots, a measured stretch of pavement
2. Enter the real lengths of its top, left and bottom edges in meters

The 5x5 grid shows how the view will be rectified. The calibration is saved automatically to the zone file (`perspective_transform`); from then on events include the object's speed and the Statistics page shows a speed histogram. **Reset to Default** moves the handles back to their starting position.

<img src="docs/images/perspective-calibration.png" alt="Camera perspective & speed calibration with four corner handles and edge lengths" width="560">

### Publishing on localtraffic.live

To put the device on the public map, pair it with [localtraffic.live](https://localtraffic.live): sign in there,
open **My devices**, press **Add device**, and paste the pairing link (valid for 15 minutes) into
**Setting → Server & Remote Access** on the device. It then sends counts in 5-minute intervals and, visible only
to you, a still snapshot of the camera view. Video never leaves the device. **Unpair** stops it.

### Storage

Events are written to SQLite (`traffic_stats.db`).

`ZONE_CONFIG` in `.env` sets the zone file when `--zone_config` is not given.

## Raspberry Pi setup

Runs on Raspberry Pi 4 or 5 with Raspberry Pi OS Trixie (64-bit) and a Pi Camera. A Raspberry Pi 5 with the AI Kit / AI HAT+ (Hailo-8L) gives real-time detection.

### WiFi

```bash
nmcli dev wifi list                              # available networks
sudo nmcli --ask dev wifi connect "Wifi SSID"    # asks for the password
```

The network is saved and reconnects after a reboot.

### Automated install (recommended)

The [pyinfra scripts](pyinfra/README.md) install system packages, the venv, the systemd service and the code from your PC:

```bash
cp pyinfra/inventory.example.py pyinfra/inventory.py   # fill in host, ssh user, main.py args
pyinfra pyinfra/inventory.py pyinfra/setup_host.py --limit rpi   # once per Pi (Docker, Hailo driver)
pyinfra pyinfra/inventory.py pyinfra/deploy.py --limit rpi       # env + code + service, idempotent
```

The web UI is then at `http://<rpi-host>:9090`.

### Manual install

```bash
sudo apt update
sudo apt install -y hailo-all python3-numpy python3-opencv python3-picamera2 python3-libcamera \
    python3-pyaudio python3-psycopg2 python3-yaml python3-dotenv python3-psutil python3-flask \
    python3-flask-cors python3-shapely python3-scipy python3-matplotlib python3-pandas \
    python3-sklearn python3-requests python3-pil python3-loguru python3-git python3-regex \
    python3-torch python3-torchvision

git clone https://github.com/local-traffic/edge.git && cd edge
python3 -m venv --system-site-packages venv
venv/bin/pip install -r requirements-rpi.txt
venv/bin/pip uninstall -y opencv-python opencv-python-headless   # keep the GStreamer-enabled system cv2
```

Skip `hailo-all` if you have no AI Kit. Do not pin `numpy<2`: `hailo-all` on Trixie is built against the system numpy 2.x.

Build the web UI (on the Pi or on your PC and copy `frontend/dist` over):

```bash
cd frontend && npm ci && npm run build
```

### Run

```bash
venv/bin/python main.py --web_stream                                   # Pi Camera, YOLO on CPU
venv/bin/python main.py --web_stream --vflip --hflip                   # camera mounted upside down
venv/bin/python main.py --web_stream --resolution 640x480 --framerate 10
venv/bin/python main.py --web_stream --model_type hailo --model_path yolov8n.hef
venv/bin/python main.py --web_stream --model_type ncnn --model_path yolov8n_ncnn_model
```

### Hailo AI Kit

```bash
sudo apt install -y dkms hailo-all
sudo reboot
hailortcli fw-control identify      # should print the device
```

On the M.2 HAT (the AI HAT+ configures itself) enable PCIe Gen3: `sudo raspi-config` → Advanced Options → PCIe Speed → Yes.

Download a compiled model:

```bash
wget https://hailo-model-zoo.s3.eu-west-2.amazonaws.com/ModelZoo/Compiled/v2.12.0/hailo8l/yolov8n.hef
```

Custom models must be compiled to HEF with the Hailo Dataflow Compiler, see the [Hailo Model Zoo](https://github.com/hailo-ai/hailo_model_zoo).

### NCNN

```bash
yolo export model=yolov8n.pt format=ncnn    # creates yolov8n_ncnn_model/
python main.py --model_type ncnn --model_path yolov8n_ncnn_model --ncnn_vulkan   # Vulkan GPU, drop the flag for CPU
```

### Stream from the Pi, detect on a PC

On the Pi:

```bash
rpicam-vid -t 0 --width 1280 --height 720 --framerate 30 --vflip --hflip --inline --libav-format h264 -o - | \
  gst-launch-1.0 fdsrc ! h264parse ! rtph264pay config-interval=1 pt=96 ! udpsink host=<PC_IP> port=9000
```

On the PC (needs OpenCV built with GStreamer, see [troubleshooting](#troubleshooting)):

```bash
uv run python main.py --web_stream --source gstreamer
```

Check the stream without detection:

```bash
gst-launch-1.0 udpsrc port=9000 ! application/x-rtp, media=video, clock-rate=90000, encoding-name=H264, payload=96 ! \
  rtph264depay ! h264parse ! avdec_h264 ! autovideosink sync=false
```

### Service

```bash
sudo journalctl -u local-traffic -f
sudo systemctl restart local-traffic
sudo systemctl status local-traffic
```

### Performance tips

- `yolov8n` is the fastest YOLO model; use Hailo or NCNN where possible
- 640x480 and 10-15 fps are enough for counting and much lighter than 1280x720
- Add a heatsink or fan for continuous operation

## Development

### Frontend with hot reload

```bash
uv run python main.py --web_stream --source my-traffic.mp4 --loop --model_path yolov8n.pt   # backend on :9090
cd frontend && npm run dev                                                                  # UI on :3000
```

Vite proxies `/api`, `/video_feed` and `/metrics` to the backend.

### Tests

```bash
uv run pytest                    # all tests
uv run pytest -m "not slow"      # skip the video pipeline tests
uv run pytest --model_type hailo --model_path yolov8n.hef
```

Pipeline tests run every `test_videos/<name>.<ext>` that has a `test_videos/<name>.zones.yaml` next to it.

On the Pi with its Hailo model (log in `test_results/rpi_pytest.log`):

```bash
pyinfra pyinfra/inventory.py pyinfra/run_tests.py --limit rpi -y
```

### Architecture

```
Video source → Detector → Tracker (ByteTrack) → Zones → Events → SQLite / web UI
                                                  ↓
                              Ring buffer → event clip recorder
```

| Path | Role |
|---|---|
| `main.py` | entry point for PC and Raspberry Pi |
| `backend/processing.py` | detection loop, configuration, pipeline setup |
| `backend/video_source.py` | OpenCV, GStreamer and Pi Camera sources |
| `backend/detectors/` | YOLO, RF-DETR, Hailo, NCNN and motion detectors |
| `backend/zone_manager.py`, `backend/zones.py` | line and polygon zones |
| `backend/events/` | event dispatch, SQLite storage |
| `backend/speed_calculator.py` | speed from perspective calibration |
| `backend/web_streamer.py` | Flask API and MJPEG stream |
| `frontend/` | Vue web UI |
| `pyinfra/` | Raspberry Pi deployment |

### Deployment

See [pyinfra/README.md](pyinfra/README.md).

## Troubleshooting

**`--source gstreamer` cannot open the stream**
OpenCV needs GStreamer support. Check with:
```bash
python -c "import cv2; print(cv2.getBuildInformation())" | grep -i gstreamer
```
On the Pi use the system OpenCV (`python3-opencv` + a venv with `--system-site-packages`). On a PC install an OpenCV build with GStreamer.

**Zone events do not fire**
- Zone coordinates are fractions of the frame (0-1), not pixels
- The object class must be in the zone's `trigger_classes`

**Recording does not start**
- Run with `--record_events`
- An object has to keep moving for 90 frames (3 s at 30 fps) before a clip is recorded
- Increase `--buffer_size` / `--post_event` for longer clips

**Hailo is not detected**
```bash
lspci | grep Hailo
hailortcli fw-control identify
sudo dmesg | grep -i pcie
```
`/etc/modprobe.d/hailo_pci.conf` should contain `options hailo_pci force_desc_page_size=4096`.
If the GStreamer Hailo plugins fail to load, delete `~/.cache/gstreamer-1.0/registry.aarch64.bin`.

**Hailo model output looks wrong**
Check whether the HEF includes NMS post-processing; print the output keys and shapes in `HailoDetector.predict()`.

**Noise level is always 0 dB(A)**
Noise measurement needs `pyaudio` (`sudo apt install python3-pyaudio`) and `--audio_device <index>`, or pick the device in the web UI.

## Acknowledgements

Built on [Ultralytics YOLO](https://github.com/ultralytics/ultralytics), [Supervision](https://github.com/roboflow/supervision), [RF-DETR](https://github.com/roboflow/rf-detr) and [BoxMOT](https://github.com/mikel-brostrom/boxmot), and started from Roboflow's [tracking and counting tutorial](https://blog.roboflow.com/yolov8-tracking-and-counting/).
