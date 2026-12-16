"""Questions and answers for farmers (RAG question answering).

A farmer types a question in Telugu, Hindi or English.
  1. If it is not English, the LLM translates it to English, because the search model knows English.
  2. The knowledge base is searched (rag.py).
  3. If even the best chunk is not close enough (score below qa.min_score), we politely refuse.
  4. Otherwise the LLM answers in the farmer's language, using ONLY the chunks found,
     and cites them as [1], [2]. The same checks as for the advice are used
     (right script, no mixed scripts, no doses, no repeats), plus a check of the citations.
     The LLM may also say NO_ANSWER when the chunks do not answer the question.

Ask one question:   python -m agrisaarthi.qa "How do I raise a tomato nursery?" [en|te|hi]
Measure it:         python -m agrisaarthi.qa test [number of real LLM answers, default 12]
"""
import json
import re
import time

import requests
import yaml

from . import advisor, rag
from .config import CONFIG, path

Q = CONFIG["qa"]
ERRORS = (requests.RequestException, RuntimeError, KeyError, IndexError, TypeError, ValueError)

TRANSLATE = """Translate this question from an Indian farmer from {language} to English.
Reply with only the English question, nothing else.

{question}"""

PROMPT = """You answer questions from Indian farmers about tomato, potato and capsicum.
Answer in simple spoken {language}, using only {language} script.

QUESTION: {question}

EVIDENCE (numbered extracts from Indian government farming guides):
{evidence}

Rules:
- Use ONLY the evidence above. Never add a fact, product or method that is not written there.
- If the evidence does not answer the question, reply with only the word NO_ANSWER.
- Write 3 to 5 short sentences, one per line.
- End every line with the number of the evidence it comes from, like [1] or [2].
- Never write a chemical dose, amount or percentage. For chemicals, say to ask the local agriculture officer.
- No heading, no introduction, no closing line."""


def phrase(key, language):
    return advisor.BOOK["phrases"][key][language]


def ask_chain(prompt, language, check):
    """Try the LLMs in config.yaml order, like advisor.get_advice.

    Returns (reply, who wrote it, what was tried). Reply is None if every LLM failed or gave a bad reply.
    """
    tried = []
    for provider in CONFIG["llm"]["providers"]:
        if language not in provider.get("languages", advisor.LANGUAGES):
            tried.append(f"{provider['name']}: not used for {advisor.LANGUAGES[language]}")
            continue
        try:
            reply = advisor.ask_llm(provider, prompt).strip()
            problem = check(reply)
        except ERRORS as error:
            problem = str(error) if isinstance(error, RuntimeError) else type(error).__name__
        if not problem:
            return reply, f"{provider['name']} ({provider['model']})", tried
        tried.append(f"{provider['name']}: {problem}")
    return None, None, tried


def translation_problem(reply):
    letters = re.findall(r"[^\W\d_]", reply)
    if not letters or len(reply) > 400:
        return "bad translation"
    if len(re.findall(r"[A-Za-z]", reply)) < 0.9 * len(letters):
        return "translation is not English"
    return None


def to_english(question, language):
    """Returns the English question and what was tried. Falls back to the original words."""
    if language == "en":
        return question, []
    english, _, tried = ask_chain(TRANSLATE.format(language=advisor.LANGUAGES[language], question=question),
                                  language, translation_problem)
    return english or question, [f"translation, {line}" for line in tried]


def tidy(reply):
    """Write citations one by one: "[1, 2]" and "[1], [2]" become "[1] [2]"."""
    reply = re.sub(r"\[([\d,\s]+)\]", lambda m: " ".join(f"[{n}]" for n in re.findall(r"\d+", m[1])), reply)
    return re.sub(r"\]\s*,\s*\[", "] [", reply)


def renumber(reply):
    """The farmer sees sources 1, 2, 3 in the order they are first used, not the search's numbers.
    Returns the new text and the search numbers in their new order."""
    used = list(dict.fromkeys(int(n) for n in re.findall(r"\[(\d+)\]", reply)))
    new = {old: i for i, old in enumerate(used, 1)}
    return re.sub(r"\[(\d+)\]", lambda m: f"[{new[int(m[1])]}]", reply), used


def answer_problem(reply, language, chunks):
    """Check an LLM answer. Returns the reason it is unusable, or None if it is fine."""
    cited = {int(n) for n in re.findall(r"\[(\d+)\]", reply)}
    if not cited:
        return "no citations"
    if not cited <= set(range(1, len(chunks) + 1)):
        return "cites evidence that does not exist"
    lines = advisor.clean_steps(re.sub(r"\s*\[\d+\]", "", reply))  # citations are not words, check the rest
    return advisor.problem_with(lines, language)


def citation(n, chunk):
    title = chunk.get("title") or chunk["text"].split(" - ")[0]  # a database built before titles were stored
    return {"n": n, "title": title, "section": chunk["section"], "source": chunk["source"], "url": chunk["url"],
            "label": chunk["label"], "text": chunk["text"]}  # the guide's own words that the answer used


def answer(question: str, language: str = "en", label: str | None = None) -> dict:
    """Answer a farmer's question from the knowledge base, in the farmer's language, with citations."""
    if language not in advisor.LANGUAGES:
        raise ValueError(f"language must be one of {list(advisor.LANGUAGES)}")
    english, tried = to_english(question.strip(), language)
    chunks = rag.search(english, label, top_k=Q["top_k"]) if english else []
    result = {"answer": phrase("qa_not_found", language), "citations": [], "refused": True,
              "written_by": "", "tried": tried, "searched_for": english}

    best = chunks[0]["score"] if chunks else 0
    if best < Q["min_score"]:
        return {**result, "written_by": f"knowledge search (best score {best} is below {Q['min_score']})"}

    evidence = "\n\n".join(f"[{n}] {chunk['text']}" for n, chunk in enumerate(chunks, 1))
    asked = question if language == "en" else f"{question}\n(in English: {english})"
    prompt = PROMPT.format(language=advisor.LANGUAGES[language], question=asked, evidence=evidence)

    def check(reply):
        return None if "NO_ANSWER" in reply else answer_problem(tidy(reply), language, chunks)

    reply, who, llm_tried = ask_chain(prompt, language, check)
    result["tried"] += llm_tried
    if reply and "NO_ANSWER" in reply:
        return {**result, "written_by": f"{who}: the evidence does not answer it"}
    if reply:
        reply, used = renumber(tidy(reply))
        lines = advisor.clean_steps(reply)
        return {**result, "answer": "\n".join(lines), "refused": False, "written_by": who,
                "citations": [citation(n, chunks[old - 1]) for n, old in enumerate(used, 1)]}

    # No LLM worked: show the best chunk itself (in English), so the farmer still gets the guide's words.
    text = chunks[0]["text"].split(": ", 1)[-1]
    return {**result, "answer": f"{phrase('qa_no_ai', language)}\n{text} [1]", "refused": False,
            "written_by": "knowledge base text (no AI available)", "citations": [citation(1, chunks[0])]}


# ---- measuring ----

STOP_WORDS = set("""about after also and are because been before being but can could does each every for from
has have here how into its just keep more most much must not only other over same should some such than that the
their them then there these they this those through use used very was what when where which while who will with
your you like""".split())


def grounded_share(answer_text, chunks):
    """Simple rule for grounding (English answers): a line is grounded when it cites a chunk, at least 60% of its
    important words appear in the chunks it cites, and every number in it appears there too.
    Words are compared by their first 5 letters, so "watering" matches "water"."""
    lines = [line for line in answer_text.splitlines() if line.strip()]
    good = 0
    for line in lines:
        cited = " ".join(chunks[int(n) - 1]["text"].lower() for n in re.findall(r"\[(\d+)\]", line)
                         if 0 < int(n) <= len(chunks))
        plain = re.sub(r"\[\d+\]", "", line).lower()
        words = [w for w in re.findall(r"[a-z]+", plain) if len(w) > 3 and w not in STOP_WORDS]
        found = sum(w[:5] in cited for w in words)
        numbers_ok = all(number in cited for number in re.findall(r"\d+", plain))
        good += bool(cited) and numbers_ok and found >= 0.6 * len(words)
    return round(good / len(lines), 3) if lines else 0.0


def best_threshold(scores):
    """Choose the refusal threshold from data: the score that best separates answerable from unanswerable
    questions. "Best" = highest balanced accuracy, the average of (share of answerable questions let through)
    and (share of unanswerable questions refused), so the 15 refusals count as much as the 47 answers.
    If several thresholds are equally good, take the middle one, to keep a safety margin on both sides."""
    ok = [s for s, answerable in scores if answerable]
    no = [s for s, answerable in scores if not answerable]

    def balanced(t):
        return (sum(s >= t for s in ok) / len(ok) + sum(s < t for s in no) / len(no)) / 2
    candidates = [t / 100 for t in range(20, 81)]  # 0.20, 0.21 ... 0.80
    top = max(map(balanced, candidates))
    equally_good = [t for t in candidates if balanced(t) == top]
    return equally_good[len(equally_good) // 2], round(top, 3)


def measure(answers=12, pause=4):
    """Hit rates, refusals and (with answers > 0) grounding of real LLM answers in English.

    answers = how many answerable questions get a real LLM answer (each is one free API call).
    pause = seconds between calls, to stay inside the free rate limits.
    """
    questions = yaml.safe_load(path("tests/retrieval_questions.yaml").read_text(encoding="utf-8"))
    scores = [(rag.search(q["question"], top_k=1)[0]["score"], q["label"] is not None) for q in questions]
    threshold, balanced = best_threshold(scores)
    ok = [s for s, answerable in scores if answerable]
    no = [s for s, answerable in scores if not answerable]
    t = Q["min_score"]
    retrieval = rag.measure()
    result = {
        "questions": len(questions),
        "answerable": len(ok),
        "unanswerable": len(no),
        "right_file_first": retrieval["right_disease_first"],
        "right_file_in_top_5": retrieval["right_disease_in_top_5"],
        "disease_right_file_first": retrieval["disease_right_file_first"],
        "general_right_file_first": retrieval["general_right_file_first"],
        "min_score_in_config": t,
        "min_score_best_on_these_questions": threshold,
        "balanced_accuracy_of_best": balanced,
        "unanswerable_refused_by_search": round(sum(s < t for s in no) / len(no), 3),
        "answerable_wrongly_refused_by_search": round(sum(s < t for s in ok) / len(ok), 3),
        "best_scores_answerable": [min(ok), round(sum(ok) / len(ok), 3), max(ok)],
        "best_scores_unanswerable": [min(no), round(sum(no) / len(no), 3), max(no)],
    }
    if not answers:
        return result

    # Real answers: a spread of answerable questions, and every unanswerable one that got past the search.
    answerable = [q for q in questions if q["label"]]
    sample = answerable[::max(1, len(answerable) // answers)][:answers]
    passed = [q for q, (s, _) in zip(questions, scores) if q["label"] is None and s >= t]
    examples, grounded, right_file, written = [], [], [], []
    for q in sample + passed:
        reply = answer(q["question"], "en")
        time.sleep(pause)
        written.append(reply["written_by"])
        example = {"question": q["question"], "expected": q["label"], "refused": reply["refused"],
                   "written_by": reply["written_by"], "answer": reply["answer"],
                   "cited": [f"[{c['n']}] {c['title']} - {c['section']}" for c in reply["citations"]]}
        if q["label"] and not reply["refused"] and not reply["written_by"].startswith("knowledge base text"):
            # citations are numbered 1, 2, 3 in order, so citation n is item n - 1, with the text the AI saw
            example["grounded_share"] = grounded_share(reply["answer"], reply["citations"])
            grounded.append(example["grounded_share"])
            cited_labels = {c["label"] for c in reply["citations"]}
            right_file.append(bool(cited_labels & {q["label"], *q.get("also", [])}))
        examples.append(example)

    done = [e for e in examples[:len(sample)] if not e["refused"]]
    result.update({
        "llm_answers": len(sample),
        "llm_answered_not_refused": round(len(done) / len(sample), 3),
        "llm_answers_grounded_share": round(sum(grounded) / len(grounded), 3) if grounded else None,
        "llm_answers_cite_right_file": round(sum(right_file) / len(right_file), 3) if right_file else None,
        "unanswerable_past_search": len(passed),
        "unanswerable_refused_by_llm": sum(e["refused"] for e in examples[len(sample):]),
        "unanswerable_refused_end_to_end": round(
            (sum(s < t for s in no) + sum(e["refused"] for e in examples[len(sample):])) / len(no), 3),
        "written_by": {who: written.count(who) for who in sorted(set(written))},
        "examples": examples,
    })
    return result


def test(answers=12):
    results = measure(answers)
    path("reports/qa_metrics.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    for key, value in results.items():
        if key != "examples":
            print(f"{key:40s} {value}")
    print("Saved reports/qa_metrics.json")


if __name__ == "__main__":
    import sys

    if sys.argv[1:2] == ["test"]:
        test(int(sys.argv[2]) if len(sys.argv) > 2 else 12)
    elif sys.argv[1:]:
        print(json.dumps(answer(sys.argv[1], *sys.argv[2:3]), indent=2, ensure_ascii=False))
    else:
        print(__doc__)
