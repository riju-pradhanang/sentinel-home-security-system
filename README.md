# Home Security System using Image Classification (SENTINEL)

Lightweight, local-first home security system that combines Python ML (face recognition + YOLO),
a Node.js middleware API, and a React dashboard for real-time alerts and camera interactions.

This README explains project structure, how the pieces talk to each other, how to run them, and
common troubleshooting steps (including Git push tips for large model files).

---

## Project structure (top-level)

- `backend/` — Node.js/Express server. Handles file uploads, stores events in MongoDB, serves uploaded images, and emits real-time notifications via `socket.io`.
- `frontend/` — React + Vite UI. Dashboard, Logs, Strangers pages, camera modal, and real-time toasts.
- `sasta project/` — Python ML code (face recognition + YOLO). Contains scripts to run detection and integration helpers.
  - `tools/coco_to_yolo.py` — converter that converts COCO annotations to YOLO label files.
  - `main.py` — ML loop using OpenCV, face_recognition, ultralytics YOLO; posts events to the backend.
- `datasets/` — dataset folder (COCO, converted labels, YAMLs).
- `backend/models`, `backend/uploads` — uploaded images and models (uploads served statically).

---

## Architecture & Dataflow (high level)

1. The Python ML process (`main.py`) detects faces/objects and writes images of interest.
2. When an event is detected, the Python script POSTs the image to the Node backend `/api/events` endpoint.
3. Backend saves the file (in `uploads/`) and an Event record in MongoDB, and emits socket.io events `newEvent` and `strangerAlert`.
4. The React frontend connects to the backend via `socket.io-client`. On new events it shows toasts and updates event lists in real-time.
5. Frontend camera modal allows manual capture and upload (to `POST /api/events`) for testing.

Ports used in development (defaults):

- Backend: `3001`
- Frontend (Vite): `5173` (or next available)
- Python ML is local and posts to `http://localhost:3001/api/events` by default.

---

## Quick Start (Development)

Prerequisites:

- Node 18+, npm
- Python 3.10+ (venv recommended)
- MongoDB running locally (or update `MONGODB_URI` in backend `.env`)

1. Backend

```powershell
cd backend
npm install
# create a .env with MONGODB_URI and PORT if needed
node server.js
```

2. Frontend (in another terminal)

```powershell
cd frontend
npm install
npm run dev
# open the Vite URL printed by the command
```

3. Python ML (optional; triggers events)

```powershell
cd "sasta project"
python -m venv venv
venv\Scripts\activate
pip install -r requriments.txt
python main.py
```

By default `main.py` will POST to the backend event trigger and (optionally) trigger the frontend camera modal via `/api/trigger_camera`.

---

## Converting COCO -> YOLO (dataset preparation)

This repo includes `tools/coco_to_yolo.py`, which converts COCO annotations into YOLO `.txt` labels and writes a dataset YAML. The converter auto-detects `annotation` vs `annotations` folder names and supports filtering to keep only selected classes (e.g., `person`, `backpack`, `handbag`, `suitcase`).

Example:

```powershell
python .\tools\coco_to_yolo.py --coco-root "datasets/coco" --classes person backpack handbag suitcase
```

This writes labels under `datasets/coco/labels/train2017` and `.../val2017` and a YAML at `datasets/coco_person_parcel.yaml`.

---

## Training (Ultralytics YOLO)

Example training command (CPU/test):

```powershell
yolo detect train model=yolov8s.pt data="C:/path/to/datasets/coco_person_parcel.yaml" epochs=1 imgsz=640 batch=4 workers=0 device=cpu
```

Notes:

- Use absolute paths to avoid YOLO auto-downloading full COCO to a default cache.
- For production training, GPU is recommended.

---

## Git / GitHub notes (important for ML files)

- Large model files (e.g., `*.pt`) and binary encodings (`encodings.pkl`) are often >100MB and GitHub rejects single-file pushes larger than 100MB.
- Recommended approaches:

  - Use Git LFS for large binaries: `git lfs install`, `git lfs track "*.pt"`, commit `.gitattributes` and push.
  - Store heavy models in releases or external storage (S3, Google Drive) and keep only lightweight pointers in the repo.
  - Avoid committing virtual environments (`venv/`) — `.gitignore` in this repo already excludes them.

- If `sasta project` appears as an arrow icon on GitHub, it indicates it’s tracked as a gitlink (submodule). If you want `sasta project` included in this repo as a normal folder, remove the nested `.git` and add/commit from the parent repo (or push `sasta project` separately as its own repo).

---

## Troubleshooting

- Socket / Live status: If frontend shows `Offline`, check that backend is running and CORS/socket origin settings match (backend default allows `http://localhost:5173`).
- Placeholder image fetch fails (DNS/EAI_AGAIN): the frontend test helper uses an in-memory canvas now to avoid external fetch.
- `coco_to_yolo` cannot find JSON: ensure annotations were downloaded to `datasets/coco/annotation` or `datasets/coco/annotations`. The converter will auto-detect both.

---

## Demo checklist (1–2 minutes)

1. Start backend and frontend.
2. Run the Python script (or use the UI test button) to POST a test event.
3. Observe backend logs, frontend toast, and new event entry in the Logs page.

---

## Contacts & Next steps

- Author: Aarav (repository owner)
- Roadmap: edge deployment (Raspberry Pi/Coral), lightweight quantized models, optional cloud sync with secure upload.

If you want, I can also generate a short PowerPoint for the hackathon, or add a quick `RUNNING.md` with copy-paste commands for a live demo.
