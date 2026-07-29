import os
import asyncio
import subprocess
from typing import Dict, Any, List, Tuple
from pathlib import Path
import edge_tts
from gtts import gTTS
from google import genai
from google.genai import types

def get_audio_duration(audio_path: str) -> float:
    """Gets exact duration of an audio file in seconds using ffprobe."""
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        audio_path
    ]
    try:
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        return float(res.stdout.strip())
    except Exception:
        return 4.0

def generate_word_timestamps_from_text(text: str, duration: float) -> List[Dict[str, Any]]:
    """Proportionally distributes word timestamps over total audio duration."""
    words = text.strip().split()
    if not words:
        return []
    time_per_word = duration / len(words)
    word_timestamps = []
    for i, w in enumerate(words):
        word_timestamps.append({
            "word": w,
            "start": round(i * time_per_word, 3),
            "end": round((i + 1) * time_per_word, 3)
        })
    return word_timestamps

async def generate_gemini_tts(text: str, voice_code: str, output_audio_path: str) -> Tuple[float, List[Dict[str, Any]]]:
    """Generates natural Vietnamese speech using Gemini 2.0 Flash Audio output."""
    gemini_key = os.environ.get("GEMINI_API_KEY")
    if not gemini_key:
        print("[TTS Engine] No GEMINI_API_KEY. Falling back to Edge TTS (Nam Minh).")
        return await generate_edge_tts(text, "vi-VN-NamMinhNeural", output_audio_path)

    voice_name = voice_code.replace("gemini-", "") if "gemini-" in voice_code else "Aoede"
    
    try:
        client = genai.Client(api_key=gemini_key)
        prompt = (
            "Đọc văn bản sau đây bằng giọng đọc tiếng Việt chuẩn, tự nhiên, truyền cảm, rõ vần rõ tiếng. "
            "YÊU CẦU QUAN TRỌNG: CHỈ ĐỌC ĐÚNG NỘI DUNG VĂN BẢN ĐƯỢC CUNG CẤP, KHÔNG THÊM BẤT KỲ LỜI DẪN, LỜI CHÀO HAY CÂU NÓI NÀO KHÁC.\n\n"
            f"Văn bản: {text}"
        )
        
        response = await asyncio.to_thread(
            client.models.generate_content,
            model="gemini-2.0-flash-exp",
            contents=prompt,
            config=types.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=types.SpeechConfig(
                    voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(
                            voice_name=voice_name
                        )
                    )
                )
            )
        )
        
        audio_bytes = None
        for part in response.candidates[0].content.parts:
            if part.inline_data:
                audio_bytes = part.inline_data.data
                break
                
        if not audio_bytes:
            raise ValueError("Gemini API return empty audio payload.")
            
        temp_pcm = output_audio_path + ".pcm"
        with open(temp_pcm, "wb") as f:
            f.write(audio_bytes)
            
        # Convert PCM 24kHz 16-bit mono to MP3 using FFmpeg
        cmd = [
            "ffmpeg", "-y",
            "-f", "s16le", "-ar", "24000", "-ac", "1",
            "-i", temp_pcm,
            "-c:a", "libmp3lame", "-b:a", "192k",
            output_audio_path
        ]
        proc = await asyncio.create_subprocess_exec(*cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        await proc.wait()
        
        if os.path.exists(temp_pcm):
            os.remove(temp_pcm)
            
        duration = get_audio_duration(output_audio_path)
        timestamps = generate_word_timestamps_from_text(text, duration)
        return duration, timestamps
    except Exception as e:
        print(f"[TTS Engine] Gemini TTS error: {e}. Falling back to Edge TTS (Nam Minh Neural).")
        return await generate_edge_tts(text, "vi-VN-NamMinhNeural", output_audio_path)

async def generate_gtts(text: str, output_audio_path: str) -> Tuple[float, List[Dict[str, Any]]]:
    """Generates speech using Google Text-to-Speech (gTTS)."""
    def _run_gtts():
        tts = gTTS(text=text, lang='vi', slow=False)
        tts.save(output_audio_path)

    await asyncio.to_thread(_run_gtts)
    duration = get_audio_duration(output_audio_path)
    timestamps = generate_word_timestamps_from_text(text, duration)
    return duration, timestamps

async def generate_edge_tts(text: str, voice_name: str, output_audio_path: str) -> Tuple[float, List[Dict[str, Any]]]:
    """Generates speech using Microsoft Edge TTS with robust fallback."""
    clean_text = text.strip() if (text and text.strip()) else "Xin chào các bạn"
    
    # Default to high quality Vietnamese male voice if invalid voice passed
    if voice_name not in ["vi-VN-NamMinhNeural", "vi-VN-HoaiMyNeural", "vi-VN-HoaiBaoNeural", "en-US-GuyNeural", "en-US-AriaNeural"]:
        voice_name = "vi-VN-NamMinhNeural"

    try:
        communicate = edge_tts.Communicate(clean_text, voice_name)
        submaker = edge_tts.SubMaker()
        
        with open(output_audio_path, "wb") as audio_file:
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    audio_file.write(chunk["data"])
                elif chunk["type"] == "WordBoundary":
                    submaker.feed(chunk)

        word_timestamps = []
        for cue in submaker.cues:
            start_sec = cue.start.total_seconds()
            end_sec = cue.end.total_seconds()
            word_text = cue.value.strip()
            word_timestamps.append({
                "word": word_text,
                "start": start_sec,
                "end": end_sec
            })

        duration = word_timestamps[-1]["end"] if word_timestamps else get_audio_duration(output_audio_path)
        return duration, word_timestamps
    except Exception as e:
        print(f"[TTS Engine] Edge TTS error ({e}). Falling back to Google Voice (gTTS).")
        return await generate_gtts(clean_text, output_audio_path)

async def generate_speech_and_timestamps(
    text: str,
    voice_name: str,
    output_audio_path: str
) -> Tuple[float, List[Dict[str, Any]]]:
    """
    Main router for text-to-speech generation.
    Supports:
    - High-quality Microsoft Neural TTS voices ('vi-VN-HoaiMyNeural', 'vi-VN-NamMinhNeural')
    - Google Voice / gTTS ('gtts-vi')
    """
    voice_mapping = {
        "gemini-Aoede": "vi-VN-HoaiMyNeural",
        "gemini-Puck": "vi-VN-NamMinhNeural",
        "gemini-vi-female": "vi-VN-HoaiMyNeural",
        "gemini-vi-male": "vi-VN-NamMinhNeural",
    }
    
    target_voice = voice_mapping.get(voice_name, voice_name)
    
    if target_voice == "gtts-vi":
        return await generate_gtts(text, output_audio_path)
    else:
        return await generate_edge_tts(text, target_voice, output_audio_path)

