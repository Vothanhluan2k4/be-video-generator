import os
import uuid
import asyncio
from typing import Dict, Any, Optional, List
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .config import OUTPUT_DIR, VOICES, SUBTITLE_STYLES
from .crawler import extract_content_from_url
from .script_engine import generate_script
from .tts_engine import generate_speech_and_timestamps
from .image_engine import generate_scene_image
from .video_engine import render_tiktok_video

app = FastAPI(title="TikTok Shorts 9:16 Video Generator API")

# Enable CORS for Vite frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount output directory for public asset access (images, mp3, mp4)
app.mount("/static", StaticFiles(directory=str(OUTPUT_DIR)), name="static")

# In-memory job progress tracking
JOBS: Dict[str, Dict[str, Any]] = {}

class IngestRequest(BaseModel):
    input_text: str
    source_type: str = "prompt"  # "prompt" or "url"
    target_duration: str = "30-60s"  # "15-30s", "30-60s", "60-90s", "90-180s"

class SceneItem(BaseModel):
    scene_id: int
    narration: str
    image_prompt: str
    duration_estimate: float = 4.0
    image_url: Optional[str] = None
    audio_url: Optional[str] = None
    image_path: Optional[str] = None
    audio_path: Optional[str] = None
    duration: Optional[float] = None
    word_timestamps: Optional[List[Dict[str, Any]]] = None

class RenderRequest(BaseModel):
    scenes: List[SceneItem]
    voice: str = "vi-namminh"
    subtitle_style: str = "capcut_yellow"

@app.get("/api/voices")
def get_voices():
    return VOICES

@app.get("/api/subtitle-styles")
def get_subtitle_styles():
    return SUBTITLE_STYLES

@app.post("/api/ingest")
async def ingest_content(req: IngestRequest):
    """
    Crawls URL if requested, generates 9:16 TikTok script structure using AI,
    and returns initial scene breakdown.
    """
    content = req.input_text.strip()
    if not content:
        raise HTTPException(status_code=400, detail="Vui lòng nhập Prompt hoặc URL hợp lệ.")

    title = "Kịch bản Video"
    if req.source_type == "url":
        try:
            crawled = await extract_content_from_url(content)
            title = crawled["title"]
            content = f"Tiêu đề: {crawled['title']}\nNội dung: {crawled['content']}"
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"Không thể đọc nội dung từ URL: {str(e)}")

    script_result = await generate_script(content, source_type=req.source_type, target_duration=req.target_duration)
    return {
        "title": script_result.get("title", title),
        "bgm_genre": script_result.get("bgm_genre", "energetic"),
        "target_duration": req.target_duration,
        "scenes": script_result.get("scenes", [])
    }

@app.post("/api/prepare-assets")
async def prepare_assets(req: RenderRequest):
    """
    Generates image assets (9:16) and TTS voice audio with word timestamps for all scenes.
    """
    job_id = str(uuid.uuid4())
    job_dir = OUTPUT_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    voice_cfg = VOICES.get(req.voice, VOICES["vi-namminh"])
    voice_name = voice_cfg["name"]

    processed_scenes = []
    
    for idx, scene in enumerate(req.scenes, start=1):
        # 1. Generate Image (9:16)
        img_filename = f"scene_{idx}.jpg"
        img_path = str(job_dir / img_filename)
        await generate_scene_image(scene.image_prompt, img_path, scene_num=idx)

        # 2. Generate Speech & Word Timestamps
        audio_filename = f"scene_{idx}.mp3"
        audio_path = str(job_dir / audio_filename)
        duration, timestamps = await generate_speech_and_timestamps(
            scene.narration, voice_name, audio_path
        )

        scene_dict = scene.model_dump()
        scene_dict["image_path"] = img_path
        scene_dict["audio_path"] = audio_path
        scene_dict["image_url"] = f"/static/{job_id}/{img_filename}"
        scene_dict["audio_url"] = f"/static/{job_id}/{audio_filename}"
        scene_dict["duration"] = duration
        scene_dict["word_timestamps"] = timestamps
        
        processed_scenes.append(scene_dict)

    return {
        "job_id": job_id,
        "scenes": processed_scenes
    }

async def run_render_task(job_id: str, scenes: List[Dict[str, Any]], subtitle_style: str):
    JOBS[job_id] = {"status": "processing", "progress": 5, "message": "Khởi tạo tiến trình render..."}

    async def update_progress(pct: int, msg: str):
        JOBS[job_id]["progress"] = pct
        JOBS[job_id]["message"] = msg

    try:
        output_video_path = str(OUTPUT_DIR / job_id / "final_tiktok_916.mp4")
        final_video = await render_tiktok_video(
            scenes_data=scenes,
            output_video_path=output_video_path,
            subtitle_style=subtitle_style,
            progress_callback=update_progress
        )
        
        JOBS[job_id] = {
            "status": "completed",
            "progress": 100,
            "message": "Render hoàn tất!",
            "video_url": f"/static/{job_id}/final_tiktok_916.mp4"
        }
    except Exception as e:
        JOBS[job_id] = {
            "status": "failed",
            "progress": 0,
            "message": f"Lỗi render video: {str(e)}"
        }

@app.post("/api/render-video")
async def trigger_render(req: RenderRequest, bg_tasks: BackgroundTasks, job_id: Optional[str] = None):
    if not job_id:
        job_id = str(uuid.uuid4())
    
    scenes_data = [s.model_dump() for s in req.scenes]
    JOBS[job_id] = {"status": "queued", "progress": 0, "message": "Đang cho vào hàng đợi render..."}
    
    bg_tasks.add_task(run_render_task, job_id, scenes_data, req.subtitle_style)
    return {"job_id": job_id}

@app.get("/api/render-status/{job_id}")
def get_render_status(job_id: str):
    if job_id not in JOBS:
        video_file = OUTPUT_DIR / job_id / "final_tiktok_916.mp4"
        if video_file.exists():
            return {
                "status": "completed",
                "progress": 100,
                "message": "Render hoàn tất!",
                "video_url": f"/static/{job_id}/final_tiktok_916.mp4"
            }
        return {
            "status": "failed",
            "progress": 0,
            "message": "Không tìm thấy job (do Server Backend vừa khởi động lại trong lúc render). Vui lòng nhấn nút Tạo Video lại."
        }
    return JOBS[job_id]
