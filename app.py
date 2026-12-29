import os, uuid, shutil, subprocess, tempfile
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

BASE = Path(__file__).parent.resolve()
WORK = BASE / "work"
WORK.mkdir(exist_ok=True)
STATIC = BASE / "static"
app = FastAPI(title="NeoTopaz Studio")
app.mount("/static", StaticFiles(directory=STATIC), name="static")

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".avi"}

def run_cmd(args, timeout=None):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        raise HTTPException(503, f"Required program not found: {args[0]}. See README.")
    except subprocess.TimeoutExpired:
        raise HTTPException(408, "Processing timed out. Try a smaller file or shorter video.")
    if p.returncode != 0:
        detail = (p.stderr or p.stdout or "Unknown processing error")[-1800:]
        raise HTTPException(500, detail)
    return p

def enhance_image(src: Path, dst: Path, scale: int):
    exe = shutil.which("realesrgan-ncnn-vulkan")
    if not exe:
        raise HTTPException(503, "Real-ESRGAN is not installed. Install realesrgan-ncnn-vulkan and its model files; see README.")
    run_cmd([exe, "-i", str(src), "-o", str(dst), "-n", "realesrgan-x4plus",
             "-s", str(scale), "-f", dst.suffix.lstrip(".") or "png"], timeout=900)
    if not dst.exists():
        raise HTTPException(500, "The AI engine did not create an output file.")

@app.get("/", response_class=HTMLResponse)
def home():
    return (STATIC / "index.html").read_text(encoding="utf-8")

@app.post("/api/enhance")
async def enhance(file: UploadFile = File(...), scale: int = Form(2)):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in IMAGE_EXTS:
        raise HTTPException(400, "Upload a supported image: PNG, JPG, WEBP or BMP.")
    if scale not in (2, 4):
        raise HTTPException(400, "Scale must be 2x or 4x.")
    job = WORK / uuid.uuid4().hex
    job.mkdir()
    src, dst = job / ("input" + ext), job / ("enhanced" + (".png" if ext == ".bmp" else ext))
    with src.open("wb") as f:
        shutil.copyfileobj(file.file, f)
    enhance_image(src, dst, scale)
    return {"download": f"/api/download/{job.name}", "preview": f"/api/preview/{job.name}", "filename": dst.name}

@app.post("/api/enhance-video")
async def enhance_video(file: UploadFile = File(...), scale: int = Form(2)):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in VIDEO_EXTS:
        raise HTTPException(400, "Upload MP4, MOV, MKV, WEBM or AVI.")
    if scale not in (2, 4):
        raise HTTPException(400, "Scale must be 2x or 4x.")
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise HTTPException(503, "FFmpeg and FFprobe are required for video processing. See README.")
    job = WORK / uuid.uuid4().hex
    inp, frames, outframes = job / ("input" + ext), job / "frames", job / "enhanced_frames"
    job.mkdir(); frames.mkdir(); outframes.mkdir()
    with inp.open("wb") as f:
        shutil.copyfileobj(file.file, f)
    probe = run_cmd(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                     "-of", "default=noprint_wrappers=1:nokey=1", str(inp)])
    try: duration = float(probe.stdout.strip())
    except: duration = 0
    if duration > 30:
        raise HTTPException(413, "For this starter, video clips are limited to 30 seconds. Shorten the clip and retry.")
    run_cmd(["ffmpeg", "-y", "-i", str(inp), "-vsync", "0", str(frames / "frame_%06d.png")], timeout=900)
    frame_files = sorted(frames.glob("*.png"))
    if not frame_files:
        raise HTTPException(400, "Could not extract frames from this video.")
    for i, frame in enumerate(frame_files, 1):
        enhance_image(frame, outframes / frame.name, scale)
    # Preserve source frame rate and audio when possible.
    fps = run_cmd(["ffprobe", "-v", "0", "-select_streams", "v:0", "-show_entries",
                   "stream=r_frame_rate", "-of", "csv=p=0", str(inp)]).stdout.strip() or "30"
    silent = job / "silent.mp4"
    run_cmd(["ffmpeg", "-y", "-framerate", fps, "-i", str(outframes / "frame_%06d.png"),
             "-c:v", "libx264", "-pix_fmt", "yuv420p", str(silent)], timeout=1800)
    dst = job / "enhanced.mp4"
    run_cmd(["ffmpeg", "-y", "-i", str(silent), "-i", str(inp), "-map", "0:v:0", "-map", "1:a?",
             "-c:v", "copy", "-c:a", "aac", "-shortest", str(dst)], timeout=900)
    return {"download": f"/api/download/{job.name}", "preview": f"/api/preview/{job.name}", "filename": dst.name}

@app.get("/api/download/{job_id}")
def download(job_id: str):
    folder = WORK / job_id
    candidates = list(folder.glob("enhanced.*")) if folder.exists() else []
    if not candidates: raise HTTPException(404, "Result not found.")
    return FileResponse(candidates[0], filename=candidates[0].name)

@app.get("/api/preview/{job_id}")
def preview(job_id: str):
    folder = WORK / job_id
    candidates = list(folder.glob("enhanced.*")) if folder.exists() else []
    if not candidates: raise HTTPException(404, "Result not found.")
    return FileResponse(candidates[0])
