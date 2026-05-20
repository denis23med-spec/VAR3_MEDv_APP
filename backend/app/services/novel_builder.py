"""Assemble the complete visual novel from story + generated images."""
import asyncio
import uuid
from datetime import datetime
from pathlib import Path

from app.config import NOVELS_PATH, UPLOAD_PATH
from app.models import Character, CharacterSprite, KnowledgeBase, VisualNovel
from app.services import image_generator as img_gen
from app.services.story_generator import _build_default_characters


async def build_novel(
    job_id: str,
    knowledge_base: KnowledgeBase,
    story_data: dict,
    character_uploads: list[tuple[str, Path]],  # [(name, path), ...]
    progress_callback,
) -> dict:
    """Build the full visual novel. Returns the novel dict ready to store."""

    novel_id = str(uuid.uuid4())
    novel_dir = NOVELS_PATH / novel_id
    novel_dir.mkdir(parents=True, exist_ok=True)

    # --- Build character list ---
    await progress_callback(55, "Создание персонажей...")

    if character_uploads:
        characters = []
        for i, (name, upload_path) in enumerate(character_uploads):
            char_id = f"char_{i + 1}"
            characters.append(
                Character(
                    id=char_id,
                    name=name,
                    description=f"Персонаж визуальной новеллы по теме «{knowledge_base.subject}»",
                    role="mentor" if i == 0 else "student",
                    sprites=CharacterSprite(),
                )
            )
    else:
        characters = _build_default_characters(knowledge_base.subject)

    # --- Generate character sprites ---
    await progress_callback(60, "Генерация изображений персонажей...")

    sprite_tasks = []
    for i, char in enumerate(characters):
        source = character_uploads[i][1] if i < len(character_uploads) else None
        sprite_tasks.append(
            img_gen.generate_character_sprites(
                char.id, char.name, char.description, source, novel_dir
            )
        )

    sprite_results = await asyncio.gather(*sprite_tasks, return_exceptions=True)
    for char, result in zip(characters, sprite_results):
        if isinstance(result, dict):
            char.sprites = CharacterSprite(**result)

    # --- Generate backgrounds ---
    await progress_callback(70, "Генерация фоновых изображений...")

    scenes_raw = story_data.get("scenes", [])
    unique_bg_prompts: dict[str, str] = {}
    for scene in scenes_raw:
        prompt = scene.get("background_prompt", "")
        if prompt and prompt not in unique_bg_prompts:
            unique_bg_prompts[prompt] = scene["id"]

    bg_tasks = []
    for prompt, scene_id in unique_bg_prompts.items():
        filename = f"bg_{scene_id}.png"
        bg_tasks.append((prompt, img_gen.txt2img(prompt, novel_dir, filename)))

    bg_map: dict[str, str] = {}
    if bg_tasks:
        bg_results = await asyncio.gather(*[t[1] for t in bg_tasks], return_exceptions=True)
        for (prompt, _), result in zip(bg_tasks, bg_results):
            if isinstance(result, str):
                bg_map[prompt] = result

    # --- Attach background URLs to scenes ---
    for scene in scenes_raw:
        prompt = scene.get("background_prompt", "")
        scene["background_url"] = bg_map.get(prompt, "")

    # --- Count questions ---
    total_questions = sum(
        1
        for scene in scenes_raw
        for entry in scene.get("entries", [])
        if entry.get("type") == "choice"
    )

    await progress_callback(90, "Сборка новеллы...")

    novel = {
        "id": novel_id,
        "title": story_data.get("title", knowledge_base.subject),
        "subject": knowledge_base.subject,
        "description": story_data.get("description", knowledge_base.description),
        "characters": [c.model_dump() for c in characters],
        "scenes": scenes_raw,
        "start_scene_id": story_data.get("start_scene_id", scenes_raw[0]["id"] if scenes_raw else ""),
        "total_questions": total_questions,
        "passing_score": 70,
        "knowledge_base": knowledge_base.model_dump(),
        "created_at": datetime.utcnow().isoformat(),
    }

    return novel
