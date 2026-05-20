"""Generate images via Stable Diffusion (AUTOMATIC1111 API) or create placeholders."""
import base64
import asyncio
import hashlib
import json
from pathlib import Path

import aiohttp
from PIL import Image, ImageDraw, ImageFont
import io

from app.config import settings, NOVELS_PATH


SD_TIMEOUT = aiohttp.ClientTimeout(total=120)

_QUALITY_SUFFIX = (
    ", masterpiece, best quality, highly detailed, sharp focus, 8k"
)
_NEG_PROMPT = (
    "blurry, low quality, bad anatomy, watermark, text, signature, "
    "nsfw, violent, gore, ugly, deformed"
)


async def check_sd_available() -> bool:
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=5)) as session:
            async with session.get(f"{settings.SD_API_URL}/sdapi/v1/samplers") as resp:
                return resp.status == 200
    except Exception:
        return False


async def txt2img(prompt: str, novel_dir: Path, filename: str) -> str:
    """Generate image from text prompt. Returns relative URL path."""
    out_path = novel_dir / filename

    if await check_sd_available():
        url = f"{settings.SD_API_URL}/sdapi/v1/txt2img"
        payload = {
            "prompt": prompt + _QUALITY_SUFFIX,
            "negative_prompt": _NEG_PROMPT,
            "steps": 25,
            "width": 1024,
            "height": 576,
            "cfg_scale": 7,
            "sampler_name": "DPM++ 2M Karras",
        }
        async with aiohttp.ClientSession(timeout=SD_TIMEOUT) as session:
            async with session.post(url, json=payload) as resp:
                data = await resp.json()
                img_b64 = data["images"][0]
                img_bytes = base64.b64decode(img_b64)
                out_path.write_bytes(img_bytes)
    else:
        _generate_placeholder(prompt, out_path, (1024, 576))

    return f"/static/novels/{novel_dir.name}/{filename}"


async def img2img(
    source_path: Path,
    prompt: str,
    novel_dir: Path,
    filename: str,
    denoising: float = 0.55,
) -> str:
    """Generate character sprite variant from source image. Returns relative URL."""
    out_path = novel_dir / filename

    if await check_sd_available() and source_path.exists():
        with open(source_path, "rb") as f:
            img_b64 = base64.b64encode(f.read()).decode()

        url = f"{settings.SD_API_URL}/sdapi/v1/img2img"
        payload = {
            "init_images": [img_b64],
            "prompt": prompt + _QUALITY_SUFFIX,
            "negative_prompt": _NEG_PROMPT,
            "denoising_strength": denoising,
            "steps": 25,
            "width": 512,
            "height": 768,
            "cfg_scale": 7,
            "sampler_name": "DPM++ 2M Karras",
        }
        async with aiohttp.ClientSession(timeout=SD_TIMEOUT) as session:
            async with session.post(url, json=payload) as resp:
                data = await resp.json()
                img_b64_out = data["images"][0]
                img_bytes = base64.b64decode(img_b64_out)
                out_path.write_bytes(img_bytes)
    else:
        _generate_placeholder(prompt, out_path, (512, 768), is_character=True)

    return f"/static/novels/{novel_dir.name}/{filename}"


async def generate_character_sprites(
    character_id: str,
    char_name: str,
    char_description: str,
    source_image: Path | None,
    novel_dir: Path,
) -> dict[str, str]:
    """Generate all emotion variants for a character."""
    emotions = {
        "neutral": "neutral expression, calm, professional",
        "happy": "happy, smiling, cheerful expression",
        "thinking": "thoughtful, pondering, hand on chin",
        "sad": "sad, concerned, worried expression",
        "surprised": "surprised, eyes wide, astonished",
    }

    base_prompt = (
        f"anime-style character, {char_description}, "
        f"full body portrait, white background, clean lineart, "
        f"visual novel character sprite"
    )

    sprites: dict[str, str] = {}
    tasks = []

    for emotion, emotion_desc in emotions.items():
        prompt = f"{base_prompt}, {emotion_desc}"
        filename = f"{character_id}_{emotion}.png"

        if source_image and source_image.exists():
            tasks.append((emotion, img2img(source_image, prompt, novel_dir, filename, denoising=0.5)))
        else:
            tasks.append((emotion, txt2img(prompt, novel_dir, filename)))

    results = await asyncio.gather(*[t[1] for t in tasks], return_exceptions=True)
    for (emotion, _), result in zip(tasks, results):
        if isinstance(result, Exception):
            filename = f"{character_id}_{emotion}.png"
            _generate_placeholder(emotion, novel_dir / filename, (512, 768), is_character=True)
            sprites[emotion] = f"/static/novels/{novel_dir.name}/{character_id}_{emotion}.png"
        else:
            sprites[emotion] = result

    return sprites


def _generate_placeholder(
    label: str,
    out_path: Path,
    size: tuple[int, int],
    is_character: bool = False,
) -> None:
    """Create a coloured placeholder image with text."""
    color = (60, 90, 140) if not is_character else (140, 90, 60)
    img = Image.new("RGB", size, color=color)
    draw = ImageDraw.Draw(img)

    # Semi-transparent overlay
    overlay = Image.new("RGBA", size, (0, 0, 0, 80))
    img.paste(Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB"))

    draw = ImageDraw.Draw(img)
    text = label[:60]
    # Wrap text
    words = text.split()
    lines = []
    current = ""
    for word in words:
        if len(current) + len(word) + 1 > 30:
            lines.append(current)
            current = word
        else:
            current = (current + " " + word).strip()
    if current:
        lines.append(current)

    y = size[1] // 2 - len(lines) * 12
    for line in lines:
        draw.text((size[0] // 2, y), line, fill=(255, 255, 255), anchor="mm")
        y += 26

    if is_character:
        draw.text((size[0] // 2, size[1] - 30), "[персонаж]", fill=(200, 200, 200), anchor="mm")
    else:
        draw.text((size[0] // 2, size[1] - 30), "[фон]", fill=(200, 200, 200), anchor="mm")

    img.save(out_path, "PNG")
