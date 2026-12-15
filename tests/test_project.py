"""Checks every part of the pipeline.   Run:  pytest -q"""
import csv
import io
from collections import defaultdict

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from agrisaarthi import advisor, app as web, rag, weather
from agrisaarthi.config import CONFIG, path
from agrisaarthi.diagnose import check_confidence, estimate_severity

client = TestClient(web.app)
GOOD_TELUGU = ("1. తెగులు సోకిన ఆకులను తీసి పొలానికి దూరంగా నాశనం చేయండి.\n2. మొక్క మొదట్లో నీరు పెట్టండి.\n"
               "3. మొక్కల మధ్య ఖాళీ ఉంచండి.\n4. రసాయన మందు కోసం వ్యవసాయ అధికారిని అడగండి.")


@pytest.fixture(autouse=True)
def no_real_calls(monkeypatch):
    """Tests never use the internet, the API keys or a local LLM."""
    def offline(*args, **kwargs):
        raise web.HTTPException(599, "test tried to use the internet")
    monkeypatch.setattr(advisor, "ask_llm", lambda provider, prompt: (_ for _ in ()).throw(RuntimeError("offline")))
    monkeypatch.setattr(weather.requests, "get", offline)


def photo_of(label):
    with open(path(CONFIG["data"]["splits"])) as f:
        row = next(r for r in csv.DictReader(f) if r["label"] == label and r["split"] == "test")
    return (path(CONFIG["data"]["images"]) / row["file"]).read_bytes()


def send(photo, crop="tomato", language="en", **more):
    return client.post("/api/diagnose", files={"image": ("leaf.jpg", photo)},
                       data={"crop": crop, "language": language, **more})


# ---- data ----

def test_one_leaf_is_never_in_two_splits():
    splits = defaultdict(set)
    with open(path(CONFIG["data"]["splits"])) as f:
        for row in csv.DictReader(f):
            splits[row["group"]].add(row["split"])
    assert all(len(s) == 1 for s in splits.values())


def test_no_field_photo_is_in_both_practice_and_test():
    with open(path(CONFIG["field"]["splits"])) as f:
        rows = list(csv.DictReader(f))
    practice = {r["file"] for r in rows if r["split"] == "train"}
    assert practice and not practice & {r["file"] for r in rows if r["split"] == "test"}


# ---- confidence gate ----

@pytest.mark.parametrize("confidence, crop, expected", [
    (0.95, "tomato", None), (0.70, "tomato", None), (0.6999, "tomato", "low_confidence"),
    (0.95, "potato", "crop_mismatch"), (0.30, "potato", "low_confidence")])
def test_gate(confidence, crop, expected):
    assert check_confidence("Tomato___Early_blight", confidence, crop) == expected


# ---- severity ----

def test_severity_on_painted_leaf():
    leaf = np.full((300, 300, 3), 128, np.uint8)  # grey background
    leaf[50:250, 50:250] = (40, 140, 40)          # green leaf
    leaf[50:250, 50:100] = (130, 80, 30)          # a quarter of it is brown
    assert estimate_severity(Image.fromarray(leaf)) == {"percent": 25, "level": "moderate"}
    assert estimate_severity(Image.new("RGB", (300, 300), "grey")) is None


# ---- knowledge search ----

def test_every_disease_has_advice_in_three_languages():
    for label, disease in advisor.BOOK["diseases"].items():
        for language in advisor.LANGUAGES:
            assert disease["name"][language] and all(advisor.phrases(disease["steps"], language))
            assert not advisor.problem_with(advisor.phrases(disease["steps"], language), language)
        assert rag.search("what should I do", label), label


def test_search_never_mixes_diseases():
    found = rag.search("whitefly virus sticky traps", "Potato___Late_blight")
    assert {r["label"] for r in found} == {"Potato___Late_blight"}


def test_search_finds_the_right_disease():
    assert rag.search("webbing and tiny pests under tomato leaf")[0]["label"].startswith("Tomato___Spider_mites")


def test_search_quality_has_not_dropped():
    """Measured 2026-12-15: 77% right first, 100% in the top 5, all 45 needed sections."""
    results = rag.measure()
    assert results["right_disease_first"] >= 0.75 and results["mean_reciprocal_rank"] >= 0.8
    assert results["app_search_needed_sections_found"] == 1.0


def test_state_guide_is_shown_as_its_own_source():
    found = rag.search("seed tubers, ground creepers and resistant varieties", "Potato___Late_blight")
    state = [r for r in found if r["section"] == "State guide (Tamil Nadu)"]
    assert state and "Tamil Nadu" in state[0]["source"] and state[0]["url"].endswith("HORTICULTURE.pdf")
    assert "Source:" not in state[0]["text"]
    for label in ("Potato___Late_blight", "Potato___Early_blight", "Tomato___Tomato_Yellow_Leaf_Curl_Virus"):
        found = rag.search(rag.APP_QUESTION.format(name=label), label)  # what the app retrieves
        assert "State guide (Tamil Nadu)" in {r["section"] for r in found}, label


# ---- LLM checks and fallback ----

@pytest.mark.parametrize("reply, language, problem", [
    (GOOD_TELUGU, "te", None),
    (GOOD_TELUGU, "hi", "wrong language"),
    (GOOD_TELUGU + "\n5. 400 గ్రా మందు కలపండి.", "te", "contains a chemical dose"),
    ("1. " + "నింపిన పత్రాలన్ని నింపండి " * 5 + "\n2. నింపిన పత్రాలన్ని\n3. పత్రాలన్ని నింపండి", "te", "repeats itself"),
    ("ok", "en", "wrong length"),
    (GOOD_TELUGU.replace("నీరు", "现在的 నీరు"), "te", "mixed scripts"),
    (GOOD_TELUGU.replace("నీరు", "पानी"), "te", "mixed scripts")])
def test_bad_llm_replies_are_rejected(reply, language, problem):
    assert advisor.problem_with(advisor.clean_steps(reply), language) == problem


def test_next_provider_is_used_when_one_fails(monkeypatch):
    def fake(provider, prompt):
        if provider["name"] in ("Google AI Studio", "OpenRouter"):
            raise RuntimeError("error 429")
        return GOOD_TELUGU
    monkeypatch.setattr(advisor, "ask_llm", fake)
    result = advisor.get_advice("Tomato___Early_blight", "te")  # NVIDIA is not used for Telugu, so local is next
    assert result["written_by"].startswith("Local")
    assert result["tried"] == ["Google AI Studio: error 429", "OpenRouter: error 429", "NVIDIA: not used for Telugu"]


def test_model_is_skipped_for_untested_language(monkeypatch):
    used = []
    monkeypatch.setattr(advisor, "ask_llm", lambda provider, prompt: used.append(provider["name"]) or GOOD_TELUGU)
    monkeypatch.setitem(CONFIG["llm"], "providers", [{"name": "A", "model": "a", "languages": ["hi", "en"]},
                                                         {"name": "B", "model": "b"}])
    result = advisor.get_advice("Tomato___Early_blight", "te")
    assert used == ["B"] and result["tried"] == ["A: not used for Telugu"]


def test_ready_advice_when_everything_fails():
    result = advisor.get_advice("Tomato___Early_blight", "hi")
    assert result["written_by"] == "pre-written" and len(result["tried"]) == len(CONFIG["llm"]["providers"]) and len(result["steps"]) >= 3


def test_only_free_models_are_used():
    """OpenRouter charges for models without ":free" when the account has credit."""
    for provider in CONFIG["llm"]["providers"]:
        if provider["name"] == "OpenRouter":
            assert provider["model"].endswith(":free"), provider["model"]


def test_weather_rules():
    assert weather.weather_tips(None) == []
    assert weather.weather_tips({"rain_mm": 12, "humidity": 90}) == ["rain_soon", "humid"]
    assert weather.weather_tips({"rain_mm": 0, "humidity": 40}) == ["no_rain"]


# ---- the whole app ----

def test_full_diagnosis():
    reply = send(photo_of("Potato___Early_blight"), "potato", "te").json()
    assert reply["label"] == "Potato___Early_blight" and reply["confidence"] >= 0.7
    assert reply["advice"]["steps"] and reply["advice"]["sources"] and reply["heatmap"].startswith("data:image/jpeg")


def test_wrong_crop_gets_no_advice():
    reply = send(photo_of("Potato___Early_blight"), "tomato").json()
    assert reply["stopped_because"] and reply["advice"] is None


def test_bad_uploads():
    assert send(b"this is not a photo").json()["detail"] == "not_a_photo"
    assert send(b"0" * (10 * 1024 * 1024 + 5)).json()["detail"] == "photo_too_big"
    buffer = io.BytesIO()
    Image.new("RGB", (64, 64), "green").save(buffer, "PNG")
    assert send(buffer.getvalue(), crop="mango").status_code == 400


def test_expert_request_is_saved(monkeypatch, tmp_path):
    monkeypatch.setattr(web, "path", lambda name: tmp_path / name)
    reply = client.post("/api/expert", files={"image": ("leaf.jpg", photo_of("Tomato___healthy"))},
                        data={"crop": "tomato", "label": "Tomato___healthy", "confidence": 0.5})
    folder = tmp_path / "data/expert_requests" / reply.json()["number"]
    assert (folder / "photo.jpg").exists() and (folder / "details.json").exists()
