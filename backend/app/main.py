"""HTTP API (FastAPI). Thin layer: parse input, call CareerAssistant, map errors."""
import logging

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from .assistant import CareerAssistant
from .config import load_settings
from .errors import AppError, BadInput, NotFound
from .extract import extract_text
from .llm import GeminiLLM, LLMError, LLMNotConfigured
from .store import Store

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("app")

settings = load_settings()
store = Store(settings.data_dir)
llm = GeminiLLM(settings.gemini_api_key, settings.gemini_model, settings.data_dir / "logs" / "llm_calls.jsonl")
assistant = CareerAssistant(store, llm, settings)

app = FastAPI(title="Career Intelligence Assistant", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------- errors
@app.exception_handler(AppError)
async def _app_error(request: Request, exc: AppError):
    # Log every refusal with its reason (rejected content, duplicates, bad input) for observability.
    log.info("refused %s %s -> %s %s: %s", request.method, request.url.path, exc.status_code,
             type(exc).__name__, exc.message)
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


@app.exception_handler(LLMNotConfigured)
async def _llm_not_configured(_: Request, exc: LLMNotConfigured):
    return JSONResponse(status_code=503, content={"detail": str(exc)})


@app.exception_handler(LLMError)
async def _llm_error(_: Request, exc: LLMError):
    log.warning("LLM error: %s", exc)
    return JSONResponse(status_code=502, content={"detail": str(exc)})


# ---------------------------------------------------------------------- helpers
async def _read_input(file: UploadFile | None, text: str | None) -> tuple[str, str]:
    """Accept either an uploaded file or pasted text. Returns (text, source)."""
    if file is not None and file.filename:
        data = await file.read(settings.max_upload_bytes + 1)
        if len(data) > settings.max_upload_bytes:
            raise BadInput(f"File is too large (max {settings.max_upload_bytes // (1024 * 1024)} MB).")
        return await run_in_threadpool(extract_text, file.filename, data), f"file: {file.filename}"
    if text and text.strip():
        return text, "pasted text"
    raise BadInput("Upload a file or paste the text.")


class ChatRequest(BaseModel):
    message: str
    chat_id: str | None = None


# ---------------------------------------------------------------------- routes
@app.get("/api/health")
def health():
    return {"status": "ok", "model": settings.gemini_model, "llm_configured": bool(settings.gemini_api_key)}


@app.get("/api/resume")
def get_resume():
    resume = assistant.get_resume()
    if not resume:
        raise NotFound("No resume uploaded yet.")
    return resume


@app.post("/api/resume")
async def upload_resume(file: UploadFile | None = File(None), text: str | None = Form(None)):
    content, source = await _read_input(file, text)
    return await run_in_threadpool(assistant.upload_resume, content, source)


@app.get("/api/jobs")
def list_jobs():
    return assistant.list_jobs()


@app.post("/api/jobs")
async def add_job(file: UploadFile | None = File(None), text: str | None = Form(None)):
    """One job description per request (the UI sends each box / file separately)."""
    content, source = await _read_input(file, text)
    return await run_in_threadpool(assistant.add_job, content, source)


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    return assistant.get_job(job_id)


@app.post("/api/jobs/{job_id}/analyse")
async def reanalyse_job(job_id: str):
    return await run_in_threadpool(assistant.reanalyse_job, job_id)


@app.delete("/api/jobs/{job_id}")
def delete_job(job_id: str):
    assistant.delete_job(job_id)
    return {"deleted": job_id}


@app.get("/api/jobs/{job_id}/raw", response_class=PlainTextResponse)
def job_raw(job_id: str):
    store.load_job(job_id)
    return store.job_raw(job_id)


@app.get("/api/index", response_class=PlainTextResponse)
def knowledge_index():
    return store.read_index()


@app.post("/api/chat")
async def chat(req: ChatRequest):
    return await run_in_threadpool(assistant.chat, req.chat_id, req.message)


@app.get("/api/chat/{chat_id}")
def get_chat(chat_id: str):
    chat_data = assistant.get_chat(chat_id)
    if not chat_data:
        raise NotFound("Chat not found.")
    return chat_data


# ---------------------------------------------------------------------- frontend (production build)
if settings.frontend_dist.is_dir():
    app.mount("/", StaticFiles(directory=settings.frontend_dist, html=True), name="frontend")
