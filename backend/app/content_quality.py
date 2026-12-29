from __future__ import annotations

from collections import Counter
from typing import Any
from urllib.parse import urlparse
import re


def audit_editorial_package(payload: dict[str, Any]) -> dict[str, Any]:
    """Deterministic pre-production audit; never claims to fact-check source content."""
    title = str(payload.get("title") or "").strip()
    narration = str(payload.get("narration") or "").strip()
    content_format = str(payload.get("content_format") or "long").strip().lower()
    sources = payload.get("sources") or []
    claims = payload.get("claims") or []
    if content_format not in {"short", "long"}:
        raise ValueError("content_format must be 'short' or 'long'.")
    if not title or len(title) > 120:
        raise ValueError("title must contain 1–120 characters.")
    if not narration:
        raise ValueError("narration is required.")
    if len(narration) > 30000:
        raise ValueError("narration must not exceed 30,000 characters.")
    if not isinstance(sources, list) or len(sources) > 30:
        raise ValueError("sources must be a list with at most 30 entries.")
    if not isinstance(claims, list) or len(claims) > 60:
        raise ValueError("claims must be a list with at most 60 entries.")

    words = re.findall(r"\b[\w'-]+\b", narration)
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", narration) if s.strip()]
    word_count = len(words)
    source_ids: set[str] = set()
    source_errors: list[str] = []
    normalized_sources: list[dict[str, str]] = []
    for index, source in enumerate(sources, 1):
        if not isinstance(source, dict):
            source_errors.append(f"Source {index} is not an object.")
            continue
        sid = str(source.get("id") or f"source-{index}").strip()
        url = str(source.get("url") or "").strip()
        title_value = str(source.get("title") or "").strip()
        parsed = urlparse(url)
        valid_url = parsed.scheme == "https" and bool(parsed.netloc)
        if not valid_url:
            source_errors.append(f"{sid}: provide a valid HTTPS source URL.")
        if sid in source_ids:
            source_errors.append(f"{sid}: duplicate source ID.")
        source_ids.add(sid)
        normalized_sources.append({"id": sid, "title": title_value, "url": url})

    claim_errors: list[str] = []
    claim_source_ids: set[str] = set()
    for index, claim in enumerate(claims, 1):
        if not isinstance(claim, dict):
            claim_errors.append(f"Claim {index} is not an object.")
            continue
        statement = str(claim.get("statement") or "").strip()
        refs = claim.get("source_ids") or []
        if not statement:
            claim_errors.append(f"Claim {index}: statement is empty.")
        if not isinstance(refs, list) or not refs:
            claim_errors.append(f"Claim {index}: no supporting source is attached.")
            continue
        for sid in refs:
            sid = str(sid)
            if sid not in source_ids:
                claim_errors.append(f"Claim {index}: unknown source ID '{sid}'.")
            else:
                claim_source_ids.add(sid)

    hook_words = re.findall(r"\b[\w'-]+\b", sentences[0]) if sentences else []
    average_sentence_words = round(word_count / len(sentences), 1) if sentences else 0
    repeated = Counter(word.lower() for word in words if len(word) >= 5)
    repetition = [{"word": word, "count": count} for word, count in repeated.most_common(8) if count >= 5]
    format_range = (80, 160) if content_format == "short" else (500, 2200)
    checks = [
        {"id": "title", "status": "pass" if 15 <= len(title) <= 100 else "review",
         "detail": "Title length is within a practical range." if 15 <= len(title) <= 100 else "Review title clarity and length."},
        {"id": "length", "status": "pass" if format_range[0] <= word_count <= format_range[1] else "review",
         "detail": f"{word_count} words; heuristic target {format_range[0]}–{format_range[1]}."},
        {"id": "opening", "status": "pass" if len(hook_words) <= (35 if content_format == "short" else 45) else "review",
         "detail": f"Opening sentence contains {len(hook_words)} words; this is a structural proxy, not a hook-quality judgement."},
        {"id": "sentence_pacing", "status": "pass" if 8 <= average_sentence_words <= 24 else "review",
         "detail": f"Average sentence length: {average_sentence_words} words."},
        {"id": "source_integrity", "status": "pass" if not source_errors else "fail",
         "detail": "Source URL and ID structure passed." if not source_errors else "One or more source records need correction."},
        {"id": "claim_traceability", "status": "pass" if claims and not claim_errors else "review",
         "detail": f"{len(claims)} declared claims; {len(claim_source_ids)} source IDs referenced. This does not verify truth."},
    ]
    failed = sum(item["status"] == "fail" for item in checks)
    review = sum(item["status"] == "review" for item in checks)
    return {
        "status": "blocked" if failed else ("needs-review" if review else "ready-for-human-review"),
        "title": title, "content_format": content_format, "word_count": word_count,
        "sentence_count": len(sentences), "average_sentence_words": average_sentence_words,
        "checks": checks, "source_errors": source_errors, "claim_errors": claim_errors,
        "repeated_terms": repetition, "source_count": len(normalized_sources),
        "claim_count": len(claims), "sources": normalized_sources,
        "limitations": [
            "This is a structural and traceability audit, not automated fact-checking.",
            "A cited source may not support the attached claim; a human must open and verify every source.",
            "The audit cannot detect plagiarism, misleading framing, copyright infringement, or fabricated source content.",
            "A passing result is not publication approval."
        ]
    }
