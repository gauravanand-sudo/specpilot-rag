from __future__ import annotations

from dataclasses import dataclass
import math
import re
from pathlib import Path
from typing import Any

import torch
from transformers import AutoModelForCausalLM, AutoModelForSequenceClassification, AutoTokenizer

from .config import DEFAULT_RERANK_K, DEFAULT_TOP_K, GENERATOR_MODEL, KNOWLEDGE_BASE_DIR, RERANK_MODEL


@dataclass
class Chunk:
    doc_id: str
    title: str
    section: str
    text: str
    source_path: str


def _normalize_whitespace(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _split_sections(raw_text: str) -> list[tuple[str, str]]:
    sections: list[tuple[str, str]] = []
    current_title = "Overview"
    current_lines: list[str] = []

    for line in raw_text.splitlines():
        if line.startswith("## "):
            if current_lines:
                sections.append((current_title, "\n".join(current_lines).strip()))
            current_title = line[3:].strip()
            current_lines = []
        else:
            current_lines.append(line)

    if current_lines:
        sections.append((current_title, "\n".join(current_lines).strip()))

    return sections


def load_chunks(base_dir: Path = KNOWLEDGE_BASE_DIR) -> list[Chunk]:
    chunks: list[Chunk] = []
    for path in sorted(base_dir.glob("*.md")):
        raw_text = path.read_text(encoding="utf-8")
        title_match = re.search(r"^#\s+(.+)$", raw_text, flags=re.MULTILINE)
        title = title_match.group(1).strip() if title_match else path.stem

        for section, body in _split_sections(raw_text):
            paragraphs = [segment.strip() for segment in body.split("\n\n") if segment.strip()]
            for idx, paragraph in enumerate(paragraphs, start=1):
                cleaned = _normalize_whitespace(paragraph)
                if cleaned:
                    chunks.append(
                        Chunk(
                            doc_id=f"{path.stem}:{section}:{idx}",
                            title=title,
                            section=section,
                            text=cleaned,
                            source_path=path.name,
                        )
                    )
    return chunks


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-zA-Z0-9_]+", text.lower())


def retrieve(query: str, chunks: list[Chunk], top_k: int = DEFAULT_TOP_K) -> list[dict[str, Any]]:
    query_tokens = set(_tokenize(query))
    results: list[dict[str, Any]] = []
    for chunk in chunks:
        chunk_tokens = set(_tokenize(chunk.text))
        overlap = len(query_tokens & chunk_tokens)
        union = len(query_tokens | chunk_tokens) or 1
        score = overlap / union
        if score > 0:
            results.append(
                {
                    "chunk": chunk,
                    "dense_score": 0.0,
                    "sparse_score": score,
                    "combined_score": score,
                }
            )
    results.sort(key=lambda item: item["combined_score"], reverse=True)
    return results[:top_k]


def rerank(query: str, candidates: list[dict[str, Any]], top_k: int = DEFAULT_RERANK_K) -> list[dict[str, Any]]:
    if not candidates:
        return []

    tokenizer = AutoTokenizer.from_pretrained(RERANK_MODEL)
    model = AutoModelForSequenceClassification.from_pretrained(RERANK_MODEL)
    model.eval()

    pairs = [(query, item["chunk"].text) for item in candidates]
    encoded = tokenizer(
        pairs,
        padding=True,
        truncation=True,
        max_length=512,
        return_tensors="pt",
    )
    with torch.no_grad():
        logits = model(**encoded).logits.squeeze(-1)

    reranked: list[dict[str, Any]] = []
    for item, score in zip(candidates, logits.detach().cpu().numpy().tolist()):
        if not math.isfinite(score):
            score = 0.0
        enriched = dict(item)
        enriched["rerank_score"] = float(score)
        reranked.append(enriched)
    reranked.sort(key=lambda item: item["rerank_score"], reverse=True)
    return reranked[:top_k]


def _bad_generation(answer: str) -> bool:
    words = answer.split()
    if len(words) < 8:
        return True
    if len(set(words)) <= max(3, len(words) // 8):
        return True
    return False


def generate_answer(query: str, contexts: list[dict[str, Any]]) -> str:
    tokenizer = AutoTokenizer.from_pretrained(GENERATOR_MODEL)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    model = AutoModelForCausalLM.from_pretrained(GENERATOR_MODEL)
    model.eval()

    evidence_lines = [
        f"[{idx}] {item['chunk'].title} / {item['chunk'].section}: {item['chunk'].text}"
        for idx, item in enumerate(contexts, start=1)
    ]
    prompt = (
        "You are a grounded technical assistant. Answer using only the evidence. "
        "Cite evidence as [1], [2], etc.\n\n"
        f"Question: {query}\n\n"
        "Evidence:\n"
        + "\n".join(evidence_lines)
        + "\n\nAnswer:"
    )

    inputs = tokenizer(prompt, return_tensors="pt", truncation=True, max_length=1024)
    with torch.no_grad():
        output = model.generate(
            **inputs,
            max_new_tokens=60,
            do_sample=False,
            temperature=None,
            top_p=None,
            pad_token_id=tokenizer.eos_token_id,
        )
    raw = _normalize_whitespace(tokenizer.decode(output[0], skip_special_tokens=True).split("Answer:", 1)[-1])
    if _bad_generation(raw):
        return " ".join(f"[{idx}] {item['chunk'].text}" for idx, item in enumerate(contexts[:2], start=1))
    return raw


def ask_query(query: str) -> dict[str, Any]:
    chunks = load_chunks()
    retrieved = retrieve(query, chunks)
    reranked = rerank(query, retrieved)
    answer = generate_answer(query, reranked)

    citations = []
    for idx, item in enumerate(reranked, start=1):
        chunk = item["chunk"]
        citations.append(
            {
                "id": idx,
                "title": chunk.title,
                "section": chunk.section,
                "source_path": chunk.source_path,
                "text": chunk.text,
                "combined_score": round(item["combined_score"], 4),
                "rerank_score": round(item["rerank_score"], 4),
            }
        )

    retrieval_trace = [
        {
            "title": item["chunk"].title,
            "section": item["chunk"].section,
            "combined_score": round(item["combined_score"], 4),
            "dense_score": 0.0,
            "sparse_score": round(item["sparse_score"], 4),
        }
        for item in retrieved
    ]

    return {
        "query": query,
        "answer": answer,
        "citations": citations,
        "retrieval": retrieval_trace,
    }
