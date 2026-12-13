"""Step 5: the backend. It serves the web page and runs the whole pipeline.

Run:  python -m agrisaarthi.app            then open http://localhost:8010
      python -m agrisaarthi.app --phone    also lets phones on the same Wi-Fi open it
"""
import base64
import io
import json
import sys
import threading
import uuid
from datetime import datetime

import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from PIL import Image, ImageOps, UnidentifiedImageError

from .advisor import LANGUAGES, disease_name, get_advice
from .config import CONFIG, ROOT, path
from .diagnose import CROPS, diagnose
from .weather import get_weather

MAX_BYTES = 10 * 1024 * 1024
app = FastAPI(title="AgriSaarthi")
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


def check_choices(crop, language):
    if crop not in CROPS or language not in LANGUAGES:
        raise HTTPException(400, "bad_choice")


def to_data_url(image):
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=85)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()


@app.get("/")
def home():
    return FileResponse(ROOT / "agrisaarthi/static/index.html")


@app.post("/api/diagnose")
def api_diagnose(image: UploadFile = File(), crop: str = Form(), language: str = Form("en"), place: str = Form("")):
    check_choices(crop, language)
    photo = read_photo(image)
    with one_at_a_time:
        result = diagnose(photo, crop)
    answer = {
        "label": result["label"],
        "name": disease_name(result["label"], language),
        "confidence": result["confidence"],
        "threshold": CONFIG["gate"]["threshold"],
        "healthy": result["healthy"],
        "severity": result["severity"],
        "heatmap": to_data_url(result["heatmap"]),
        "stopped_because": result["stopped_because"],
        "weather": None,
        "advice": None,
    }
    if result["stopped_because"]:  # not sure enough: no advice, suggest an expert
        return answer

    answer["weather"] = get_weather(place.strip()[:80])
    severity = result["severity"]["level"] if result["severity"] else "not measured"
    answer["advice"] = get_advice(result["label"], language, severity, answer["weather"])
    return answer


@app.post("/api/expert")
def api_expert(image: UploadFile = File(), crop: str = Form(), language: str = Form("en"),
               label: str = Form("", max_length=100), confidence: float = Form(0)):
    """Save an uncertain photo on this computer, so an agronomist can look at it."""
    check_choices(crop, language)
    photo = read_photo(image)
    number = datetime.now().strftime("%y%m%d") + "-" + uuid.uuid4().hex[:5].upper()
    folder = path("data/expert_requests") / number
    folder.mkdir(parents=True)
    photo.save(folder / "photo.jpg", quality=92)
    (folder / "details.json").write_text(json.dumps({
        "number": number, "time": datetime.now().isoformat(timespec="seconds"), "crop": crop,
        "language": language, "model_guess": label, "confidence": confidence}, indent=2))
    return {"number": number}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0" if "--phone" in sys.argv else "127.0.0.1", port=CONFIG["app"]["port"])
