"""Writes the advice (the "G" in RAG).

The LLM gets the diagnosis and the text found by rag.py, and explains it in the
farmer's language. Providers in config.yaml are tried in order. If all of them
fail, the pre-written advice is used, so the farmer always gets an answer.
"""
import os
import re

import requests
import yaml

from .config import CONFIG, path
from .rag import APP_QUESTION, search
from .weather import weather_tips

LANGUAGES = {"en": "English", "te": "Telugu", "hi": "Hindi"}
SCRIPTS = {"en": r"[A-Za-z]", "te": r"[ఀ-౿]", "hi": r"[ऀ-ॿ]"}
DOSE = re.compile(r"\d\s*(ml|g|gm|gms|kg|grams?|lit\w*|l|ppm|%|मि\.?ली|मिली|ग्राम|ग्रा|किलो|लीटर|మి\.?లీ|మిల్లీ|గ్రా|కిలో|లీటర)",
                  re.IGNORECASE)

BOOK = yaml.safe_load(path("knowledge_base/advice.yaml").read_text(encoding="utf-8"))

PROMPT = """You help Indian farmers. Write advice in simple spoken {language}, using only {language} script.

CHECKED SENTENCES (already correct, reuse their exact wording as much as you can):
{checked}

EVIDENCE (extra facts you may use):
{evidence}

DIAGNOSIS: {disease} ({name})
SEVERITY: {severity}
WEATHER: {weather}

Rules:
- Write 5 or 6 short steps, one per line, numbered 1., 2., 3.
- Use ONLY the facts above. Never add a step, product or method that is not written above.
- Start with what to do today, then prevention. If severity is severe, say it is urgent.
- If the weather says rain is likely, say not to spray now.
- Never write a chemical dose, amount or percentage. For chemicals, say to ask the local agriculture officer.
- No heading, no introduction, no closing line."""


def disease_name(label, language):
    return BOOK["diseases"][label]["name"][language]


def phrases(keys, language):
    return [BOOK["phrases"][key][language] for key in keys]


def clean_steps(text):
    """Turn the LLM's reply into a list of steps without numbers, markdown or repeats."""
    lines = [re.sub(r"^[\s\-*•]*(\d+[.)]\s*)?", "", line).replace("**", "").strip() for line in text.splitlines()]
    return list(dict.fromkeys(line for line in lines if line))  # drops empty and repeated steps


def problem_with(steps, language):
    """Check the LLM's reply. Returns the reason it is unusable, or None if it is fine."""
    text = " ".join(steps)
    letters = re.findall(r"[^\W\d_]", text)
    if not 3 <= len(steps) <= 10 or len(text) < 80:
        return "wrong length"
    if len(re.findall(SCRIPTS[language], text)) < 0.9 * len(letters):
        return "wrong language"
    if any(not re.match(SCRIPTS[language] + "|[A-Za-z]", letter) for letter in letters):
        return "mixed scripts"  # for example a Chinese word inside Telugu
    words = text.split()
    if len(set(words)) < 0.45 * len(words):
        return "repeats itself"
    if DOSE.search(text):
        return "contains a chemical dose"
    return None


def ask_llm(provider, prompt):
    key = os.getenv(provider["key"]) if provider["key"] else "local"
    if not key:
        raise RuntimeError("no API key in .env")
    reply = requests.post(
        provider["url"], timeout=CONFIG["llm"]["timeout_seconds"], headers={"Authorization": f"Bearer {key}"},
        json={"model": provider["model"], "temperature": 0, "max_tokens": 4000,
              "messages": [{"role": "user", "content": prompt}], **provider.get("extra", {})})
    if not reply.ok:
        raise RuntimeError(f"error {reply.status_code}")
    return reply.json()["choices"][0]["message"]["content"] or ""


def get_advice(label, language, severity="unknown", weather=None):
    """Return the steps, the weather tips, the guides used and who wrote the steps."""
    name = disease_name(label, "en")
    ready = phrases(BOOK["diseases"][label]["steps"], language)
    tips = weather_tips(weather)
    evidence = search(APP_QUESTION.format(name=name), label)
    result = {
        "weather_tips": phrases(tips, language),
        "sources": sorted({(e["source"], e["url"]) for e in evidence}),
        "tried": [],
    }
    prompt = PROMPT.format(
        language=LANGUAGES[language], disease=name, name=disease_name(label, language), severity=severity,
        weather=" ".join(phrases(tips, "en")) or "not known", checked="\n".join(f"- {step}" for step in ready),
        evidence="\n".join(f"- {e['text']}" for e in evidence))

    for provider in CONFIG["llm"]["providers"]:
        if language not in provider.get("languages", LANGUAGES):
            result["tried"].append(f"{provider['name']}: not used for {LANGUAGES[language]}")
            continue
        try:
            steps = clean_steps(ask_llm(provider, prompt))
            problem = problem_with(steps, language)
        except (requests.RequestException, RuntimeError, KeyError, IndexError, TypeError, ValueError) as error:
            problem = str(error) if isinstance(error, RuntimeError) else type(error).__name__
        if not problem:
            return {**result, "steps": steps, "written_by": f"{provider['name']} ({provider['model']})"}
        result["tried"].append(f"{provider['name']}: {problem}")

    return {**result, "steps": ready, "written_by": "pre-written"}
