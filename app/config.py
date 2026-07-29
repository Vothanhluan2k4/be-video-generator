import os
from pathlib import Path
try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:
    pass


BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "output"
ASSETS_DIR = BASE_DIR / "assets"
BGM_DIR = ASSETS_DIR / "bgm"
FONTS_DIR = ASSETS_DIR / "fonts"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
ASSETS_DIR.mkdir(parents=True, exist_ok=True)
BGM_DIR.mkdir(parents=True, exist_ok=True)
FONTS_DIR.mkdir(parents=True, exist_ok=True)

# Default TTS Voices
VOICES = {
    "gemini-vi-female": {"name": "gemini-Aoede", "label": "Gemini AI (Nữ - Giọng đọc Tiếng Việt chuẩn tự nhiên)"},
    "gemini-vi-male": {"name": "gemini-Puck", "label": "Gemini AI (Nam - Giọng đọc Tiếng Việt truyền cảm)"},
    "gtts-vi": {"name": "gtts-vi", "label": "Google Voice (Giọng đọc Tiếng Việt chuẩn Google)"},
    "vi-namminh": {"name": "vi-VN-NamMinhNeural", "label": "Nam Minh (Nam - Giọng Bắc)"},
    "vi-hoaibao": {"name": "vi-VN-HoaiBaoNeural", "label": "Hoài Bảo (Nam - Truyền cảm)"},
    "vi-hoaimy": {"name": "vi-VN-HoaiMyNeural", "label": "Hoài Mỹ (Nữ - Truyền cảm)"},
    "en-guy": {"name": "en-US-GuyNeural", "label": "Guy (English Male)"},
    "en-aria": {"name": "en-US-AriaNeural", "label": "Aria (English Female)"}
}

# Subtitle Styles (Ass / FFmpeg formatting)
SUBTITLE_STYLES = {
    "capcut_yellow": {
        "label": "CapCut Bouncy (Vàng + Viền đen)",
        "font": "Arial",
        "fontsize": 28,
        "primary_color": "&H0000FFFF",  # Yellow in ASS (AABBGGRR format)
        "outline_color": "&H00000000",  # Black outline
        "outline": 3,
        "shadow": 1
    },
    "cyber_cyan": {
        "label": "Cyber Cyan (Xanh Neon)",
        "font": "Arial",
        "fontsize": 28,
        "primary_color": "&H00FFFF00",  # Cyan
        "outline_color": "&H00000000",
        "outline": 3,
        "shadow": 1
    },
    "classic_white": {
        "label": "Classic Bold (Trắng cổ điển)",
        "font": "Arial",
        "fontsize": 26,
        "primary_color": "&H00FFFFFF",  # White
        "outline_color": "&H00000000",
        "outline": 2,
        "shadow": 1
    }
}
