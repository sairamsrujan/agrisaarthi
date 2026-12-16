"""The backend: one FastAPI app that runs the whole pipeline and serves the web app (frontend/dist).

Run:  python -m agrisaarthi.app            then open http://localhost:8010
      python -m agrisaarthi.app --phone    also lets phones on the same Wi-Fi open it

API
  POST /api/diagnose                photo (+ language, town) -> crop, disease, gate, heatmap, severity, advice
  GET  /api/history?language=te     past diagnoses, with the expert's reply;   GET /api/photos/<id>  the photo
  POST /api/expert                  send an uncertain diagnosis to the expert desk
  GET  /api/expert                  expert desk list; POST /api/expert/<id>/reply  agronomist's answer
  POST /api/ask                     RAG question and answer with citations
  GET  /api/report                  measured results of the model and the knowledge search
"""
import base64
import io
from contextlib import asynccontextmanager
import json
import sys
import threading

import torch
import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, Field

from . import qa, rag, store
from .advisor import LANGUAGES, disease_name, get_advice
from .config import CONFIG, ROOT, path
from .diagnose import OTHER, diagnose, trained_model
from .weather import get_weather

MAX_BYTES = 10 * 1024 * 1024
WEB = ROOT / "frontend/dist"


@asynccontextmanager
async def prepare(app):
    """On a new computer the knowledge search is built once, on the first start (about a minute)."""
    if not rag.ready():
        print("Building the knowledge base for the first time...", flush=True)
        print(f"Stored {rag.build()} chunks", flush=True)
    yield


app = FastAPI(title="AgriSaarthi", lifespan=prepare)
one_at_a_time = threading.Lock()  # Grad-CAM must not run twice at the same moment


def read_photo(upload):
    data = upload.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "photo_too_big")
    try:
        photo = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(400, "not_a_photo")
    photo.thumbnail((1024, 1024))
    return photo


def check_language(language):
    if language not in LANGUAGES:
        raise HTTPException(400, "bad_language")


def to_data_url(image):
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()


def name_of(label, language):
    return None if label == OTHER else disease_name(label, language)


@app.post("/api/diagnose")
def api_diagnose(image: UploadFile = File(), language: str = Form("en"), place: str = Form("")):
    check_language(language)
    photo = read_photo(image)
    with one_at_a_time:
        result = diagnose(photo)
    answer = {
        **{k: result[k] for k in ("label", "status", "crop", "confidence", "threshold", "healthy",
                                  "severity", "stopped_because")},
        "name": name_of(result["label"], language),
        "alternatives": [{**a, "name": name_of(a["label"], language)} for a in result["alternatives"]],
        "heatmap": to_data_url(result["heatmap"]),
        "weather": None,
        "advice": None,
    }
    if not result["stopped_because"]:      # sure enough: weather and advice
        answer["weather"] = get_weather(place.strip()[:80])
        severity = result["severity"]["level"] if result["severity"] else "not measured"
        answer["advice"] = get_advice(result["label"], language, severity, answer["weather"])
    answer["id"] = store.save_diagnosis(photo, language, {**answer, "heatmap": None})
    return answer


@app.get("/api/history")
def api_history(language: str = "en"):
    """Past diagnoses, with the disease named in the language the farmer uses now."""
    check_language(language)
    return [{**item, "name": name_of(item["label"], language)} for item in store.history()]


@app.get("/api/photos/{number}")
def api_photo(number: str):
    file = store.PHOTOS / f"{number}.jpg"
    if not number.replace("-", "").isalnum() or not file.exists():
        raise HTTPException(404, "not_found")
    return FileResponse(file)


class ExpertRequest(BaseModel):
    diagnosis_id: str = Field(max_length=40)
    note: str = Field("", max_length=500)


class ExpertReply(BaseModel):
    reply: str = Field(min_length=1, max_length=2000)


@app.post("/api/expert")
def api_expert(request: ExpertRequest):
    number = store.ask_expert(request.diagnosis_id, request.note)
    if number is None:
        raise HTTPException(404, "not_found")
    return {"number": number}


@app.get("/api/expert")
def api_expert_list(status: str | None = None):
    return store.expert_requests(status)


@app.post("/api/expert/{number}/reply")
def api_expert_reply(number: str, body: ExpertReply):
    if not store.reply(number, body.reply):
        raise HTTPException(404, "not_found")
    return {"ok": True}


class Question(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    language: str = "en"
    label: str | None = Field(None, max_length=80)


@app.post("/api/ask")
def api_ask(body: Question):
    check_language(body.language)
    try:
        return qa.answer(body.question, body.language, body.label)
    except ValueError:
        raise HTTPException(400, "bad_question")


def read_json(relative):
    file = path(relative)
    return json.loads(file.read_text()) if file.exists() else None


@app.get("/api/report")
def api_report():
    saved = torch.load(path(CONFIG["model"]["checkpoint"]), map_location="cpu", weights_only=True)
    return {
        "model": {"arch": saved.get("arch", "efficientnet_b3"), "classes": trained_model()[1],
                  "threshold": saved.get("threshold"), "temperature": saved.get("temperature"),
                  "validation": saved.get("val"), "test": saved.get("test")},
        "dataset": read_json("reports/dataset_summary.json"),
        "retrieval": read_json("reports/retrieval_metrics.json"),
        "qa": read_json("reports/qa_metrics.json"),
        "comparison": read_json("reports/comparison.json"),
    }


@app.get("/api/report/figures/{name}")
def api_figure(name: str):
    """Figures written by evaluate.py for the model the app uses."""
    file = path("reports") / path(CONFIG["model"]["checkpoint"]).stem / f"{name}.png"
    if not name.replace("_", "").isalnum() or not file.exists():
        raise HTTPException(404, "not_found")
    return FileResponse(file)


@app.get("/{page:path}")
def web_app(page: str):
    """The built React app. Unknown paths get index.html so the app's own pages work on reload."""
    if page.startswith("api/"):
        raise HTTPException(404, "not_found")
    file = (WEB / page).resolve()
    if page and file.is_file() and WEB.resolve() in file.parents:
        return FileResponse(file)
    if (WEB / "index.html").exists():
        return FileResponse(WEB / "index.html")
    raise HTTPException(503, "web app not built: run `npm run build` in frontend/")


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0" if "--phone" in sys.argv else "127.0.0.1", port=CONFIG["app"]["port"])
