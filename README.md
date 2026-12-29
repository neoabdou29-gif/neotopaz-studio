# NeoTopaz Studio

A self-hosted starter for an AI photo/video enhancement website.

## What is included
- Dark responsive web interface for images and videos.
- Image enhancement through `realesrgan-ncnn-vulkan` (real AI inference).
- Video enhancement by extracting frames with FFmpeg, enhancing each frame, then rebuilding the video.
- Before/after preview and result download.

**Important:** This is an independent project, not Topaz software and not a copy of Topaz's proprietary models. Quality depends on the Real-ESRGAN model, hardware, and source file. The first run needs the Real-ESRGAN executable and model files installed on the server.

## Requirements
- Python 3.10+
- FFmpeg installed and available on PATH (video only)
- `realesrgan-ncnn-vulkan` installed and available on PATH
- Real-ESRGAN NCNN model files installed in the executable's `models` folder

## Run locally
```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --host 0.0.0.0 --port 8000
```
Open http://127.0.0.1:8000

## Notes
- Choose 2x or 4x. 4x is slower and uses more memory.
- Video enhancement is resource-intensive. Start with short clips.
- This starter stores uploaded and processed files in `work/`. Delete that folder periodically.
- For public deployment, add authentication, upload limits, rate limiting, HTTPS, job queues, and storage cleanup.
- Do not expose this development server directly to the public internet.
