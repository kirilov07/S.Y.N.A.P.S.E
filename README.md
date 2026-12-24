<div align="center">

# S.Y.N.A.P.S.E

### Smart Yielding Neuro-Adaptive Personalized Scent Experience

**AI-driven aromatherapy with edge inference and hardware control**

![Python](https://img.shields.io/badge/Python%203.10-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![YOLOv8](https://img.shields.io/badge/YOLOv8-00FFFF?style=flat-square&logo=yolo&logoColor=black)
![OpenCV](https://img.shields.io/badge/OpenCV-5C3EE8?style=flat-square&logo=opencv&logoColor=white)
![CUDA](https://img.shields.io/badge/CUDA-76B900?style=flat-square&logo=nvidia&logoColor=white)
![Arduino](https://img.shields.io/badge/Arduino-00979D?style=flat-square&logo=arduino&logoColor=white)

> **Status: ✅ Source code available — running on the device**

</div>

---

## Videos

Click a picture to watch the full video on the [video page](https://kirilov07.github.io/S.Y.N.A.P.S.E/).

<table>
  <tr>
    <td width="50%" valign="top">
      <a href="https://kirilov07.github.io/S.Y.N.A.P.S.E/#tour">
        <picture>
          <source media="(prefers-reduced-motion: reduce)" srcset="docs/previews/tour.jpg">
          <img src="docs/previews/tour.webp" width="100%" alt="Preview: the device opens and shows the Jetson, the diffusers and the box">
        </picture>
      </a>
      <b>What is inside</b> (1:35)<br>
      The device comes apart piece by piece, from the computer to the custom-made box.
    </td>
    <td width="50%" valign="top">
      <a href="https://kirilov07.github.io/S.Y.N.A.P.S.E/#software">
        <picture>
          <source media="(prefers-reduced-motion: reduce)" srcset="docs/previews/software.jpg">
          <img src="docs/previews/software.webp" width="100%" alt="Preview: the website, the Cloudflare Tunnel, the AI recognizing a lemon, and the command to the Arduino">
        </picture>
      </a>
      <b>How the software works</b> (1:40)<br>
      One tap on the phone travels through the whole system, until the room smells of lemon.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <a href="https://kirilov07.github.io/S.Y.N.A.P.S.E/#exploded">
        <picture>
          <source media="(prefers-reduced-motion: reduce)" srcset="docs/previews/exploded.jpg">
          <img src="docs/previews/exploded.webp" width="100%" alt="Preview: the box opens layer by layer until every part has a label">
        </picture>
      </a>
      <b>Every part in its place</b> (0:15, no sound)<br>
      The box opens layer by layer, and the last picture names every part.
    </td>
    <td width="50%" valign="top">
      <a href="https://kirilov07.github.io/S.Y.N.A.P.S.E/#short">
        <picture>
          <source media="(prefers-reduced-motion: reduce)" srcset="docs/previews/short.jpg">
          <img src="docs/previews/short.webp" width="100%" alt="Preview: three moments of the vertical video about the idea behind the project">
        </picture>
      </a>
      <b>The idea</b> (0:24)<br>
      Technology can see, hear and feel. Why not smell?
    </td>
  </tr>
</table>

---

## What it does

S.Y.N.A.P.S.E is a real-time aromatherapy system that uses computer vision and edge AI to select and activate scent diffusers autonomously. A camera observes the environment or the person in front of the system; inference models classify what they see; the system chooses a scent profile and activates the matching diffuser hardware — all without a cloud dependency.

The entire AI inference stack runs locally on an NVIDIA Jetson Orin Nano. An Arduino Mega 2560 handles the hardware control layer, receiving commands over a serial bridge.

---

## Hardware

| Component | Role |
|-----------|------|
| NVIDIA Jetson Orin Nano | Primary compute — runs all AI inference |
| Arduino Mega 2560 | Hardware control — relay switching, sensor polling |
| 8× ultrasonic diffusers | Scent output layer, individually addressable |
| IMX219 camera | Vision input for CV and AI inference pipelines |
| 13.3" touchscreen | Local UI — mode selection, status, manual control |

---

## Software stack

| Layer | Technology |
|-------|-----------|
| Runtime | Python 3.10 |
| API server | FastAPI + Uvicorn |
| Object detection | YOLOv8n — 601-class model |
| Emotion recognition | DeepFace — 7 emotion classes |
| Vision pipeline | OpenCV + GStreamer (hardware-accelerated capture) |
| Serial comms | pyserial — Jetson ↔ Arduino bridge |
| Inference acceleration | CUDA on Jetson Orin Nano |

---

## Operating modes

| Mode | Trigger | Behavior |
|------|---------|----------|
| **Manual** | User touch input | Direct diffuser selection via touchscreen UI |
| **Scenario** | User touch input | Pre-defined scent profiles for named scenarios |
| **Color** | Camera → color analysis | Scent selected from dominant color of scene |
| **Emotion** | Camera → DeepFace | Scent chosen from detected facial emotion |
| **Object** | Camera → YOLOv8n | Scent associated with detected object class |

---

## Architecture

```mermaid
flowchart TD
    subgraph Jetson["NVIDIA Jetson Orin Nano"]
        CAM[IMX219 camera] --> GST[GStreamer capture]
        GST --> CV[OpenCV preprocess<br/>resize · normalize]
        CV --> Y[YOLOv8n<br/>601 classes]
        CV --> DF[DeepFace<br/>7 emotions]
        CV --> COL[Color analysis]
        Y --> DE[Mode decision engine<br/>FastAPI + business logic]
        DF --> DE
        COL --> DE
        UI["13.3-inch touchscreen UI"] <--> DE
        DE --> SER[pyserial bridge]
    end

    SER -- USB serial --> ARD[Arduino Mega 2560<br/>relay control board]
    ARD --> D1[Diffuser 1]
    ARD --> D2[Diffuser 2]
    ARD --> DN[... Diffuser 8]
```

**Inference loop:**
1. GStreamer captures a frame from the IMX219 camera.
2. OpenCV preprocesses the frame (resize, normalize).
3. Active mode determines which model(s) run: YOLOv8n for object detection, DeepFace for emotion, or color analysis.
4. The decision engine maps the inference result to a scent profile.
5. A command is sent over pyserial to the Arduino, which toggles the appropriate relay.
6. The touchscreen UI updates to reflect the active scent and detected input.

---

## Setup

**Prerequisites**
- NVIDIA Jetson Orin Nano with JetPack 6.x (CUDA 12.6, TensorRT 10)
- Arduino Mega 2560 with the diffuser firmware, connected over USB
- IMX219 camera on CSI port 0
- Python 3.10

**Install**

```bash
git clone https://github.com/kirilov07/S.Y.N.A.P.S.E
cd S.Y.N.A.P.S.E
python3 -m venv venv
./venv/bin/pip install -r requirements.txt   # Jetson builds of torch/torchvision must be installed separately
cp .env.example .env                          # then fill in your own values
```

Generate a session key for `.env` (`SESSION_SECRET_KEY`):

```bash
./venv/bin/python -c "import secrets; print(secrets.token_urlsafe(48))"
```

**Run**

```bash
./venv/bin/uvicorn app:app --host 127.0.0.1 --port 8000
```

Then open http://127.0.0.1:8000 and register an account. To make it an admin, put its username in `SYNAPSE_ADMIN_USERNAME` in `.env` and restart.

**Optional: faster object detection (TensorRT)**

```bash
./venv/bin/yolo export model=yolov8n-oiv7.pt format=engine half=True
```

The app uses `yolov8n-oiv7.engine` automatically when it exists (2–3× faster on Jetson).

**Run as a service + public access**
- `deploy/systemd/synapse.service` — starts the app at boot (`systemctl --user enable --now synapse`)
- `deploy/install-tunnel-token.sh '<token>'` — installs the Cloudflare Tunnel service

**Settings (`.env`)** — see `.env.example`: Twilio (SMS 2FA), Google sign-in, session key, admin user, Arduino port, 2FA fallback.

---

## Future work

- [ ] PostgreSQL session logging (scent history, emotion trends)
- [ ] REST API for remote control and scheduling
- [ ] Mobile companion interface
- [ ] Expanded scent-to-object mapping (expanding beyond 601 YOLO classes)
- [ ] Multi-person detection with per-face independent inference

---

## License

MIT — see [LICENSE](LICENSE)

---

<div align="center">

Built by [Kiril Kirilov Kirilov](https://github.com/kirilov07) — Embedded Systems & AI Engineer

</div>
