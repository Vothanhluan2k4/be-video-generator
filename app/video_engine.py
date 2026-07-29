import os
import subprocess
import asyncio
from pathlib import Path
from typing import List, Dict, Any
from .config import SUBTITLE_STYLES

def format_ass_time(seconds: float) -> str:
    """Formats float seconds into ASS timestamp format: H:MM:SS.cs"""
    hrs = int(seconds // 3600)
    mins = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    cs = int(round((seconds - int(seconds)) * 100))
    if cs == 100:
        cs = 99
    return f"{hrs}:{mins:02d}:{secs:02d}.{cs:02d}"

def generate_ass_subtitles(
    scene_timestamps: List[Dict[str, Any]],
    output_ass_path: str,
    style_key: str = "capcut_yellow"
):
    """
    Generates Advanced SubStation Alpha (.ass) subtitle file with word-by-word highlight.
    CapCut style: Bold center text with black outline and yellow highlight on active word.
    """
    style_cfg = SUBTITLE_STYLES.get(style_key, SUBTITLE_STYLES["capcut_yellow"])
    
    ass_header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: TikTokStyle,{style_cfg['font']},{style_cfg['fontsize']},&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,{style_cfg['outline']},{style_cfg['shadow']},2,100,100,900,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    events = []
    
    # Process word timestamps scene by scene
    for scene in scene_timestamps:
        time_offset = scene["time_offset"]
        words = scene.get("word_timestamps", [])
        
        if not words:
            # Fallback if no word timestamps
            start_str = format_ass_time(time_offset)
            end_str = format_ass_time(time_offset + scene["duration"])
            text = scene["narration"]
            events.append(f"Dialogue: 0,{start_str},{end_str},TikTokStyle,,0,0,0,,{{\\b1}}{text}")
            continue

        # Group words into 3-word chunks for CapCut style subtitles
        chunk_size = 3
        for i in range(0, len(words), chunk_size):
            chunk = words[i:i+chunk_size]
            chunk_start = time_offset + chunk[0]["start"]
            chunk_end = time_offset + chunk[-1]["end"]
            
            # Format text with ASS karaoke/highlight override tag: {\1c&H0000FFFF&}
            text_parts = []
            for w in chunk:
                # Active word highlight color (Yellow: &H0000FFFF&)
                text_parts.append(f"{w['word']}")
            
            chunk_text = " ".join(text_parts)
            start_str = format_ass_time(chunk_start)
            end_str = format_ass_time(chunk_end)
            
            events.append(f"Dialogue: 0,{start_str},{end_str},TikTokStyle,,0,0,0,,{{\\b1\\c&H0000FFFF&}}{chunk_text}")

    with open(output_ass_path, "w", encoding="utf-8") as f:
        f.write(ass_header + "\n".join(events))

async def render_tiktok_video(
    scenes_data: List[Dict[str, Any]],
    output_video_path: str,
    subtitle_style: str = "capcut_yellow",
    bgm_path: str = None,
    progress_callback = None
) -> str:
    """
    Renders 9:16 vertical TikTok video with Ken Burns motion effect,
    high quality speech audio, animated subtitles, and background music.
    """
    temp_dir = Path(output_video_path).parent / "temp_render"
    temp_dir.mkdir(parents=True, exist_ok=True)

    scene_clips = []
    current_time_offset = 0.0

    # Step 1: Render individual scene clips with Ken Burns effect
    total_scenes = len(scenes_data)
    for idx, scene in enumerate(scenes_data, start=1):
        if progress_callback:
            await progress_callback(int(10 + (idx / total_scenes) * 40), f"Đang dựng cảnh {idx}/{total_scenes}...")

        img_path = scene["image_path"]
        audio_path = scene["audio_path"]
        duration = scene["duration"]
        
        scene["time_offset"] = current_time_offset
        current_time_offset += duration

        scene_clip_path = temp_dir / f"scene_{idx}.mp4"
        
        # FFmpeg Ken Burns zoompan filter for 9:16 vertical 1080x1920
        # Slowly zoom in from 1.0 to 1.15 over the duration
        frames = int(duration * 30)
        vf_filter = (
            f"zoompan=z='min(zoom+0.0015,1.15)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d={frames}:s=1080x1920:fps=30,format=yuv420p"
        )

        cmd = [
            "ffmpeg", "-y",
            "-loop", "1", "-i", str(img_path),
            "-i", str(audio_path),
            "-vf", vf_filter,
            "-c:v", "libx264", "-preset", "ultrafast", "-tune", "stillimage",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest",
            str(scene_clip_path)
        ]

        proc = await asyncio.create_subprocess_exec(*cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        await proc.wait()
        scene_clips.append(str(scene_clip_path))

    # Step 2: Concatenate scene clips
    if progress_callback:
        await progress_callback(60, "Đang ghép nối các phân cảnh...")

    concat_list_path = temp_dir / "concat_list.txt"
    with open(concat_list_path, "w", encoding="utf-8") as f:
        for clip in scene_clips:
            clip_name = Path(clip).name
            f.write(f"file '{clip_name}'\n")

    merged_video_path = temp_dir / "merged_no_sub.mp4"
    concat_cmd = [
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0", "-i", "concat_list.txt",
        "-c", "copy",
        "merged_no_sub.mp4"
    ]
    proc = await asyncio.create_subprocess_exec(
        *concat_cmd,
        cwd=str(temp_dir),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    _, stderr_concat = await proc.communicate()

    if not merged_video_path.exists():
        print(f"[Video Engine Error] Concat failed: {stderr_concat.decode('utf-8', errors='ignore')}")
        raise RuntimeError(f"Lỗi ghép nối phân cảnh video: {stderr_concat.decode('utf-8', errors='ignore')[:200]}")

    # Step 3: Generate ASS Subtitles
    if progress_callback:
        await progress_callback(75, "Đang khởi tạo hiệu ứng chữ CapCut Style...")

    ass_path = temp_dir / "subtitles.ass"
    generate_ass_subtitles(scenes_data, str(ass_path), style_key=subtitle_style)

    # Step 4: Burn subtitles into final output video
    if progress_callback:
        await progress_callback(85, "Đang xuất video 9:16 độ phân giải 1080x1920...")

    abs_output_path = str(Path(output_video_path).resolve())

    final_cmd = [
        "ffmpeg", "-y",
        "-i", "merged_no_sub.mp4",
        "-vf", "subtitles=subtitles.ass",
        "-c:v", "libx264", "-preset", "fast", "-crf", "22",
        "-c:a", "aac", "-b:a", "192k",
        abs_output_path
    ]

    proc = await asyncio.create_subprocess_exec(
        *final_cmd,
        cwd=str(temp_dir),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    _, stderr_sub = await proc.communicate()

    if not Path(output_video_path).exists():
        print(f"[Video Engine Warning] Subtitle burn failed: {stderr_sub.decode('utf-8', errors='ignore')}. Using merged video fallback.")
        import shutil
        shutil.copy(str(merged_video_path), str(output_video_path))

    if progress_callback:
        await progress_callback(100, "Hoàn tất render video TikTok!")

    return str(output_video_path)
