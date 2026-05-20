import asyncio
import shutil
import uuid
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile, BackgroundTasks
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi import Request

from app.config import BASE_DIR, UPLOAD_PATH, settings
from app.database import init_db, upsert_job, get_job, save_novel, get_novel, list_novels
from app.services.lecture_parser import extract_text
from app.services.knowledge_extractor import extract_knowledge
from app.services.story_generator import generate_story
from app.services.novel_builder import build_novel


app = FastAPI(title="EduNovel — Генератор образовательных визуальных новелл", version="1.0.0")

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


@app.on_event("startup")
async def startup():
    await init_db()


# ─── Pages ──────────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    novels = await list_novels()
    return templates.TemplateResponse("index.html", {"request": request, "novels": novels})


@app.get("/play/{novel_id}", response_class=HTMLResponse)
async def play(request: Request, novel_id: str):
    record = await get_novel(novel_id)
    if not record:
        raise HTTPException(404, "Новелла не найдена")
    return templates.TemplateResponse(
        "player.html",
        {"request": request, "novel_id": novel_id, "title": record["title"]},
    )


# ─── API ─────────────────────────────────────────────────────────────────────

@app.get("/api/novels")
async def api_list_novels():
    return await list_novels()


@app.get("/api/novels/{novel_id}")
async def api_get_novel(novel_id: str):
    record = await get_novel(novel_id)
    if not record:
        raise HTTPException(404, "Новелла не найдена")
    return record["data"]


@app.get("/api/jobs/{job_id}")
async def api_get_job(job_id: str):
    job = await get_job(job_id)
    if not job:
        raise HTTPException(404, "Задача не найдена")
    return job


@app.post("/api/generate")
async def api_generate(
    background_tasks: BackgroundTasks,
    lecture: UploadFile = File(...),
    char1_name: str = Form(default="Профессор"),
    char2_name: str = Form(default="Студентка"),
    char1_image: Optional[UploadFile] = File(default=None),
    char2_image: Optional[UploadFile] = File(default=None),
):
    if not settings.ANTHROPIC_API_KEY:
        raise HTTPException(400, "ANTHROPIC_API_KEY не настроен. Создайте файл .env")

    allowed_lecture = {".pdf", ".docx", ".doc", ".txt", ".md", ".pptx", ".ppt"}
    suffix = Path(lecture.filename).suffix.lower()
    if suffix not in allowed_lecture:
        raise HTTPException(400, f"Формат файла {suffix} не поддерживается")

    job_id = str(uuid.uuid4())
    await upsert_job(job_id, status="pending", progress=0, message="Загрузка файлов...")

    # Save uploaded files
    job_dir = UPLOAD_PATH / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    lecture_path = job_dir / f"lecture{suffix}"
    with open(lecture_path, "wb") as f:
        shutil.copyfileobj(lecture.file, f)

    char_uploads = []
    for name, file_obj in [(char1_name, char1_image), (char2_name, char2_image)]:
        if file_obj and file_obj.filename:
            char_suffix = Path(file_obj.filename).suffix.lower()
            char_path = job_dir / f"{name.replace(' ', '_')}{char_suffix}"
            with open(char_path, "wb") as f:
                shutil.copyfileobj(file_obj.file, f)
            char_uploads.append((name, char_path))

    background_tasks.add_task(_run_generation, job_id, lecture_path, char_uploads)

    return {"job_id": job_id}


async def _run_generation(
    job_id: str,
    lecture_path: Path,
    char_uploads: list[tuple[str, Path]],
):
    async def progress(pct: int, msg: str):
        await upsert_job(job_id, status="generating_images" if pct > 50 else "extracting",
                         progress=pct, message=msg)

    try:
        await upsert_job(job_id, status="parsing", progress=5, message="Разбор лекции...")
        lecture_text = await extract_text(lecture_path)

        await upsert_job(job_id, status="extracting", progress=20, message="Извлечение базы знаний...")
        knowledge_base = await extract_knowledge(lecture_text)

        await upsert_job(job_id, status="generating_story", progress=35, message="Генерация сюжета...")
        from app.services.story_generator import _build_default_characters
        characters = _build_default_characters(knowledge_base.subject) if not char_uploads else []
        story_data = await generate_story(knowledge_base, characters or _build_default_characters(knowledge_base.subject))

        novel_dict = await build_novel(job_id, knowledge_base, story_data, char_uploads, progress)

        await upsert_job(job_id, status="assembling", progress=95, message="Сохранение новеллы...")
        await save_novel(
            novel_dict["id"],
            novel_dict["title"],
            novel_dict["subject"],
            novel_dict,
        )

        await upsert_job(
            job_id,
            status="done",
            progress=100,
            message="Готово!",
            novel_id=novel_dict["id"],
        )

    except Exception as exc:
        await upsert_job(job_id, status="error", progress=0,
                         message="Ошибка генерации", error=str(exc))
        raise
