"""Step 3: the knowledge search (the "R" in RAG).

Every section of every file in knowledge_base/ becomes one chunk. Each chunk is
turned into a vector (a list of numbers that captures its meaning) and stored in
ChromaDB. To search, we turn the question into a vector and take the closest chunks.

Run once, and again after editing the knowledge base:  python -m agrisaarthi.rag
Measure how well it finds things:                      python -m agrisaarthi.rag test
"""
import re
from functools import lru_cache

import chromadb
import yaml
from sentence_transformers import SentenceTransformer

from .config import CONFIG, path

R = CONFIG["rag"]


@lru_cache
def embedder():
    try:  # use the saved copy, so this works without internet
        return SentenceTransformer(R["embedding_model"], device="cpu", local_files_only=True)
    except Exception:  # first time only: download it
        return SentenceTransformer(R["embedding_model"], device="cpu")


@lru_cache
def database():
    return chromadb.PersistentClient(path=str(path(R["database"])),
                                     settings=chromadb.Settings(anonymized_telemetry=False))


def embed(texts):
    return embedder().encode(texts, normalize_embeddings=True).tolist()


def read_chunks():
    """Split each knowledge file at its '## ' headings. A section ending in 'Source: title | url' keeps that source."""
    for file in sorted(path(R["folder"]).glob("*.md")):
        _, header, body = file.read_text(encoding="utf-8").split("---\n", 2)
        info = yaml.safe_load(header)
        for part in body.split("\n## ")[1:]:
            heading, text = part.split("\n", 1)
            source, url = info["source"], info["url"]
            own = re.search(r"\nSource: (.+) \| (\S+)\s*$", "\n" + text)  # a section may name its own source
            if own:
                source, url, text = own[1], own[2], ("\n" + text)[:own.start()]
            yield {
                "id": f"{file.stem}-{heading}",
                "text": f"{info['title']} - {heading}: {text.strip()}",
                "meta": {"label": info["label"], "section": heading, "source": source, "url": url},
            }


def build():
    chunks = list(read_chunks())
    if "knowledge" in [c.name for c in database().list_collections()]:
        database().delete_collection("knowledge")
    collection = database().create_collection("knowledge", metadata={"hnsw:space": "cosine"})
    collection.add(ids=[c["id"] for c in chunks], documents=[c["text"] for c in chunks],
                   metadatas=[c["meta"] for c in chunks], embeddings=embed([c["text"] for c in chunks]))
    return len(chunks)


def search(question, label=None, top_k=R["top_k"]):
    """Return the chunks closest in meaning to the question.

    With a label, only chunks about that disease are considered, so advice for
    another disease can never be mixed in.
    """
    found = database().get_collection("knowledge").query(
        query_embeddings=embed([question]), n_results=top_k, where={"label": label} if label else None)
    return [{"text": text, **meta, "score": round(1 - distance, 3)}
            for text, meta, distance in zip(found["documents"][0], found["metadatas"][0], found["distances"][0])]


APP_QUESTION = "{name}: what to do now, prevention and organic treatment"
NEEDED = {"Treatment now", "Prevention", "Organic options"}


def measure():
    """How well does the search find things? Uses the questions in tests/retrieval_questions.yaml."""
    questions = yaml.safe_load(path("tests/retrieval_questions.yaml").read_text(encoding="utf-8"))
    ranks, misses = [], []  # rank = position of the first chunk from the right disease, 0 = not found
    for q in questions:
        labels = [r["label"] for r in search(q["question"], top_k=5)]
        ranks.append(labels.index(q["label"]) + 1 if q["label"] in labels else 0)
        if ranks[-1] != 1:
            misses.append(f"{q['question']}  -> first: {labels[0]}, right one at: {ranks[-1] or 'not found'}")

    # The app searches inside the diagnosed disease; does it get the sections a farmer needs?
    books = yaml.safe_load(path("knowledge_base/advice.yaml").read_text(encoding="utf-8"))["diseases"]
    found = {label: NEEDED & {r["section"] for r in search(APP_QUESTION.format(name=books[label]["name"]["en"]), label)}
             for label in books}
    return {
        "questions": len(questions),
        "right_disease_first": round(sum(r == 1 for r in ranks) / len(ranks), 3),
        "right_disease_in_top_5": round(sum(r > 0 for r in ranks) / len(ranks), 3),
        "mean_reciprocal_rank": round(sum(1 / r for r in ranks if r) / len(ranks), 3),
        "app_search_needed_sections_found": round(sum(map(len, found.values())) / (len(NEEDED) * len(found)), 3),
        "app_search_missing": {label: sorted(NEEDED - got) for label, got in found.items() if NEEDED - got},
        "embedding_model": R["embedding_model"],
        "not_first": misses,
    }


def test():
    import json

    results = measure()
    path("reports/retrieval_metrics.json").write_text(json.dumps(results, indent=2))
    for key, value in results.items():
        if key != "not_first":
            print(f"{key:36s} {value}")
    print("Not found first:", *results["not_first"], sep="\n  ")


if __name__ == "__main__":
    import sys

    test() if sys.argv[1:] == ["test"] else print(f"Stored {build()} chunks")
