import httpx
from bs4 import BeautifulSoup
import re
from typing import Optional, Dict

async def extract_content_from_url(url: str) -> Dict[str, str]:
    """
    Crawls a webpage URL and extracts the main title and core article body text.
    """
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        )
    }
    
    async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
        response = await client.get(url, headers=headers)
        response.raise_for_status()
        html = response.text

    soup = BeautifulSoup(html, "html.parser")

    # Remove script, style, header, footer, nav elements
    for element in soup(["script", "style", "nav", "footer", "header", "aside", "form", "iframe"]):
        element.decompose()

    # Extract title
    title = ""
    if soup.title and soup.title.string:
        title = soup.title.string.strip()
    elif soup.find("h1"):
        title = soup.find("h1").get_text().strip()

    # Extract main body paragraphs
    paragraphs = []
    # Common article body selectors
    article = soup.find("article") or soup.find("main") or soup
    
    for p in article.find_all("p"):
        text = p.get_text().strip()
        if len(text) > 30:  # Ignore short metadata links or buttons
            paragraphs.append(text)

    full_text = "\n\n".join(paragraphs)
    
    # Truncate text if too long (max 3000 chars for LLM processing)
    if len(full_text) > 3000:
        full_text = full_text[:3000] + "..."

    return {
        "title": title or "Nội dung web",
        "content": full_text or "Không thể bóc tách nội dung chi tiết từ trang web này."
    }
