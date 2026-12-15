"""Checks the question-and-answer section (agrisaarthi/qa.py).   Run:  pytest -q tests/test_qa.py

No test uses the internet or the API keys: every LLM call is replaced by a fake one.
"""
import pytest

from agrisaarthi import advisor, qa, rag
from agrisaarthi.config import CONFIG

NURSERY = "How do I raise strong tomato seedlings in the nursery without them rotting?"
GOOD_ENGLISH = ("1. Raise tomato seedlings on raised beds so that water drains well [1].\n"
                "2. Do not water too much, because it causes damping off [1].\n"
                "3. Raise the nursery under insect-proof net to keep whiteflies away [2].")
GOOD_TELUGU = ("1. తెగులు సోకిన నారును తీసి పొలానికి దూరంగా నాశనం చేయండి [1].\n2. నారుమడిలో ఎక్కువ నీరు పెట్టకండి [1].\n"
               "3. నారుమడిని వల కింద పెంచండి [2].\n4. రసాయన మందు కోసం వ్యవసాయ అధికారిని అడగండి [1].")


def offline(provider, prompt):
    raise RuntimeError("offline")


@pytest.fixture(autouse=True)
def no_real_calls(monkeypatch):
    """Tests never use the internet, the API keys or a local LLM."""
    monkeypatch.setattr(advisor, "ask_llm", offline)


def fake_llm(monkeypatch, translation, reply):
    """A fake LLM: translates to `translation` and answers with `reply`. Returns the list of prompts it got."""
    prompts = []

    def fake(provider, prompt):
        prompts.append(prompt)
        return translation if prompt.startswith("Translate") else reply
    monkeypatch.setattr(advisor, "ask_llm", fake)
    return prompts


# ---- answers ----

def test_english_answer_has_citations(monkeypatch):
    prompts = fake_llm(monkeypatch, "", GOOD_ENGLISH)
    result = qa.answer(NURSERY, "en")
    assert not result["refused"] and result["written_by"].startswith("Google AI Studio")
    assert result["answer"].splitlines()[0] == "Raise tomato seedlings on raised beds so that water drains well [1]."
    assert [c["n"] for c in result["citations"]] == [1, 2]
    for c in result["citations"]:
        assert c["title"] and c["section"] and c["source"] and c["url"].startswith("http")
    assert len(prompts) == 1 and "[1] " in prompts[0] and "ONLY the evidence" in prompts[0]  # no translation for English


def test_telugu_question_is_translated_for_the_search(monkeypatch):
    prompts = fake_llm(monkeypatch, "How do I raise a healthy tomato nursery?", GOOD_TELUGU)
    result = qa.answer("టమాటా నారుమడిని ఎలా పెంచాలి?", "te")
    assert result["searched_for"] == "How do I raise a healthy tomato nursery?"
    assert not result["refused"] and "నారుమడి" in result["answer"]
    assert prompts[0].startswith("Translate") and "Telugu" in prompts[1]
    assert rag.search(result["searched_for"], top_k=1)[0]["label"] == "General___Tomato"


def test_hindi_answer(monkeypatch):
    hindi = ("1. नर्सरी को ऊंची क्यारियों में उगाएं ताकि पानी निकल जाए [1].\n2. ज़्यादा पानी न दें, इससे पौध सड़ जाती है [1].\n"
             "3. सफेद मक्खी से बचाने के लिए नर्सरी को जाली के नीचे उगाएं [2].")
    fake_llm(monkeypatch, "How do I raise tomato seedlings in the nursery?", hindi)
    result = qa.answer("टमाटर की नर्सरी कैसे तैयार करें?", "hi")
    assert not result["refused"] and result["answer"].startswith("नर्सरी") and result["citations"]


def test_rice_question_is_refused_without_asking_the_ai(monkeypatch):
    prompts = fake_llm(monkeypatch, "Brown planthopper is killing my rice crop, what should I do?", GOOD_TELUGU)
    result = qa.answer("నా వరి పంటను దోమ పోటు నాశనం చేస్తోంది", "te")
    assert result["refused"] and result["citations"] == []
    assert result["answer"] == advisor.BOOK["phrases"]["qa_not_found"]["te"] and "1800-180-1551" in result["answer"]
    assert result["written_by"].startswith("knowledge search")
    assert len(prompts) == 1  # only the translation, the answer prompt was never sent


@pytest.mark.parametrize("language", ["en", "te", "hi"])
def test_refusal_is_in_the_farmers_language(language):
    result = qa.answer("When is the right time to sow wheat in Punjab?", language)  # translation fails, so original text
    assert result["refused"] and result["answer"] == advisor.BOOK["phrases"]["qa_not_found"][language]


def test_ai_can_say_the_evidence_does_not_answer(monkeypatch):
    fake_llm(monkeypatch, "", "NO_ANSWER")
    result = qa.answer("How do I raise tomato seedlings in a cold winter nursery?", "en")
    assert result["refused"] and result["written_by"].endswith("the evidence does not answer it")


def test_bad_answers_are_rejected_and_the_next_ai_is_used(monkeypatch):
    replies = {
        "Google AI Studio": GOOD_ENGLISH.replace("[2].", "[2].\n4. Mix 400 g of powder in the nursery [1]."),
        "OpenRouter": GOOD_ENGLISH.replace("[2]", "[9]"),
        "NVIDIA": GOOD_ENGLISH.replace(" [1]", "").replace(" [2]", ""),
        "Local (Ollama)": GOOD_ENGLISH,
    }
    monkeypatch.setattr(advisor, "ask_llm", lambda provider, prompt: replies[provider["name"]])
    result = qa.answer(NURSERY, "en")
    assert result["written_by"].startswith("Local")
    assert result["tried"] == ["Google AI Studio: contains a chemical dose",
                               "OpenRouter: cites evidence that does not exist", "NVIDIA: no citations"]


def test_wrong_language_answer_is_rejected(monkeypatch):
    fake_llm(monkeypatch, "How do I raise a tomato nursery?", GOOD_ENGLISH)  # English reply to a Hindi question
    result = qa.answer("टमाटर की नर्सरी कैसे तैयार करें?", "hi")
    assert "Google AI Studio: wrong language" in result["tried"]


def test_guide_text_is_shown_when_no_ai_works():
    result = qa.answer(NURSERY, "te")
    assert not result["refused"] and result["written_by"].startswith("knowledge base text")
    assert result["answer"].startswith(advisor.BOOK["phrases"]["qa_no_ai"]["te"])
    assert [c["n"] for c in result["citations"]] == [1]
    assert any(line.startswith("translation, Google AI Studio") for line in result["tried"])
    assert len(result["tried"]) == 2 * len(CONFIG["llm"]["providers"])  # translation and answer both tried every AI


def test_label_limits_the_search(monkeypatch):
    fake_llm(monkeypatch, "", GOOD_ENGLISH)
    result = qa.answer("How do I stop blight spreading in my potato field?", "en", label="Potato___Late_blight")
    assert {c["title"] for c in result["citations"]} == {"Potato late blight"}


def test_citations_are_tidied():
    assert qa.tidy("Use healthy seed [1, 3].") == "Use healthy seed [1] [3]."
    assert qa.tidy("Use healthy seed [1], [3].") == "Use healthy seed [1] [3]."


def test_sources_are_numbered_in_the_order_they_are_used():
    assert qa.renumber("Treat seed [3].\nUse raised beds [2] [3].") == ("Treat seed [1].\nUse raised beds [2] [1].", [3, 2])


def test_unknown_language_is_an_error():
    with pytest.raises(ValueError):
        qa.answer("hello", "fr")


# ---- knowledge base ----

def test_general_files_have_sources_and_no_doses():
    chunks = list(rag.read_chunks())
    general = [c for c in chunks if c["meta"]["label"].startswith("General___")]
    assert {c["meta"]["label"] for c in general} == {"General___Tomato", "General___Potato", "General___Pepper,_bell"}
    for chunk in general:
        assert "page" in chunk["meta"]["source"] and chunk["meta"]["url"].startswith("https://")
        assert "Source:" not in chunk["text"]
    assert not [c["id"] for c in chunks if advisor.DOSE.search(c["text"])]


def test_disease_advice_never_gets_general_chunks():
    for label in advisor.BOOK["diseases"]:
        found = rag.search(rag.APP_QUESTION.format(name=label), label)
        assert {r["label"] for r in found} == {label}


# ---- measuring ----

def test_grounding_rule():
    chunks = [{"text": "Tomato crop care - Nursery care: Raise seedlings on raised beds so water drains well."},
              {"text": "Tomato crop care - Whitefly: Grow maize or sorghum as a barrier around the field."}]
    assert qa.grounded_share("Raise seedlings on raised beds so water drains [1].\n"
                             "Grow maize as a barrier around the field [2].", chunks) == 1.0
    assert qa.grounded_share("Spray copper fungicide every week on the leaves [1].\n"
                             "Grow maize as a barrier around the field [2].", chunks) == 0.5
    assert qa.grounded_share("Grow maize in 12 rows [2].", chunks) == 0.0  # the number is not in the evidence
    assert qa.grounded_share("Grow maize as a barrier around the field.", chunks) == 0.0  # no citation


def test_threshold_is_the_middle_of_the_gap():
    scores = [(0.70, True), (0.60, True), (0.40, False), (0.30, False)]
    threshold, accuracy = qa.best_threshold(scores)  # every value from 0.41 to 0.60 separates them perfectly
    assert accuracy == 1.0 and 0.49 <= threshold <= 0.51


def test_refusal_quality_has_not_dropped():
    """Measured 2026-12-15 on 67 questions: all 17 unanswerable refused, 2 of 50 answerable wrongly refused."""
    results = qa.measure(answers=0)
    assert results["unanswerable"] >= 10 and results["questions"] >= 60
    assert results["unanswerable_refused_by_search"] >= 0.9
    assert results["answerable_wrongly_refused_by_search"] <= 0.1
