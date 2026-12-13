"""Step 3: the knowledge search (the "R" in RAG).

Every section of every file in knowledge_base/ becomes one chunk. Each chunk is
turned into a vector (a list of numbers that captures its meaning) and stored in
ChromaDB. To search, we turn the question into a vector and take the closest chunks.

Run once, and again after editing the knowledge base:  python -m agrisaarthi.rag
"""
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
    """Split each knowledge file at its '## ' headings."""
    for file in sorted(path(R["folder"]).glob("*.md")):
        _, header, body = file.read_text(encoding="utf-8").split("---\n", 2)
        info = yaml.safe_load(header)
        for part in body.split("\n## ")[1:]:
            heading, text = part.split("\n", 1)
            yield {
                "id": f"{file.stem}-{heading}",
                "text": f"{info['title']} - {heading}: {text.strip()}",
                "meta": {"label": info["label"], "section": heading, "source": info["source"], "url": info["url"]},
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


if __name__ == "__main__":
    print(f"Stored {build()} chunks")
