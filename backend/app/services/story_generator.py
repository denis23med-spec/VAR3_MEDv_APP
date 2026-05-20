"""Generate the complete visual novel story structure using Claude."""
import json
import anthropic
from app.config import settings
from app.models import KnowledgeBase, VisualNovel, Character, CharacterSprite, Scene


_SYSTEM = """Ты — опытный сценарист образовательных визуальных новелл.
Ты создаёшь увлекательные интерактивные истории, которые обучают студентов через нарратив,
диалоги персонажей и выбор с образовательными вопросами.
Твои истории сочетают эмоциональное вовлечение с точным изложением учебного материала."""

_PROMPT_TEMPLATE = """Создай полную образовательную визуальную новеллу на основе следующей базы знаний.

БАЗА ЗНАНИЙ:
{knowledge_json}

ПЕРСОНАЖИ (доступны для использования в диалогах):
{characters_desc}

ТРЕБОВАНИЯ К НОВЕЛЛЕ:
1. Создай связную историю из 12-18 сцен
2. История должна обучать ВСЕМ ключевым концепциям из базы знаний
3. Включи 5-8 точек выбора (вопросы с вариантами ответов)
4. Неправильные ответы ведут к объясняющей сцене, затем возвращают студента
5. История должна быть вовлекающей: реальные сценарии, профессиональные ситуации
6. Каждый диалог должен естественно вплетать учебный материал
7. Завершение зависит от успеха студента

ФОРМАТ ВЫВОДА — строго валидный JSON:
{{
  "title": "Название новеллы",
  "description": "Краткое описание для студента",
  "scenes": [
    {{
      "id": "scene_001",
      "title": "Название сцены",
      "background_prompt": "Описание фона на английском для Stable Diffusion (detailed, realistic)",
      "entries": [
        {{
          "type": "narration",
          "text": "Нарративный текст от автора"
        }},
        {{
          "type": "dialogue",
          "character_id": "char_1",
          "emotion": "neutral",
          "text": "Текст реплики персонажа"
        }},
        {{
          "type": "choice",
          "question": "Вопрос для проверки знаний",
          "knowledge_point": "Термин из базы знаний",
          "options": [
            {{
              "text": "Правильный вариант ответа",
              "next_scene_id": "scene_XXX",
              "correct": true,
              "feedback": "Отличная работа! Краткое подтверждение/объяснение"
            }},
            {{
              "text": "Неправильный вариант",
              "next_scene_id": "scene_XXX_wrong",
              "correct": false,
              "feedback": "Неверно. Подсказка к правильному ответу"
            }},
            {{
              "text": "Ещё один неправильный вариант",
              "next_scene_id": "scene_XXX_wrong2",
              "correct": false,
              "feedback": "Неверно. Краткое объяснение"
            }}
          ]
        }}
      ],
      "next_scene_id": "scene_002"
    }}
  ],
  "start_scene_id": "scene_001"
}}

ПРАВИЛА:
- emotion может быть: neutral, happy, thinking, sad, surprised
- Для сцен без выбора указывай next_scene_id в корне сцены
- Для сцен с выбором next_scene_id внутри каждого option
- Сцены с неправильными ответами (scene_XXX_wrong) должны объяснять и вести к правильной сцене
- background_prompt — краткое описание на английском: "modern hospital corridor, bright lighting, photorealistic"
- Финальная сцена: id "scene_final", без next_scene_id
- Верни ТОЛЬКО JSON, без markdown, без пояснений
"""


def _build_characters_desc(characters: list[Character]) -> str:
    lines = []
    for c in characters:
        lines.append(f"- {c.id}: {c.name} ({c.role}) — {c.description}")
    return "\n".join(lines)


async def generate_story(
    knowledge_base: KnowledgeBase,
    characters: list[Character],
) -> dict:
    client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)

    kb_json = json.dumps(knowledge_base.model_dump(), ensure_ascii=False, indent=2)
    chars_desc = _build_characters_desc(characters)

    message = await client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=8192,
        system=_SYSTEM,
        messages=[
            {
                "role": "user",
                "content": _PROMPT_TEMPLATE.format(
                    knowledge_json=kb_json,
                    characters_desc=chars_desc,
                ),
            }
        ],
    )

    raw = message.content[0].text.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()
    if raw.endswith("```"):
        raw = raw[:-3].strip()

    return json.loads(raw)


def _build_default_characters(subject: str) -> list[Character]:
    """Fallback characters when user provides none."""
    return [
        Character(
            id="char_mentor",
            name="Профессор Иванов",
            description=f"Опытный преподаватель по теме «{subject}»",
            role="mentor",
            sprites=CharacterSprite(),
        ),
        Character(
            id="char_student",
            name="Алёна",
            description="Старательная студентка, изучающая материал",
            role="student",
            sprites=CharacterSprite(),
        ),
    ]
