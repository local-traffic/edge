# Analysis – Cheaper edge hardware for counting

Status: analysis from 2026-12-05, section 5 added 2026-12-07, made by Claude from web research. Frame rates are from vendor pages, community
benchmarks or estimates where marked; prices are secondhand (2022–2026), moved a lot in 2026 with memory prices
and must be checked again before buying. Nothing here was measured on our hardware.

## 1. Question

Is there a platform much cheaper than **Raspberry Pi 5 + Hailo-8L** (51 fps YOLOv8n at 1280×720) for a street
window counter that counts **pedestrians, cyclists and cars**? Is an ESP32 camera enough? Speed measurement and
dangerous situations need more compute and may stay on the full station.

## 2. What counting needs

Counting crosses a line, so the tracker must see each object in about 3–5 frames.

| task | frame rate | why |
|---|---|---|
| pedestrians, cyclists | 1–3 fps | slow, long in view |
| cars | ≥ 4–5 fps | 50 km/h ≈ 14 m/s crosses a 15–20 m view in ≈ 1.2 s |
| speed | ≥ 15 fps | plus the camera calibration |
| dangerous situations | ≥ 15 fps | stable tracks of several objects |

Lower input resolution shrinks distant objects: at 224×224 a pedestrian 30 m away is a few pixels tall, so a
cheap device needs a close, narrow view of the street.

## 3. Microcontrollers and small NPUs

| platform | cost incl. camera | performance | counting |
|---|---|---|---|
| ESP32-CAM (original ESP32) | ~$6–10 | no vector unit; YOLO unusable | no |
| ESP32-S3 (XIAO S3 Sense, …) | ~$10–15 | `espdet_pico` > 7 fps at 224×224; YOLO11n at 640 far below 1 fps | pedestrians and cyclists; cars only on a short close view |
| ESP32-P4 (MIPI CSI, AI extensions) | ~$20–40 dev board | `espdet_pico` > 18 fps at 224×224; YOLO11n / YOLO26n ≈ 0.5–2.5 s per frame | all three classes with a small model; no speed |
| Grove Vision AI V2 (Cortex-M55 + Ethos-U55) | ~$24 + an ESP32 for WiFi | ≈ 30 fps on a small model (model not stated), 0.35 W | yes; low power, solar possible |
| Luckfox Pico (RV1106, 0.5–1 TOPS NPU, Linux) | ~$20–40 + SC3336 camera ~$9 | YOLOv5/v8n at reduced resolution, ≈ 10–20 fps (community reports, not verified) | yes; single Cortex-A7, lean C/C++ pipeline |

Costs of the ESP route:
- Espressif's pedestrian model detects persons only; car, bicycle and person need a model trained with
  `esp-detection` (our recordings are training data).
- The firmware is C++ on ESP-IDF: tracking, zones and the report API client are rewritten. A simple IoU tracker
  and one counting line are enough for counting.
- Cheaper pipeline: frame differencing at low resolution finds moving blobs, a small classifier labels only those
  crops. The edge app's `motion` backend can test the idea on a PC first.

Camera-less alternative: a 24 GHz vehicle radar (e.g. HLK-LD2451, ~$10) gives counts and speed in the dark and
records no image, but does not tell a cyclist from a pedestrian. ESP32-S3 camera + radar ≈ $25.

## 4. Rockchip boards (NPU, Linux)

All RK3588/RK3588S boards and the RK3576 have a 6 TOPS NPU, used through `rknn-toolkit2` (convert on a PC) and
`rknn-toolkit-lite2` (Python on the board).

| board | SoC | price (source date) | notes |
|---|---|---|---|
| [Radxa ZERO 3W](https://docs.radxa.com/en/zero/zero3?model=zero-3e) | RK3566, 0.8 TOPS | $15 (1 GB) – $66 (8 GB), 2023 | Pi Zero 2W size, CSI (Pi Camera V1.3 / V2), Debian: the Python stack mostly carries over |
| [Radxa ROCK 4D](https://docs.radxa.com/en/rock4/rock4d) | RK3576, 6 TOPS | ~€52 (4 GB), ~€74.50 (8 GB), 2026 | Pi layout, PoE, CSI; **the only Rockchip board clearly cheaper than Pi 5 + Hailo** |
| [Orange Pi 5](https://www.cnx-software.com/2022/11/11/orange-pi-5-most-affordable-rockchip-rk3588s-sbc/) | RK3588S | $60+ at launch, $189+ in 2026 | up to 3 cameras, many RKNN examples |
| [Orange Pi 5 Pro](https://www.cnx-software.com/2024/04/12/orange-pi-5-pro-low-cost-rockchip-rk3588s-sbc-16gb-lpddr5-ram-dual-hdmi/) | RK3588S | not published | 2× 4-lane CSI, LPDDR5 |
| Radxa ROCK 5C | RK3588S2 | ~$159, 2026-04 | Pi layout, WiFi 6, good availability in Europe |
| Orange Pi 5 Plus | RK3588 | ~$189 (16 GB), 2026-04 | 2× 2.5GbE, NVMe |
| Radxa ROCK 5B / 5B+ | RK3588 | ~$219 / ~$251 (8 GB), 2026 | |
| [FriendlyElec NanoPC-T6 / T6 Plus](https://linuxgizmos.com/nanopc-t6-plus-brings-rk3588-to-compact-sbc-with-dual-2-5gbe/) | RK3588 | ~$199 / ~$245, 2026 | metal case, industrial |
| [Orange Pi CM5](https://linuxgizmos.com/orangepi-compute-module-5-with-rk3588s-soc-and-flexible-multimedia-features/) | RK3588S | – | compute module for a custom carrier board |

RK3588 boards cost as much as a Pi 5 + Hailo-8L in 2026. Porting the edge app means:
- a `--model_type rknn` detector (YOLOv8n → `.rknn`); ByteTrack, zones and reporting stay;
- the camera through V4L2 / GStreamer and OpenCV: Rockchip cameras use the vendor kernel and Rockchip ISP, not
  libcamera, so `picamera2` does not work;
- a vendor or Armbian image with RKNN support (older kernels), and a second image and `pyinfra` path to maintain.

## 5. Emerging NPUs

### Cameras with an NPU (camera, SoC and WiFi on one board)

| device | SoC | NPU | price | notes |
|---|---|---|---|---|
| **Sipeed MaixCAM** | Sophgo SG2002 | ~1 TOPS | ~$45–55 (not verified) | YOLOv8n / YOLO11n at small input ≈ 20–30 fps (community reports, not verified); Linux, Python API (MaixPy) |
| **Sipeed MaixCAM2** | Axera AX630C | 3.2 TOPS INT8 (12.8 INT4) | not found, likely ~$70–100 | vendor: YOLO11n 640×640 up to 113 fps (probably INT4); enough for speed |
| M5Stack LLM630 Compute Kit | Axera AX630C | 3.2 TOPS INT8 | $99.90 | 2K camera kit, dearer than the MaixCAM2 |
| Rockchip RV1126B boards | RV1126B | 2 TOPS | ~$75+ | camera SoC with a good ISP and H.265; few dev boards yet |
| Kendryte K230 boards (CanMV) | K230 | ~1 TOPS class | ~$30–60 (not verified) | MicroPython or Linux; less mature tooling |
| Allwinner V853 | V853 | 1 TOPS | – | few boards, weak software |

Unlike the ESP32, SG2002 and AX630C run converted YOLO models with the COCO classes (Sipeed examples,
AXERA-TECH YOLO11 on Hugging Face): no own 3-class model is needed. Linux with Python keeps the port of tracking,
zones and the report API client small, but it is still separate software for the camera device.

### M.2 / HAT accelerators for the Pi 5

| card | TOPS | price |
|---|---|---|
| DEEPX DX-M1M (Sixfab AI HAT+, Radxa AICore) | 25 | ~$95 (Sixfab HAT) |
| M5Stack LLM-8850 (Axera AX8850) | 24 | ~$110 |
| Hailo-8L / Hailo-8 AI HAT+ | 13 / 26 | ~$70 / ~$110 official |
| Axelera Metis M.2 | 214 | ~$190–265; 2280, does not fit the official HAT |

None is cheaper than the Hailo-8L. DEEPX gives more TOPS per dollar, which matters only if the Hailo-8L gets too
slow (bigger models, several cameras).

## 6. GPU instead of Hailo

The edge app already runs NCNN on the GPU (`--model_type ncnn --ncnn_vulkan`).
- **Raspberry Pi 5 (VideoCore VII):** about 0.05–0.1 TFLOPS against 13 TOPS of the Hailo-8L. NCNN with Vulkan is
  reported about as fast as NCNN on the four CPU cores, or slower. Our NCNN on the CPU: 10 fps YOLOv8n at
  1280×720 (edge `CLAUDE.md`, Performance Tuning). Vulkan not measured on our Pi yet:
  ```
  venv/bin/python main.py --model_type ncnn --model_path yolov8n_ncnn_model --source test_videos/<clip>
  venv/bin/python main.py --model_type ncnn --model_path yolov8n_ncnn_model --source test_videos/<clip> --ncnn_vulkan
  ```
- **Rockchip (Mali-G52 on RK3576, Mali-G610 on RK3588):** usable through OpenCL / Vulkan, but the NPU is the
  accelerator there.

Cheaper than any accelerator, for counting:
1. smaller input: YOLOv8n exported at 320 or 416 px instead of 640 (2.5–4× less work, ≈ 20+ fps on the Pi 5 CPU,
   estimate);
2. 5–8 fps is enough: frame limit or frame skipping;
3. detect only in a crop around the street;
4. motion gating: run the detector only when frame differencing sees movement;
5. INT8 NCNN model: faster, slightly less accurate.

## 7. Cost of a site

The board is part of it: camera, power or PoE, storage, a weatherproof enclosure and the mount cost the same on
every platform. A second platform costs its own image, deploy path, camera path and models.

| option | stack | fits |
|---|---|---|
| Pi 5 + Hailo-8L (today) | unchanged | counting, speed, dangerous situations |
| Pi 5 (2–4 GB) + Hailo-8L | unchanged; detection runs on the Hailo | same, a bit cheaper |
| Pi 5 without Hailo, 320/416 px NCNN, 5–8 fps, crop, motion gating | unchanged | counting; saves the ~€70 HAT |
| Pi Zero 2W + Raspberry Pi AI Camera (IMX500) | Raspberry Pi OS, `picamera2` | counting, low power for sites without mains |
| ROCK 4D (RK3576) | port: rknn detector, V4L2 camera | counting, speed; ~€65 board + camera |
| Sipeed MaixCAM (SG2002), ~$50 complete | Linux + Python, YOLO as is; port of tracking, zones, reporting | counting |
| Sipeed MaixCAM2 (AX630C) | same port | counting, speed |
| ESP32-P4 / Grove Vision AI V2 | new firmware, own model | counting only; for many units |

## 8. Recommendation

- Keep **Pi 5 + Hailo** as the platform and as the full station where speed and dangerous situations matter.
- First test **Pi 5 without Hailo** on the recordings: CPU NCNN at 320 / 416 / 640 px against the Hailo counts.
  If the counts hold at 320 px and 5 fps, the counting-only station saves ~€70 per site without a new platform.
- For a separate counting-only device, the **Sipeed MaixCAM** (~$50 with camera) is the best candidate: cheaper
  than a Pi 5 without Hailo plus camera and power supply, YOLO runs as is, Python on Linux. Next step: one
  MaixCAM running YOLO11n at 320 px against the hand counts of the test videos. MaixCAM2 if speed is needed too.
- ROCK 4D or ESP32-P4 only when the MaixCAM fails.

## Sources

- [Espressif esp-detection (espdet_pico fps on S3 / P4)](https://github.com/espressif/esp-detection)
- [ESP-DL: deploy YOLO11n](https://docs.espressif.com/projects/esp-dl/en/latest/tutorials/how_to_deploy_yolo11n.html)
- [ESP-DL pedestrian_detect example](https://components.espressif.com/components/espressif/esp-dl/versions/3.3.11/examples/pedestrian_detect)
- [ESP-DL yolo26_detect example](https://components.espressif.com/components/espressif/esp-dl/examples/yolo26_detect)
- [Edge AI with ESP32-S3 workshop, assignment 6](https://developer.espressif.com/workshops/edge-ai-with-esp32-s3/assignment-6/)
- [Plumerai people detection on ESP32-S3](https://www.hackster.io/news/plumerai-brings-its-tinyml-people-detection-model-to-espressif-s-low-cost-esp32-s3-22d1dc58cd72)
- [MCU AI vision boards comparison 2024 (Grove Vision AI V2)](https://www.hackster.io/limengdu0117/2024-mcu-ai-vision-boards-performance-comparison-998505)
- [Luckfox Pico Ultra](https://www.waveshare.com/luckfox-pico-ultra.htm?sku=27103), [Luckfox Pico Pro](https://waveshare.com/Luckfox-pico-pro.htm), [CNX: Pico Ultra](https://cnx-software.com/2024/06/21/luckfox-pico-ultra-micro-development-board-features-mipi-csi-wifi-6-ethernet-poe-gpio-headers)
- [CNX: Radxa ZERO 3W](https://www.cnx-software.com/2023/12/08/radxa-zero-3w-sbc-rockchip-rk3566-8gb-ram-wifi6-raspberry-pi-zero-2-w-form-factor/)
- [CNX: Radxa ROCK 4D](https://www.cnx-software.com/2025/05/28/radxa-rock-4d-sbc-raspberry-pi-lookalike-powered-by-rockchip-rk3576-edge-ai-soc/), [Tinytronics prices](https://www.tinytronics.nl/en/development-boards/single-board-computers?page=2)
- [YOLO26n on RK3576 NPU vs RK182x vs Hailo-8](https://www.hackster.io/Myang/yolo26n-on-rk3576-built-in-npu-vs-rk182x-vs-hailo-8-4f68ab)
- [Sixfab: Raspberry Pi 5 AI HAT benchmark, DEEPX vs Hailo](https://sixfab.com/blog/raspberry-pi-5-ai-hat-benchmark-deepx-vs-hailo/)
- [HackerNoon: SBC street prices 2026](https://hackernoon.com/the-%24300-hobbyist-computer-is-disappearing)
- [CNX: SBC prices 2024 vs 2026](https://www.cnx-software.com/2026/04/28/what-a-difference-two-years-make-comparing-sbc-prices-in-2024-and-2026/)
- [raspberry.tips: Pi alternatives 2026](https://raspberry.tips/en/raspberrypi-tutorials/raspberry-pi-alternatives-2026-orange-pi-5-rock-5b-odroid-n2-compared)
- [Sipeed MaixCAM2 listing (YOLO11n 113 fps claim)](https://www.amazon.ca/MaixCAM2-Camera-Qwen3-VL-Touchscreen-Thermal/dp/B0H33B81BH)
- [Axera AX630C benchmarks and boards](https://sbc.compare/axera-ax630c), [M5Stack LLM630 Compute Kit](https://shop.m5stack.com/products/m5stack-llm630-compute-kit-ax630c), [AXERA-TECH YOLO11](https://huggingface.co/AXERA-TECH/YOLO11)
- [69 edge AI NPU companies (2026)](https://www.libreyolo.com/articles/edge-ai-npu-companies-computer-vision), [Ultralytics: edge AI devices, YOLO26](https://www.ultralytics.com/blog/edge-ai-devices), [Embedded AI compute tiers 2026](https://qscompute.com/blog/embedded-ai-compute-tiers-mcu-to-edge-server-2026), [AI chips for security cameras 2026](https://rockchips.net/best-ai-chip-for-smart-security-camera/)
- [CNX: Radxa AICore DX-M1M](https://www.cnx-software.com/2026/03/21/radxa-aicore-dx-m1m-m-2-2242-low-power-ai-module-delivers-25-tops-of-edge-ai-performance-for-just-3w-of-power/), [DX-M1 at DigiKey](https://www.digikey.com/en/product-highlight/d/deepx/dx-m1-m2-ai-acceleration-module), [Best AI accelerator for Raspberry Pi 5](https://computingforgeeks.com/best-ai-accelerator-raspberry-pi-5/)
- [CNX: M5Stack AI-8850 vs AI HAT+ 2](https://www.cnx-software.com/2026/01/31/24-tops-m5stack-ai-8850-llm-accelerator-m-2-kit-offers-an-alternative-to-raspberry-pi-ai-hat-2/), [Axelera pricing](https://www.eesel.ai/blog/en/axelera-ai-pricing.md)
- [Orange Pi 5 Max vs ROCK 5B](https://dev.to/revenueclaw/orange-pi-5-max-vs-rock-5b-the-32gb-sbc-battle-in-2026-3ho0)
