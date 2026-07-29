import os
import urllib.parse
import httpx
import random
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

def create_fallback_image(output_path: str, scene_num: int, prompt_text: str):
    """
    Creates a clean gradient placeholder image in 9:16 vertical ratio (1080x1920)
    if network image generation fails.
    """
    width, height = 1080, 1920
    img = Image.new("RGB", (width, height), color=(20, 24, 33))
    draw = ImageDraw.Draw(img)
    
    # Draw simple gradient effect
    for y in range(height):
        r = int(20 + (y / height) * 40)
        g = int(24 + (y / height) * 60)
        b = int(33 + (y / height) * 90)
        draw.line([(0, y), (width, y)], fill=(r, g, b))

    # Draw scene text
    text = f"SCENE {scene_num}\n\n{prompt_text[:60]}..."
    draw.text((width // 2, height // 2), text, fill=(255, 255, 255), anchor="mm")
    img.save(output_path, quality=95)

async def generate_scene_image(prompt: str, output_path: str, scene_num: int = 1) -> str:
    """
    Generates a 9:16 vertical image using Pollinations AI (Flux / Turbo model).
    Width: 1080, Height: 1920.
    """
    clean_prompt = prompt.replace("\n", " ").strip()
    encoded_prompt = urllib.parse.quote(f"vertical 9:16 portrait format, tiktok style, {clean_prompt}, masterpiece, 8k resolution, cinematic lighting")
    seed = random.randint(1, 999999)
    image_url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width=1080&height=1920&model=flux&seed={seed}&nologo=true"

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0 Safari/537.36"
    }

    try:
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
            resp = await client.get(image_url, headers=headers)
            if resp.status_code == 200 and len(resp.content) > 5000:
                with open(output_path, "wb") as f:
                    f.write(resp.content)
                return output_path
            else:
                # Try fast turbo model if flux times out / fails
                turbo_url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width=1080&height=1920&model=turbo&seed={seed}&nologo=true"
                resp_turbo = await client.get(turbo_url, headers=headers)
                if resp_turbo.status_code == 200 and len(resp_turbo.content) > 5000:
                    with open(output_path, "wb") as f:
                        f.write(resp_turbo.content)
                    return output_path

                print(f"[Image Engine] Non-200 or empty response for scene {scene_num}. Using clean placeholder.")
                create_fallback_image(output_path, scene_num, prompt)
                return output_path
    except Exception as e:
        err_msg = str(e) if str(e) else type(e).__name__
        print(f"[Image Engine] Error fetching image for scene {scene_num} ({err_msg}). Using clean placeholder.")
        create_fallback_image(output_path, scene_num, prompt)
        return output_path
