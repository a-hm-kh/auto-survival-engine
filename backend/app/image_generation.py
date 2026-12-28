from __future__ import annotations

import asyncio
import base64
import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from app import database


class ImageConfigurationError(RuntimeError):
    pass


class ImageGenerationError(RuntimeError):
    pass


def load_image_config() -> None:
    candidates = [
        Path.home() / "AppData" / "Local" / "AutoSurvivalEngine" / ".env",
        Path(__file__).resolve().parents[2] / ".env",
    ]
    for path in candidates:
        if not path.is_file():
            continue
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key, value = key.strip(), value.strip()
            if value.startswith(("'", '"')) and value.endswith(("'", '"')) and len(value) >= 2:
                value = value[1:-1]
            if key.startswith("ASE_IMAGE_") and key not in os.environ:
                os.environ[key] = value


def image_is_configured() -> bool:
    load_image_config()
    return bool(os.getenv("ASE_IMAGE_MODEL", "").strip())


def _request_image(prompt: str) -> bytes:
    load_image_config()
    model = os.getenv("ASE_IMAGE_MODEL", "").strip()
    if not model:
        raise ImageConfigurationError(
            "Image generation is not configured. Set ASE_IMAGE_MODEL in the local .env file."
        )
    base_url = os.getenv("ASE_IMAGE_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    api_key = os.getenv("ASE_IMAGE_API_KEY", "").strip()
    if not api_key:
        raise ImageConfigurationError("ASE_IMAGE_API_KEY is required for the configured image provider.")
    url = base_url if base_url.endswith("/images/generations") else f"{base_url}/images/generations"
    body = {"model": model, "prompt": prompt, "n": 1, "size": "1024x1024",
            "response_format": "b64_json"}
    request = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[:800]
        raise ImageGenerationError(f"Image provider returned HTTP {error.code}: {detail}") from error
    except (urllib.error.URLError, TimeoutError) as error:
        raise ImageGenerationError(f"Could not reach image provider: {error}") from error
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise ImageGenerationError("Image provider returned invalid JSON.") from error

    try:
        item = data["data"][0]
        if item.get("b64_json"):
            image_bytes = base64.b64decode(item["b64_json"], validate=True)
        elif item.get("url"):
            image_request = urllib.request.Request(item["url"], headers={"User-Agent": "AutoSurvivalEngine/0.1"})
            with urllib.request.urlopen(image_request, timeout=90) as response:
                image_bytes = response.read()
        else:
            raise ImageGenerationError("Provider response contained neither b64_json nor url.")
    except (KeyError, IndexError, TypeError, ValueError) as error:
        raise ImageGenerationError("Provider response did not contain a valid image.") from error
    if not image_bytes.startswith(b"\x89PNG\r\n\x1a\n") and not image_bytes.startswith(b"\xff\xd8\xff"):
        raise ImageGenerationError("Provider returned an unsupported image format; expected PNG or JPEG.")
    if len(image_bytes) > 25 * 1024 * 1024:
        raise ImageGenerationError("Generated image exceeded the 25 MB safety limit.")
    return image_bytes


async def _generate_image(prompt: str) -> bytes:
    return await asyncio.to_thread(_request_image, prompt)


def _output_dir(project_id: str, batch_number: int) -> Path:
    return (Path.home() / "AppData" / "Local" / "AutoSurvivalEngine" /
            "projects" / project_id / f"batch-{batch_number:02d}" / "images")


def _compose_prompt(scene: dict[str, Any], bible: dict[str, Any]) -> str:
    protagonist = bible.get("protagonist", "").strip() or (
        "The same simple, recognizable stick-man survival protagonist in every frame; "
        "preserve his silhouette, proportions, clothing and identifying details."
    )
    setting = bible.get("setting", "").strip()
    style = bible.get("tone_and_style", "").strip() or (
        "cinematic grounded survival realism, coherent geography, natural practical lighting, "
        "detailed environment, strong readable composition, no text, no logos."
    )
    return (
        f"Create one cinematic 16:9 storyboard frame. Scene: {scene['visual_prompt']} "
        f"Action and context: {scene['narration_segment']} "
        f"Recurring protagonist identity: {protagonist} "
        f"World and setting: {setting} Visual direction: {style} "
        "Maintain continuity with the same protagonist identity and realistic physical details. "
        "One image only; no captions, typography, watermarks, or collage."
    )


async def generate_images_batch(job: dict[str, Any], report_progress, cancelled) -> None:
    payload = job.get("payload", {})
    if isinstance(payload, str):
        payload = json.loads(payload)
    project_id = payload.get("project_id")
    batch_number = payload.get("batch_number")
    if not project_id or not isinstance(batch_number, int) or not 1 <= batch_number <= 10:
        raise ImageGenerationError("Job payload must contain project_id and batch_number (1-10).")
    if not image_is_configured():
        raise ImageConfigurationError("Configure ASE_IMAGE_MODEL and ASE_IMAGE_API_KEY, then restart the app.")

    plans = database.fetch_scene_plans(project_id, batch_number)
    expected_days = set(range((batch_number - 1) * 10 + 1, batch_number * 10 + 1))
    by_day = {plan["day_number"]: plan for plan in plans}
    if set(by_day) != expected_days:
        raise ImageGenerationError("Build shot lists for all ten approved days before generating images.")
    bible = database.fetch_story_bible(project_id) or {}
    output_dir = _output_dir(project_id, batch_number)
    output_dir.mkdir(parents=True, exist_ok=True)
    scenes = [scene for day in sorted(plans, key=lambda item: item["day_number"])
              for scene in day["scenes"]]
    total = len(scenes)
    completed = 0
    for scene in scenes:
        if cancelled():
            return
        png_target = output_dir / f"{scene['scene_id']}.png"
        jpg_target = output_dir / f"{scene['scene_id']}.jpg"
        target = png_target if png_target.is_file() else jpg_target if jpg_target.is_file() else None
        if target is None or target.stat().st_size == 0:
            image_bytes = await _generate_image(_compose_prompt(scene, bible))
            target = png_target if image_bytes.startswith(b"\\x89PNG\\r\\n\\x1a\\n") else jpg_target
            target.write_bytes(image_bytes)
        scene["asset_status"] = "generated"
        scene["image_file"] = target.name
        completed += 1
        for day_plan in plans:
            if day_plan["day_number"] == int(scene["scene_id"].split("-")[1]):
                database.save_scene_plan(project_id, day_plan["day_number"], day_plan)
                break
        report_progress(int(completed / total * 95))
        await asyncio.sleep(0)

    manifest = {
        "project_id": project_id,
        "batch_number": batch_number,
        "provider_model": os.getenv("ASE_IMAGE_MODEL", "").strip(),
        "total_images": total,
        "items": [
            {"scene_id": scene["scene_id"], "image_file": scene.get("image_file"),
             "status": scene["asset_status"]}
            for day in plans for scene in day["scenes"]
        ],
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
