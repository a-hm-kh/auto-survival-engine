from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path
from typing import Any
from uuid import UUID

from app.providers import chat_json


class PilotScriptError(RuntimeError):
    pass


def _project_dir(project_id: str) -> Path:
    try:
        UUID(project_id)
    except (ValueError, TypeError, AttributeError) as exc:
        raise PilotScriptError("Invalid project identifier.") from exc
    return Path.home() / "AppData" / "Local" / "AutoSurvivalEngine" / "projects" / project_id / "pilot"


def _word_count(text: str) -> int:
    return len(re.findall(r"\b[\w'-]+\b", text))


def read_pilot_script(project_id: str) -> dict[str, Any] | None:
    path = _project_dir(project_id) / "pilot-script.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PilotScriptError(f"Could not read saved pilot script: {exc}") from exc
    return data if isinstance(data, dict) else None


async def generate_pilot_script(job: dict[str, Any], report_progress, cancelled) -> None:
    payload = job.get("payload", {})
    if isinstance(payload, str):
        payload = json.loads(payload)
    project_id = payload.get("project_id")
    niche = str(payload.get("niche") or "").strip()
    angle = str(payload.get("angle") or "").strip()
    audience = str(payload.get("audience") or "").strip()
    content_format = str(payload.get("content_format") or "short")
    evidence = payload.get("evidence") or {}
    sources = payload.get("sources") or []
    if not project_id or not niche or not angle or not audience:
        raise PilotScriptError("project_id, niche, angle, and audience are required.")
    if content_format not in {"short", "long"}:
        raise PilotScriptError("content_format must be short or long.")
    if not isinstance(evidence, dict) or not isinstance(sources, list):
        raise PilotScriptError("Evidence must be an object and sources must be a list.")
    if len(sources) > 20:
        raise PilotScriptError("At most 20 source records are allowed.")
    if cancelled():
        return

    short = content_format == "short"
    minimum, maximum = (80, 160) if short else (500, 1400)
    report_progress(10)
    result = await chat_json([
        {"role": "system", "content":
         "You are a careful English-language YouTube scriptwriter. Return one JSON object only. "
         "Never invent statistics, quotations, study findings, product capabilities, or source details. "
         "Use only facts explicitly present in the supplied evidence and sources. If evidence is insufficient, "
         "write cautiously and mark the missing support in claims. Do not copy competitor titles or scripts. "
         "Make the narration original, clear, useful, and natural for voiceover. Provide 5-10 visual beats "
         "that can be illustrated with original or licensed assets. Add a list of factual claims; every "
         "claim must reference source IDs from the supplied source list, or use an empty source_ids list "
         "and set verification_status to 'needs-verification'."},
        {"role": "user", "content": json.dumps({
            "niche": niche, "angle": angle, "target_audience": audience,
            "format": content_format, "evidence_summary": evidence, "sources": sources,
            "requirements": {
                "word_count": f"{minimum}-{maximum}",
                "title": "A clear, curiosity-led but accurate title.",
                "narration": "Complete spoken script with no production headings.",
                "visual_beats": "5-10 concise scene descriptions aligned to narration.",
                "claims": "List factual claims with source_ids and verification_status.",
                "description": "A concise YouTube description and a small set of relevant hashtags."
            },
            "output_schema": {
                "title": "string", "narration": "string", "visual_beats": ["string"],
                "claims": [{"statement": "string", "source_ids": ["source-id"],
                            "verification_status": "supported-by-provided-source|needs-verification"}],
                "description": "string", "hashtags": ["string"]
            }
        }, ensure_ascii=False)}
    ])
    if cancelled():
        return
    title = result.get("title")
    narration = result.get("narration")
    beats = result.get("visual_beats")
    claims = result.get("claims")
    if not isinstance(title, str) or not title.strip():
        raise PilotScriptError("The model returned no usable title.")
    if not isinstance(narration, str) or not narration.strip():
        raise PilotScriptError("The model returned no narration.")
    count = _word_count(narration)
    if not minimum <= count <= maximum:
        raise PilotScriptError(f"Generated narration has {count} words; expected {minimum}-{maximum}.")
    if not isinstance(beats, list) or not 5 <= len(beats) <= 10 or not all(isinstance(item, str) and item.strip() for item in beats):
        raise PilotScriptError("The model must return 5-10 non-empty visual beats.")
    if not isinstance(claims, list):
        raise PilotScriptError("The model must return a claims list.")
    allowed_ids = {str(item.get("id")) for item in sources if isinstance(item, dict) and item.get("id")}
    for claim in claims:
        if not isinstance(claim, dict) or not isinstance(claim.get("statement"), str):
            raise PilotScriptError("Each claim must contain a statement.")
        refs = claim.get("source_ids", [])
        if not isinstance(refs, list) or any(str(ref) not in allowed_ids for ref in refs):
            raise PilotScriptError("A claim references an unknown source ID.")
        if not refs:
            claim["verification_status"] = "needs-verification"
    script = {
        "project_id": project_id, "niche": niche, "angle": angle, "audience": audience,
        "content_format": content_format, "title": title.strip(), "narration": narration.strip(),
        "word_count": count, "visual_beats": [item.strip() for item in beats],
        "claims": claims, "sources": sources,
        "description": str(result.get("description") or "").strip(),
        "hashtags": result.get("hashtags") if isinstance(result.get("hashtags"), list) else [],
        "status": "draft-needs-human-review",
        "warnings": [
            "Generated text is a draft and may contain errors.",
            "Every claim must be checked against the actual source before publication.",
            "No competitor material may be copied; visual assets need independent rights checks."
        ]
    }
    directory = _project_dir(project_id)
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / "pilot-script.json"
    target.write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
    report_progress(95)
    await asyncio.sleep(0)
