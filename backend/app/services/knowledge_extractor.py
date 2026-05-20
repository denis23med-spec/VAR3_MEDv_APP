"""Extract structured knowledge base from lecture text using Claude."""
import json
import anthropic
from app.config import settings
from app.models import KnowledgeBase


_SYSTEM = """Ты — опытный методист и эксперт по разработке учебных программ.
Твоя задача — формализовать содержание лекции в структурированную базу знаний
для последующего создания образовательной визуальной новеллы."""

_PROMPT_TEMPLATE = """Проанализируй следующий текст лекции и извлеки структурированную базу знаний.

ТЕКСТ ЛЕКЦИИ:
{lecture_text}

Верни ТОЛЬКО валидный JSON без markdown-блоков, в точно следующем формате:
{{
  "subject": "Название предмета/темы (строка)",
  "description": "Краткое описание темы для студента (2-3 предложения)",
  "learning_objectives": [
    "Студент будет знать...",
    "Студент сможет...",
    "Студент научится..."
  ],
  "key_concepts": [
    {{
      "term": "Название термина",
      "definition": "Чёткое определение",
      "importance": "core"
    }}
  ],
  "topic_outline": [
    "Раздел 1: ...",
    "Раздел 2: ..."
  ]
}}

Правила:
- importance может быть: "core" (ключевые понятия), "supporting" (вспомогательные), "detail" (детали)
- Включи 8-15 ключевых концепций
- Выдели 3-6 целей обучения
- Строго соблюдай формат JSON
"""


async def extract_knowledge(lecture_text: str) -> KnowledgeBase:
    client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)

    # Truncate very long lectures to avoid token limits
    max_chars = 30_000
    if len(lecture_text) > max_chars:
        lecture_text = lecture_text[:max_chars] + "\n\n[...текст сокращён для обработки...]"

    message = await client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=4096,
        system=_SYSTEM,
        messages=[{"role": "user", "content": _PROMPT_TEMPLATE.format(lecture_text=lecture_text)}],
    )

    raw = message.content[0].text.strip()
    # Strip markdown code blocks if present
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()

    data = json.loads(raw)
    return KnowledgeBase(**data)
