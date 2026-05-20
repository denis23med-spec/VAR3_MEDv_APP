from pydantic import BaseModel, Field
from typing import Optional
from enum import Enum


class GenerationStatus(str, Enum):
    PENDING = "pending"
    PARSING = "parsing"
    EXTRACTING = "extracting"
    GENERATING_STORY = "generating_story"
    GENERATING_IMAGES = "generating_images"
    ASSEMBLING = "assembling"
    DONE = "done"
    ERROR = "error"


class GenerationJob(BaseModel):
    job_id: str
    status: GenerationStatus = GenerationStatus.PENDING
    progress: int = 0  # 0-100
    message: str = ""
    novel_id: Optional[str] = None
    error: Optional[str] = None


# Visual Novel data structures

class CharacterSprite(BaseModel):
    neutral: str = ""
    happy: str = ""
    thinking: str = ""
    sad: str = ""
    surprised: str = ""


class Character(BaseModel):
    id: str
    name: str
    description: str
    role: str  # "mentor" | "student" | "narrator"
    sprites: CharacterSprite = Field(default_factory=CharacterSprite)


class DialogueEntry(BaseModel):
    type: str = "dialogue"  # "dialogue" | "narration"
    character_id: Optional[str] = None
    emotion: str = "neutral"
    text: str


class ChoiceOption(BaseModel):
    text: str
    next_scene_id: str
    correct: bool
    feedback: str


class ChoiceEntry(BaseModel):
    type: str = "choice"
    question: str
    knowledge_point: str
    options: list[ChoiceOption]


class Scene(BaseModel):
    id: str
    title: str
    background_url: str = ""
    background_prompt: str = ""
    entries: list[DialogueEntry | ChoiceEntry]
    next_scene_id: Optional[str] = None  # auto-advance if no choice


class KnowledgePoint(BaseModel):
    term: str
    definition: str
    importance: str  # "core" | "supporting" | "detail"


class KnowledgeBase(BaseModel):
    subject: str
    description: str
    learning_objectives: list[str]
    key_concepts: list[KnowledgePoint]
    topic_outline: list[str]


class VisualNovel(BaseModel):
    id: str
    title: str
    subject: str
    description: str
    characters: list[Character]
    scenes: list[Scene]
    start_scene_id: str
    total_questions: int = 0
    passing_score: int = 70  # percent
    created_at: str = ""
