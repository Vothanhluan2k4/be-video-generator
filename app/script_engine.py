import os
import json
import re
from typing import Dict, Any, List
from google import genai
from google.genai import types

def generate_fallback_script(input_text: str, is_url: bool = False, target_duration: str = "30-60s") -> Dict[str, Any]:
    """
    Fallback script generator when LLM API keys are not present or fail.
    Splits text into engaging 9:16 scenes for TikTok based on target duration.
    """
    clean_text = re.sub(r'\s+', ' ', input_text).strip()
    sentences = [s.strip() for s in re.split(r'[.!?]\s+', clean_text) if len(s.strip()) > 10]
    
    if not sentences:
        sentences = ["Khám phá thông tin thú vị và bất ngờ ngay trong video ngắn hôm nay!"]

    # Select sentence count based on target duration
    scene_counts = {
        "15-30s": 3,
        "30-60s": 5,
        "60-90s": 8,
        "90-180s": 12
    }
    max_scenes = scene_counts.get(target_duration, 5)
    selected = sentences[:max_scenes]
    
    scenes = []
    # Scene 1 Hook
    hook_narration = f"Bạn có biết: {selected[0]}?" if not selected[0].startswith("Bạn") else selected[0]
    scenes.append({
        "scene_id": 1,
        "narration": hook_narration,
        "image_prompt": f"Hyper-realistic dramatic cinematic vertical 9:16 portrait photo illustrating: {selected[0][:80]}, dramatic lighting, 8k render, masterpiece",
        "duration_estimate": 4.0
    })

    for idx, sentence in enumerate(selected[1:], start=2):
        scenes.append({
            "scene_id": idx,
            "narration": sentence,
            "image_prompt": f"Cinematic detailed vertical 9:16 image of {sentence[:80]}, high resolution, vibrant colors, trending on artstation",
            "duration_estimate": 4.5
        })

    # Call to action final scene
    scenes.append({
        "scene_id": len(scenes) + 1,
        "narration": "Hãy bấm theo dõi để cập nhật thêm nhiều thông tin hữu ích mỗi ngày!",
        "image_prompt": "Futuristic vertical 9:16 background with glowing follow notification icon and vibrant neon particle effects, 8k",
        "duration_estimate": 3.5
    })

    return {
        "title": "Video Ngắn TikTok 9:16",
        "bgm_genre": "energetic",
        "target_duration": target_duration,
        "scenes": scenes
    }

async def generate_script(input_text: str, source_type: str = "prompt", target_duration: str = "30-60s") -> Dict[str, Any]:
    """
    Generates a structured TikTok script using Gemini API if key exists,
    otherwise falls back gracefully to local generator.
    """
    gemini_key = os.environ.get("GEMINI_API_KEY")
    
    if not gemini_key:
        print("[Script Engine] No GEMINI_API_KEY found in environment. Using smart local generator.")
        return generate_fallback_script(input_text, is_url=(source_type == "url"), target_duration=target_duration)

    duration_specs = {
        "15-30s": "Tạo kịch bản ngắn siêu gọn (15 - 30 giây), gồm 3 đến 4 cảnh.",
        "30-60s": "Tạo kịch bản chuẩn TikTok (30 - 60 giây), gồm 5 đến 7 cảnh.",
        "60-90s": "Tạo kịch bản chuyên sâu (60 - 90 giây), gồm 8 đến 10 cảnh.",
        "90-180s": "Tạo kịch bản dạng Video dài (90 - 180 giây), gồm 12 đến 15 cảnh."
    }
    spec_text = duration_specs.get(target_duration, duration_specs["30-60s"])

    try:
        client = genai.Client(api_key=gemini_key)
        
        system_instruction = (
            "Bạn là chuyên gia sáng tạo nội dung Video ngắn TikTok chuẩn tỷ lệ 9:16 với hàng triệu lượt xem. "
            "Nhiệm vụ của bạn là nhận thông tin đầu vào (Ý tưởng hoặc Bài báo) và viết kịch bản dạng JSON. "
            "Yêu cầu:\n"
            f"1. THỜI LƯỢNG MỤC TIÊU: {target_duration}. {spec_text}\n"
            "2. Cảnh 1 phải có câu HOOK cực kỳ gây tò mò trong 3 giây đầu.\n"
            "3. Lời thoại (narration) viết bằng tiếng Việt tự nhiên, hấp dẫn, dễ đọc.\n"
            "4. image_prompt viết bằng tiếng Anh chi tiết, mô tả hình ảnh dọc (vertical 9:16), cinematic, 8k.\n"
            "5. Đảm bảo phản hồi ĐÚNG định dạng JSON chuẩn không chứa ký tự thừa."
        )

        user_prompt = f"""
        Tạo kịch bản TikTok từ nguồn ({source_type}) với thời lượng mục tiêu {target_duration}:
        ---
        {input_text}
        ---

        Cấu trúc JSON yêu cầu:
        {{
          "title": "Tiêu đề video cuốn hút",
          "bgm_genre": "upbeat / dramatic / chill / mystery",
          "scenes": [
            {{
              "scene_id": 1,
              "narration": "Lời thoại cảnh 1 (Hook 3s)",
              "image_prompt": "Detailed English image prompt for vertical 9:16 shot...",
              "duration_estimate": 4.0
            }}
          ]
        }}
        """

        models_to_try = [
            "gemini-flash-latest",
            "gemini-3.1-flash-lite",
            "gemini-3.5-flash",
            "gemini-3.6-flash"
        ]
        response = None
        
        for m in models_to_try:
            try:
                response = client.models.generate_content(
                    model=m,
                    contents=user_prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system_instruction,
                        response_mime_type="application/json",
                        temperature=0.7
                    )
                )
                if response and response.text:
                    break
            except Exception as model_err:
                print(f"[Script Engine] Model {m} unavailable ({model_err}). Trying next...")
                continue
                
        if not response or not response.text:
            raise ValueError("All Gemini script models failed or exceeded quota.")
        
        script_data = json.loads(response.text)
        script_data["target_duration"] = target_duration
        return script_data

    except Exception as e:
        print(f"[Script Engine] Error calling Gemini API: {e}. Falling back to local script generator.")
        return generate_fallback_script(input_text, is_url=(source_type == "url"), target_duration=target_duration)

