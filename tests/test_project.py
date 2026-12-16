"""Checks every part of the pipeline.   Run:  pytest -q"""
import csv
import io
from collections import defaultdict

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from agrisaarthi import advisor, app as web, diagnose as web_diagnose, rag, store, weather
from agrisaarthi.config import CONFIG, path
from agrisaarthi.datasets import assign_splits, trim_black_bars, unseen_crop
from agrisaarthi.diagnose import check_confidence, estimate_severity
from agrisaarthi.model import ARCHS, build_model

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


def send(photo, language="en", **more):
    return client.post("/api/diagnose", files={"image": ("leaf.jpg", photo)},
                       data={"language": language, **more})


# ---- data ----

def test_one_leaf_is_never_in_two_splits():
    splits = defaultdict(set)
    with open(path(CONFIG["data"]["splits"])) as f:
        for row in csv.DictReader(f):
            splits[row["group"]].add(row["split"])
    assert all(len(s) == 1 for s in splits.values())


def test_unseen_crops_are_found_in_every_source():
    assert unseen_crop("plantdoc/Soyabean_leaf__abc.jpg")
    assert unseen_crop("plantwild/zucchini_yellow_mosaic_virus__12.jpg")
    assert unseen_crop("plantvillage/Orange___Haunglongbing__Citrus_greening___x.jpg")
    assert not unseen_crop("plantvillage/Tomato___healthy__x.jpg")
    assert not unseen_crop("plantwild/tomato_leaf__orange_light.jpg")  # only the class part of the name counts


def test_unseen_crops_are_reported_per_crop_and_photo_type():
    from agrisaarthi.evaluate import unseen_by_crop
    test = [{"file": "plantvillage/Soybean___healthy__a.jpg", "domain": "lab"},
            {"file": "plantdoc/Soyabean_leaf__b.jpg", "domain": "field"},          # another spelling, same crop
            {"file": "plantwild/citrus_canker__c.jpg", "domain": "field"},
            {"file": "plantvillage/Orange___Haunglongbing__d.jpg", "domain": "lab"}]  # orange counts as citrus
    refused = lambda idx: np.array([i % 2 == 0 for i in idx])  # noqa: E731  photos 0 and 2 refused
    assert unseen_by_crop(test, [0, 1, 2, 3], refused) == {
        "citrus (field)": {"photos": 1, "refused_share": 1.0}, "citrus (lab)": {"photos": 1, "refused_share": 0.0},
        "soybean (field)": {"photos": 1, "refused_share": 0.0}, "soybean (lab)": {"photos": 1, "refused_share": 1.0}}


def test_black_bars_are_trimmed_and_normal_photos_are_not():
    padded = Image.new("RGB", (400, 400), (0, 0, 0))
    padded.paste(Image.new("RGB", (400, 250), (70, 140, 60)), (0, 75))
    assert trim_black_bars(padded).size == (400, 250)
    normal = Image.new("RGB", (400, 300), (70, 140, 60))
    assert trim_black_bars(normal).size == (400, 300)


def test_adding_a_dataset_does_not_move_other_photos():
    def rows_of(groups):
        return [{"file": f"{g}.jpg", "source": "x", "domain": "field", "label": "Tomato___healthy", "group": g, "split": ""}
                for g in groups]
    before = rows_of([f"a{i}" for i in range(200)])
    after = before + rows_of([f"b{i}" for i in range(300)])
    split_of = lambda rows: {r["group"]: r["split"] for r in assign_splits(rows, [[i] for i in range(len(rows))])[0]}  # noqa: E731
    old, new = split_of(before), split_of(after)
    assert all(new[g] == s for g, s in old.items())
    assert {"train", "val", "test"} == set(old.values())


def test_multi_source_dataset_has_no_leaks():
    """Photos of one leaf or near-copies share a group and one split; crops kept out are never trained on."""
    manifest = path(CONFIG["dataset"]["manifest"])
    if not manifest.exists():
        pytest.skip("build it first: python -m agrisaarthi.datasets")
    with open(manifest) as f:
        rows = list(csv.DictReader(f))
    splits = defaultdict(set)
    for r in rows:
        splits[r["group"]].add(r["split"])
    assert all(len(s) == 1 for s in splits.values())
    assert not [r["file"] for r in rows if r["split"] in ("train", "val") and unseen_crop(r["file"])]
    assert {"train", "val", "test"} <= {r["split"] for r in rows if r["source"] == "plantwild"}  # the authors' split
    assert {r["split"] for r in rows if r["source"] == "peru"} == {"heldout"}  # never trained on


# ---- confidence gate ----

@pytest.mark.parametrize("label, confidence, expected", [
    ("Tomato___Early_blight", 0.95, None), ("Tomato___Early_blight", 0.70, None),
    ("Tomato___Early_blight", 0.6999, "low_confidence"), ("Other___not_supported", 0.99, "not_supported")])
def test_gate(label, confidence, expected):
    assert check_confidence(label, confidence, 0.70) == expected


# ---- heatmap ----

@pytest.mark.parametrize("arch", list(ARCHS))
def test_heatmap_works_for_every_model(arch, monkeypatch):
    model = build_model(16, pretrained=False, arch=arch).eval()
    classes = [f"class {i}" for i in range(16)]
    monkeypatch.setattr(web_diagnose, "trained_model", lambda: (model, classes, {"size": ARCHS[arch]["size"]}))
    names, chances, heatmap = web_diagnose.predict_with_heatmap(Image.new("RGB", (400, 300), (60, 140, 50)))
    assert names == classes and abs(chances.sum() - 1) < 1e-4
    assert heatmap.ndim == 2 and heatmap.shape[0] == heatmap.shape[1] >= 7 and 0 <= heatmap.min() <= heatmap.max() <= 1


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

@pytest.fixture
def temp_store(monkeypatch, tmp_path):
    """Diagnoses and expert requests go to a throw-away database during tests."""
    monkeypatch.setattr(store, "path", lambda name: tmp_path / name)
    monkeypatch.setattr(store, "PHOTOS", tmp_path / "photos")


def test_full_diagnosis_without_choosing_a_crop(temp_store):
    reply = send(photo_of("Potato___Early_blight"), "te").json()
    assert reply["label"] == "Potato___Early_blight" and reply["crop"] == "potato" and reply["status"] == "ok"
    assert reply["advice"]["steps"] and reply["advice"]["sources"] and reply["heatmap"].startswith("data:image/jpeg")
    assert reply["id"] and store.get_diagnosis(reply["id"])["label"] == "Potato___Early_blight"


def test_uncertain_diagnosis_gets_no_advice(temp_store, monkeypatch):
    monkeypatch.setattr(web_diagnose, "threshold", lambda: 1.01)   # nothing is sure enough
    reply = send(photo_of("Tomato___healthy")).json()
    assert reply["status"] == "UNCERTAIN__needs_review" and reply["advice"] is None


def test_bad_uploads(temp_store):
    assert send(b"this is not a photo").json()["detail"] == "not_a_photo"
    assert send(b"0" * (10 * 1024 * 1024 + 5)).json()["detail"] == "photo_too_big"
    buffer = io.BytesIO()
    Image.new("RGB", (64, 64), "green").save(buffer, "PNG")
    assert send(buffer.getvalue(), language="fr").status_code == 400


def test_history_and_expert_desk(temp_store):
    diagnosis = send(photo_of("Tomato___healthy")).json()
    assert client.get("/api/history").json()[0]["id"] == diagnosis["id"]
    assert client.get(f"/api/photos/{diagnosis['id']}").status_code == 200
    number = client.post("/api/expert", json={"diagnosis_id": diagnosis["id"], "note": "spots on lower leaves"}).json()["number"]
    assert client.get("/api/expert", params={"status": "waiting"}).json()[0]["id"] == number
    assert client.post(f"/api/expert/{number}/reply", json={"reply": "Looks healthy."}).json() == {"ok": True}
    assert client.get("/api/expert").json()[0]["reply"] == "Looks healthy."
    item = client.get("/api/history", params={"language": "te"}).json()[0]
    assert item["expert_reply"] == "Looks healthy." and item["name"] == advisor.disease_name("Tomato___healthy", "te")
    assert client.post("/api/expert", json={"diagnosis_id": "nope"}).status_code == 404
