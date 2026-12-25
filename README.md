# BBs Watching

BBs Watching is an experimental Raspberry Pi/Tapo camera security system. It combines RTSP image capture, OpenCV motion analysis, Ultralytics YOLO object detection, a Flask inventory and image server, optional lamp control over HTTP, and saved snapshots on a ramdisk.

The repository contains several versions and experiments of the system rather than one fully connected application. Use the module descriptions below to determine which scripts belong to the same data path; the scripts do not all share a single entry point.

## Recommended current path

The newest, best-separated security entry point appears to be `test1.py`:

1. `livecamera.py` captures the Tapo RTSP stream in a background thread.
2. `test1.py` detects persistent motion and limits false positives from large light changes.
3. YOLO checks the full frame for `person` or `car` inside a configured region of interest.
4. Annotated frames and hit/no-hit status are written to `$RAM_DISK`.
5. When lamp control is enabled, `test1.py` calls the lamp HTTP `/set` endpoint.
6. `cleanup_ramdisk.py` keeps only the newest configured number of hit/no-hit JPG files.

This path is currently incomplete: `test1.py` parses arguments and defines `run_security_system()`, but the final block does not call that function. It therefore does not start the loop when run directly.

## Architecture

```mermaid
flowchart LR
    CAM["Tapo camera<br/>RTSP stream"]
    LIVE["livecamera.py<br/>LiveCamera / VideoFileCamera"]
    TEST["test1.py<br/>motion + YOLO ROI gate"]
    YOLO["Ultralytics YOLO"]
    RAM["$RAM_DISK<br/>*.jpg snapshots"]
    CLEAN["cleanup_ramdisk.py"]
    LAMP["Lamp server<br/>HTTP /set"]
    INV["web_inventory_51.py / 58.py<br/>Flask + YOLO"]
    BROWSER["Browser / camclient.py"]
    PICSRV["picserver.py<br/>saved-image gallery"]

    CAM -->|"RTSP"| LIVE
    LIVE -->|"latest frame"| TEST
    TEST -->|"frame"| YOLO
    YOLO -->|"detections"| TEST
    TEST -->|"hit / no-hit JPEG"| RAM
    TEST -->|"delete old files"| CLEAN
    CLEAN -->|"manage"| RAM
    TEST -->|"HTTP /set"| LAMP

    CAM -->|"RTSP"| INV
    INV -->|"YOLO inventory"| INV
    INV -->|"original.jpg + annotated.jpg"| RAM
    INV -->|"HTML, JPEG, JSON"| BROWSER
    BROWSER -->|"GET inventory/images"| INV

    RAM -->|"browse JPG files"| PICSRV
    PICSRV -->|"HTTP gallery"| BROWSER

    CAM -.->|"alternative direct capture"| SNAP["snapshot.py"]
```

### Detection sequence

```mermaid
sequenceDiagram
    participant Camera
    participant LiveCamera as livecamera.py
    participant Security as test1.py
    participant YOLO
    participant Disk as $RAM_DISK
    participant Lamp as Lamp HTTP server

    Camera->>LiveCamera: RTSP frames
    loop forever
        LiveCamera->>Security: newest decoded frame
        Security->>Security: resize, grayscale, blur
        Security->>Security: update background and detect persistent contours
        alt persistent motion
            Security->>YOLO: run inference
            YOLO-->>Security: labels, boxes, confidence
            Security->>Security: check person/car center in ROI
            Security->>Disk: save hit or no-hit annotated JPEG
            alt target match and not test mode
                Security->>Lamp: GET /set
            end
        end
    end
```

## Module reference

| Module | Responsibility | Inputs | Outputs / calls |
|---|---|---|---|
| `test1.py` | Main motion-to-YOLO security flow for the current development path. | RTSP camera or MP4 file, environment variables, YOLO model | Writes hit/no-hit images to the ramdisk, sends watchdog notifications, optionally calls the lamp `/set` endpoint. |
| `livecamera.py` | Threaded, latest-frame RTSP reader plus looping MP4 reader. | RTSP URL or local MP4 path | Supplies `get_frame()` to `test1.py`; suppresses an old stream by returning `None` if frames stop changing for 30 seconds. |
| `cleanup_ramdisk.py` | Retains the newest non-hit and hit snapshots separately. | Directory path and keep count (default 10) | Deletes older `*_nohit.jp*g` and `*_hit.jp*g` files. |
| `BitsNPieces/proccmdline_test.py` | Parses `test1.py` command-line arguments. | `-t/--testi`, `-f/--file` | Produces an argument namespace; a file forces test mode. |
| `web_inventory_51.py` | Flask inventory server for camera IP `.151`, port `5001`. | Tapo RTSP stream | Publishes original/annotated JPGs and `/api/inventory`, and renders `templates/index.html`. |
| `web_inventory_58.py` | Flask inventory server variant for camera IP `.158`. | Tapo RTSP stream | Intended to publish the same Flask routes as the `.51` version. |
| `templates/index.html` | Browser dashboard for the inventory server. | `/api/inventory`, `/image/original`, `/image/annotated` | Shows annotated/original images and object counts. Expects a `counts`-style inventory object. |
| `templates/index2.html` | Alternate dashboard JavaScript. | `/api/inventory` | Expects an entity-list JSON array and counts labels in the browser. |
| `movdet1.py` | Older polling monitor that compares YOLO entity centers with the inventory server. | `/api/inventory` and `/image/annotated` | Downloads snapshots, calls lamp `/add` or `/off`, and has a five-minute inactivity timer. |
| `movdet2.py` | Alternative motion monitor that pulls original JPG frames from the inventory server. | `/image/original` | Performs OpenCV motion detection and optionally runs a separate YOLO target check before lamp `/set`. |
| `picprocpipe.py` | Single-process RTSP prototype: OpenCV motion gate followed by YOLO. | Tapo RTSP stream | Writes `/mnt/ramdisk/1.jpg` and can call lamp `/set` (currently commented). |
| `BitsNPieces/picanalyzer.py` | Small YOLO image-analysis helper. | Image frame/model variables | Intended to return detected labels, confidences, box centers, and an annotated frame. |
| `picserver.py` | Standalone HTTP gallery for JPG files in the ramdisk. | `$RAM_DISK`, `$ALL_PICS_PORT` | Serves a timestamp-style HTML gallery and `/images/<filename>`. |
| `camclient.py` | Remote inventory API example client. | Hard-coded `http://192.168.100.158:5000/api/inventory` | Prints and performs `Counter` operations on returned data. |
| `BitsNPieces/snapshot.py` | One-shot RTSP snapshot utility. | Tapo RTSP stream | Saves `tapo_snapshot.jpg` repeatedly (there is no frame-count break). |
| `night.py` | Standalone solar nighttime helper for Helsinki-area coordinates. | UTC time, latitude/longitude | Prints whether it is nighttime and may be imported for day/night lamp decisions. |
| `security.service.rpi` | systemd unit template for running `test1.py` on a Raspberry Pi. | `/home/petri/PycharmProjects/BBs_watching/venv` | Starts Python, restarts on failure, and enables systemd watchdog checks. |
| `envtempl` | Example environment-variable template. | Shell/environment loader | Supplies camera, server, lamp, timing, and debug settings. |
| `requirements.txt` | Python dependency versions for the repository. | pip | Flask, OpenCV, python-dotenv, Requests, suntime, and Ultralytics. |

## Script relationship map

### Inventory-server family

`web_inventory_51.py` and `web_inventory_58.py` are parallel implementations. Both:

- open an RTSP stream with `cv2.VideoCapture`;
- run YOLO on frames in a background thread;
- return entity labels and center coordinates;
- atomically replace `original.jpg` and `annotated.jpg` on the ramdisk;
- expose `/`, `/image/original`, `/image/annotated`, and `/api/inventory`.

The `.51` file uses a hard-coded `.151` camera and calls `app.run(..., port=5001)`, while `.58` uses `.158` but does not currently call `app.run(...)`. The route inventory shape is a dictionary:

```json
{
  "counts": {"person": 1, "car": 2},
  "entities": [
    {"label": "person", "center": [120.0, 340.0]}
  ]
}
```

`/api/inventory` from these servers therefore returns the wrapper object. `templates/index.html` uses `counts` only when configured as expected. `templates/index2.html` implements an older entity-list shape. `camclient.py` assumes direct key-count data and should not treat this wrapper as a bare label/count dictionary without adapting it.

### Polling-monitor family

`movdet1.py` polls `/api/inventory` every `SLEEP_TIME` seconds and compares entity center positions. It starts a lamp timeout timer when a watched item moves:

- `/add` turns on or extends lamp activity at night;
- `/off` turns it off after five minutes without movement;
- `/image/annotated` is downloaded and saved as a snapshot.

`movdet2.py` instead polls `/image/original`, performs OpenCV background-difference motion detection, then asks a YOLO model whether a target object is present. It is also configured to call lamp `/set`.

### Direct-camera family

`test1.py`, `picprocpipe.py`, and `BitsNPieces/snapshot.py` connect directly to the Tapo RTSP stream. `test1.py` is the only direct-camera script that imports the reusable `livecamera.py` and `cleanup_ramdisk.py` modules. `picprocpipe.py` contains its own camera thread and motion implementation, while `BitsNPieces/snapshot.py` is a minimal capture utility.

## Configuration

Create a `.env` file, using `envtempl` as a guide:

```dotenv
TP_USER=your-camera-account
TP_PASS=your-camera-password
TP_IP=192.168.100.151

PIC_SERVER_IP=192.168.100.136
PIC_SERVER_PORT=5000

LAMP_SERVER_IP=zeropi
LAMP_SERVER_PORT=11111

RAM_DISK=/mnt/ramdisk
ALL_PICS_PORT=8000
YOLOMODEL=yolo11n.pt
SLEEP_TIME=0.5

DEBUG_LEVEL_MOVDET=DEBUG
DEBUG_LEVEL_WEB_INV=DEBUG
```

The `envtempl` values are placeholders/examples and should not be committed. The repository ignores `.env`.

Important naming differences:

- `test1.py` reads `TP_IP` and can default it to `password` if absent.
- `web_inventory_51.py` and `web_inventory_58.py` use hard-coded camera IP constants, not `TP_IP`.
- `movdet1.py` and `movdet2.py` require `PIC_SERVER_IP` and `PIC_SERVER_PORT`.
- `picserver.py` requires `RAM_DISK` and `ALL_PICS_PORT`.
- `SLEEP_TIME` is needed by several scripts and is read as a float.

## Setup and run examples

Create the ramdisk mount as appropriate for the Raspberry Pi, install dependencies, and add the environment file:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Run a direct-camera inventory server:

```bash
python3 web_inventory_51.py
```

Run the direct security script (once its entry-point call is restored):

```bash
python3 test1.py
python3 test1.py --testi
python3 test1.py --file Movs/1797528797174_0.mp4
```

Run the saved-image gallery:

```bash
python3 picserver.py
```

The repository does not currently define a single install script or process supervisor outside `security.service.rpi`.

## Data and storage

The intended shared storage is `/mnt/ramdisk` or the directory selected by `RAM_DISK`. Current name patterns include:

- `original.jpg`: latest original inventory frame
- `original.jpg.new.jpg`: temporary replacement for the original frame
- `annotated.jpg`: latest YOLO-annotated inventory frame
- `annotated.jpg.new.jpg`: temporary replacement for the annotated frame
- `YYYYMMDD_HHMMSS_detection_hit.jpg`: test1 YOLO match
- `YYYYMMDD_HHMMSS_detection_nohit.jpg`: test1 YOLO non-match
- `YYYYMMDD_HHMMSS_downloaded_detection.jpg`: older monitor snapshot
- `snapshot.jpg`: latest frame in `picprocpipe.py`

Atomic `os.rename()` calls in the inventory servers reduce the chance that readers receive partially written JPEG files.

## Runtime and known code status

This repository is in an experimental state. Several modules contain development/incomplete pieces:

- `test1.py` does not call `run_security_system()` in its `__main__` block.
- `picprocpipe.py` defines `run_detector()` but does not call it under `__main__`.
- `web_inventory_58.py` starts its processing thread but does not call `app.run(...)`.
- `movdet2.py` contains a syntax error at `if kuvastahaku()` and `kuvastahaku` is not callable.
- `BitsNPieces/picanalyzer.py` references `frame` instead of its `kuva` argument and has incomplete `cv2.imwrite/cv2.imshow` calls.
- `movdet1.py` defines `is_nighttime()` twice; the later definition replaces the first.
- `BitsNPieces/snapshot.py` loops until the process is stopped and never breaks after one snapshot.
- `camclient.py` reads an inventory wrapper object as a flat dictionary but returns it as a `Counter` only after converting the entire wrapper.
- `templates/index.html` and `templates/index2.html` implement two different inventory JSON shapes.
- `picserver.py` creates `HTTPServer` inside `__main__` but does not call `serve_forever()`, so it does not start listening.
- `camclient.py` is hard-coded to port `5000`, while `web_inventory_51.py` and `web_inventory_58.py` use port `5001`.

`picserver.py`, `movdet1.py`, `movdet2.py`, and `night.py` are top-level scripts rather than modules with guarded entry points, so importing them can start loops or print output immediately.
