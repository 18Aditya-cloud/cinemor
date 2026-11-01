"""
Quick Create: seven tools that make one thing on their own, outside any project.

    character / location / image   a picture from a prompt, with a model and an aspect ratio
    story                          a story with every option of the story module; changed only by AI edits
    avatar_video                   an uploaded picture speaking a script; a long script is split into parts,
                                   each part becomes a clip, and the clips are joined into one video (moviepy)
    audio                          a voice reading a text, with a model, a voice and how it should sound
    short_video                    a short film (up to 30 seconds) from one prompt, in a chosen look, made with
                                   Wan 3.0 only (app/services/short_video_service.py)

Everything made is kept in the user's library (the quick_creations table, files under storage/quick-create/).
The project modules are not used or changed; the story prompts, the image and video model lists and the video
joining are reused.
"""

from __future__ import annotations

import asyncio
import base64
import re
import shutil
import tempfile
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.clients import quick_create_clients as qc
from app.clients.openrouter_image_client import IMAGE_MODELS
from app.clients.openrouter_video_client import OpenRouterVideoClient, OpenRouterVideoError
from app.core.config import settings
from app.core.exceptions import LLMProviderError
from app.core.image_safety import inspect_image
from app.llm.model_registry import get_all_models, get_model
from app.models.quick_creation import QuickCreation
from app.models.user import AccountType, User
from app.prompts.prompt_builder import build_outline_prompts, build_story_from_outline_prompts
from app.schemas.story_request import StoryRequest

STORAGE = Path(__file__).resolve().parents[2] / "storage" / "quick-create"

PICTURE_KINDS = ("character", "location", "image")
KINDS = (*PICTURE_KINDS, "story", "avatar_video", "audio", "short_video")
VIDEO_KINDS = ("avatar_video", "short_video")  # made in the background: not deleted while still being made

# how much one person may make in a day (the providers are paid per use)
DAILY_LIMITS = {"picture": 60, "story": 40, "avatar_video": 6, "audio": 60, "short_video": 6}


def daily_limit(group: str) -> int:
    """Today's limit for a tool (10x looser in TESTING_MODE, for team testing)."""
    return DAILY_LIMITS[group] * (10 if settings.TESTING_MODE else 1)

LIMITS = {
    "prompt": 2000,  # character / location / image
    "images": 4,  # pictures per request
    "instruction": 2000,  # one AI edit of a story
    "script": 4000,  # avatar video, characters
    "parts": 12,  # avatar video: most clips one video is made of
    "audio_text": 5000,
    "upload_bytes": 10 * 1024 * 1024,
    "short_prompt": 2000,  # short video
}

# how each picture tool turns the user's words into a prompt
PICTURE_PROMPTS = {
    "character": (
        "A single character, shown clearly and in full detail, exactly as described. Keep the pose, action, "
        "framing and setting the description asks for (not a neutral standing pose unless it asks for one).\n\n{prompt}"
    ),
    "location": (
        "A location or environment, shown as a wide establishing view unless the description asks otherwise. "
        "No people in front unless the description asks for them.\n\n{prompt}"
    ),
    "image": "{prompt}",
}

# the extra choices a picture tool offers, added to the prompt (key -> how it is written)
PICTURE_DETAILS = {"pose": "Pose", "style": "Visual style", "time_of_day": "Time of day"}
MAX_REFERENCES = 4
REFERENCE_BYTES = 8 * 1024 * 1024

POLISH_SYSTEM_PROMPT = (
    "You turn a short request into a clear, vivid prompt for an image model. Keep everything the user asked for "
    "and do not add new people, text or logos. Describe subject, appearance, pose or action, setting, lighting, "
    "camera framing and mood. Answer with the prompt only, in English, under 120 words, without quotes."
)

# Avatar video: the script is said in ONE language from the first clip to the last. Before the clips are made, the
# whole script is written in the chosen language once (unless it already is), so every clip gets words in that
# language; each clip's prompt also repeats the language, and all clips share one seed (the same voice).
SCRIPT_LANGUAGE_SYSTEM_PROMPT = (
    "You prepare a script that one person will speak on camera. Write the whole script in {language}, "
    "{script_hint} Translate any part that is in another language; keep the meaning, names, tone and sentence "
    "order, and keep it natural to say aloud. Do not add or drop anything, and add no notes, titles or quotes. "
    "Answer with the script only."
)
SCRIPT_HINTS = {
    "Hindi": "in Devanagari script (simple, everyday Hindi).",
    "Hinglish": "as everyday Hinglish: Hindi mixed with common English words, written in the Latin alphabet.",
    "English": "in clear, simple English.",
    "Bengali": "in Bengali script.",
    "Tamil": "in Tamil script.",
    "Telugu": "in Telugu script.",
    "Marathi": "in Devanagari script.",
    "Arabic": "in Arabic script.",
    "Japanese": "in Japanese script.",
}
SPOKEN_AS = {"Hinglish": "Hinglish (Hindi mixed with English words, with an Indian accent)"}


def _script_is_in(text: str, language: str) -> bool | None:
    """Whether the script is plainly written in `language` already (None: cannot tell, ask the AI)."""
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return True
    devanagari = sum(1 for c in letters if "\u0900" <= c <= "\u097f") / len(letters)
    latin = sum(1 for c in letters if c.isascii()) / len(letters)
    if language in ("Hindi", "Marathi"):
        return True if devanagari > 0.8 else None
    if language == "Hinglish":
        return True if latin > 0.95 and devanagari == 0 else None
    if language == "English":
        return True if latin > 0.95 and devanagari == 0 else None
    return None


WORDS_PER_PART = 40  # about 16 seconds of speech
WORDS_PER_SECOND = 2.5
AUDIO_PART_CHARS = 2500
STALE_AFTER = timedelta(hours=3)

# Everything made with Quick Create is kept for this long, then deleted (the row and its files).
RETENTION_DAYS = 30
_PURGE_EVERY = timedelta(minutes=10)
_last_purge: dict[str, datetime] = {}


def purge_expired(db: Session, *, force: bool = False) -> int:
    """
    Delete everything older than RETENTION_DAYS, for every user (rows and files). Runs at most every
    10 minutes per server process (Quick Create calls it on its own requests); `force` runs it now.
    Returns how many things were deleted.
    """
    now = _now()
    if not force and _last_purge.get("at") and now - _last_purge["at"] < _PURGE_EVERY:
        return 0
    _last_purge["at"] = now
    cutoff = now - timedelta(days=RETENTION_DAYS)
    old = (
        db.query(QuickCreation)
        .filter(QuickCreation.created_at < cutoff, QuickCreation.status != "working")
        .limit(500)
        .all()
    )
    for item in old:
        for key in QuickCreateService.keys_of(item):
            path = QuickCreateService.path_of(key)
            if path:
                path.unlink(missing_ok=True)
        db.delete(item)
    if old:
        db.commit()
    return len(old)

STORY_EDIT_SYSTEM_PROMPT = """
You are an expert story editor.

Your task is to modify an existing story according to the user's
editing instruction.

Rules:
1. Preserve the original story's core meaning unless the instruction
   explicitly asks for a change.
2. Apply the requested changes naturally throughout the story.
3. Keep the story coherent and logically consistent.
4. Preserve important characters, setting, events, and narrative
   structure unless the user asks to change them.
5. Return ONLY valid JSON.
6. The JSON must contain exactly two fields:
   - "title": the story title
   - "content": the complete revised story
7. Do not include markdown, explanations, comments, or code fences.
"""


class QuickCreateError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _short(text: str, limit: int = 80) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?।॥])\s+|\n+", text.strip())
    return [p.strip() for p in parts if p.strip()]


def split_script(script: str, words_per_part: int = WORDS_PER_PART) -> list[str]:
    """A script -> parts of about `words_per_part` words, cut at the end of a sentence where possible."""
    parts: list[str] = []
    current: list[str] = []
    for sentence in _sentences(script):
        words = sentence.split()
        # a very long sentence is cut by words
        while len(words) > words_per_part * 1.5:
            if current:
                parts.append(" ".join(current))
                current = []
            parts.append(" ".join(words[:words_per_part]))
            words = words[words_per_part:]
        if current and len(current) + len(words) > words_per_part:
            parts.append(" ".join(current))
            current = []
        current.extend(words)
    if current:
        parts.append(" ".join(current))
    return parts


def split_text(text: str, limit: int = AUDIO_PART_CHARS) -> list[str]:
    """A text -> pieces of at most `limit` characters, cut at the end of a sentence where possible."""
    pieces: list[str] = []
    current = ""
    for sentence in _sentences(text):
        while len(sentence) > limit:
            if current:
                pieces.append(current)
                current = ""
            pieces.append(sentence[:limit])
            sentence = sentence[limit:]
        if current and len(current) + 1 + len(sentence) > limit:
            pieces.append(current)
            current = ""
        current = f"{current} {sentence}".strip()
    if current:
        pieces.append(current)
    return pieces


class QuickCreateService:
    def __init__(self, db: Session):
        self.db = db

    # ============================================================ access
    @staticmethod
    def require_user(user: User) -> None:
        if user.account_type == AccountType.CLIENT:
            raise QuickCreateError("Quick Create is not available on client accounts.", 403)

    def _check_daily(self, user: User, group: str) -> None:
        kinds = PICTURE_KINDS if group == "picture" else (group,)
        since = _now() - timedelta(days=1)
        used = (
            self.db.query(func.count(QuickCreation.id))
            .filter(QuickCreation.user_id == user.id, QuickCreation.kind.in_(kinds), QuickCreation.created_at >= since)
            .scalar()
        )
        if used >= daily_limit(group):
            raise QuickCreateError("You have reached today's limit for this tool. Please try again tomorrow.", 429)

    def _get(self, user: User, item_id: int) -> QuickCreation:
        item = self.db.get(QuickCreation, item_id)
        if item is None or item.user_id != user.id:
            raise QuickCreateError("Not found.", 404)
        return item

    # ============================================================ files
    @staticmethod
    def _save(user_id: int, data: bytes, ext: str) -> str:
        key = f"{user_id}/{uuid.uuid4().hex}{ext}"
        path = STORAGE / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return key

    @staticmethod
    def path_of(key: str | None) -> Path | None:
        if not key:
            return None
        root = STORAGE.resolve()
        path = (root / key).resolve()
        if root not in path.parents or not path.is_file():
            return None
        return path

    @staticmethod
    def keys_of(item: QuickCreation) -> list[str]:
        """Every file kept for one thing: the result, the source picture and (short video) the shots' pictures."""
        content = item.content or {}
        keys = [item.storage_key, item.source_key]
        for row in [*(content.get("shots") or []), *(content.get("parts") or [])]:
            if isinstance(row, dict):
                keys += [row.get("frame_key"), row.get("clip_key")]
        # the picture each later avatar clip started from (made from the clip before)
        parts_dir = STORAGE / str(item.user_id) / "parts"
        if item.kind == "avatar_video" and parts_dir.is_dir():
            keys += [f"{item.user_id}/parts/{p.name}" for p in parts_dir.glob(f"{item.id}-*")]
        return list(dict.fromkeys(k for k in keys if k))

    def frame_of(self, user: User, item_id: int, no: int) -> tuple[Path, str, str]:
        """A short video's picture for shot `no`."""
        item = self._get(user, item_id)
        shot = next((s for s in (item.content or {}).get("shots", []) if s.get("no") == no), None)
        path = self.path_of(shot.get("frame_key")) if shot else None
        if path is None:
            raise QuickCreateError("This picture is not ready.", 404)
        return path, shot.get("frame_mime") or "image/png", f"shot-{item.id}-{no}{path.suffix}"

    def file_of(self, user: User, item_id: int, source: bool = False) -> tuple[Path, str, str]:
        item = self._get(user, item_id)
        key, mime = (item.source_key, item.source_mime_type) if source else (item.storage_key, item.mime_type)
        path = self.path_of(key)
        if path is None:
            raise QuickCreateError("This file is not ready.", 404)
        return path, mime or "application/octet-stream", f"{item.kind}-{item.id}{path.suffix}"

    # ============================================================ reading
    def serialize(self, item: QuickCreation) -> dict[str, Any]:
        created = item.created_at
        if created is not None and created.tzinfo is None:
            created = created.replace(tzinfo=timezone.utc)
        return {
            "expires_at": _iso(created + timedelta(days=RETENTION_DAYS)) if created else None,
            "id": item.id,
            "kind": item.kind,
            "status": item.status,
            "title": item.title,
            "prompt": item.prompt,
            "model_id": item.model_id,
            "settings": item.settings or {},
            "has_file": bool(item.storage_key),
            "mime_type": item.mime_type,
            "has_source": bool(item.source_key),
            "content": item.content or {},
            "error": item.error_message,
            "created_at": _iso(item.created_at),
            "updated_at": _iso(item.updated_at),
        }

    def _expire_stale(self, items: list[QuickCreation]) -> None:
        """A video still "working" long after its last change was stopped (the server restarted)."""
        changed = False
        for item in items:
            updated = item.updated_at
            if updated is not None and updated.tzinfo is None:
                updated = updated.replace(tzinfo=timezone.utc)
            if item.status == "working" and updated and _now() - updated > STALE_AFTER:
                item.status = "failed"
                item.error_message = "This was stopped before it finished. Please make it again."
                changed = True
        if changed:
            self.db.commit()

    def list(self, user: User, kind: str | None = None, limit: int = 60) -> list[dict[str, Any]]:
        purge_expired(self.db)
        query = self.db.query(QuickCreation).filter(QuickCreation.user_id == user.id)
        if kind:
            kinds = PICTURE_KINDS if kind == "picture" else (kind,)
            query = query.filter(QuickCreation.kind.in_(kinds))
        items = query.order_by(QuickCreation.id.desc()).limit(max(1, min(limit, 200))).all()
        self._expire_stale(items)
        return [self.serialize(i) for i in items]

    def get(self, user: User, item_id: int) -> dict[str, Any]:
        item = self._get(user, item_id)
        self._expire_stale([item])
        return self.serialize(item)

    def delete_many(self, user: User, ids: list[int]) -> int:
        """Delete several of the user's things at once; ones still being made are skipped. Returns how many."""
        items = self.db.query(QuickCreation).filter(QuickCreation.user_id == user.id, QuickCreation.id.in_(ids)).all()
        removed = 0
        for item in items:
            if item.status == "working" and item.kind in VIDEO_KINDS:
                continue
            for key in self.keys_of(item):
                path = self.path_of(key)
                if path:
                    path.unlink(missing_ok=True)
            self.db.delete(item)
            removed += 1
        self.db.commit()
        return removed

    def delete(self, user: User, item_id: int) -> None:
        item = self._get(user, item_id)
        if item.status == "working" and item.kind in VIDEO_KINDS:
            raise QuickCreateError("This video is still being made. Stop it or wait until it has finished.", 409)
        for key in self.keys_of(item):
            path = self.path_of(key)
            if path:
                path.unlink(missing_ok=True)
        self.db.delete(item)
        self.db.commit()

    # ============================================================ options
    async def options(self) -> dict[str, Any]:
        video_models = [m for m in settings.OPENROUTER_VIDEO_MODELS if m]
        return {
            "picture_models": [{"id": k, "name": v} for k, v in IMAGE_MODELS.items()],
            "story_models": [{"id": m.id, "name": m.name} for m in get_all_models()],
            "video_models": [{"id": m, "name": _video_name(m)} for m in video_models],
            "default_video_model": settings.OPENROUTER_VIDEO_DEFAULT_MODEL,
            "audio_models": await qc.audio_models(),
            "image_resolutions": qc.IMAGE_RESOLUTIONS,
            # what each video model offers (resolution, ratio, length), so the person chooses and the price is known
            "video_capabilities": await video_capabilities(),
            "short_video": short_video_options(),
            "aspect_ratios": qc.ASPECT_RATIOS,
            "limits": LIMITS,
            "daily_limits": {k: daily_limit(k) for k in DAILY_LIMITS},
            "retention_days": RETENTION_DAYS,
        }

    # ============================================================ character / location / image
    async def _polish(self, prompt: str) -> str:
        """"Improve prompt": an AI rewrites the request as a fuller image prompt (the original is kept if it fails)."""
        models = get_all_models()
        if not models:
            return prompt
        from app.clients.openrouter_client import OpenRouterClient

        try:
            better = await OpenRouterClient().generate(model_id=models[0].id, system_prompt=POLISH_SYSTEM_PROMPT, user_prompt=prompt, temperature=0.5)
        except LLMProviderError:
            return prompt
        better = better.strip().strip('"').strip()
        return better[: LIMITS["prompt"]] if better else prompt

    @staticmethod
    def _references(references: list[str]) -> list[str]:
        """Uploaded reference pictures (data URLs) -> checked data URLs."""
        if len(references) > MAX_REFERENCES:
            raise QuickCreateError(f"Add at most {MAX_REFERENCES} reference pictures.")
        out = []
        for ref in references:
            match = re.fullmatch(r"data:image/(png|jpeg|webp);base64,([A-Za-z0-9+/=]+)", ref or "")
            if not match:
                raise QuickCreateError("A reference picture could not be read. Use PNG, JPEG or WEBP.")
            try:
                data = base64.b64decode(match.group(2), validate=True)
            except ValueError as exc:
                raise QuickCreateError("A reference picture could not be read.") from exc
            if len(data) > REFERENCE_BYTES:
                raise QuickCreateError("A reference picture is too large (8 MB at most).", 413)
            try:
                mime, _ = inspect_image(data)
            except ValueError as exc:
                raise QuickCreateError(str(exc)) from exc
            out.append(f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}")
        return out

    async def create_pictures(
        self,
        user: User,
        *,
        kind: str,
        model_id: str,
        prompt: str,
        aspect_ratio: str,
        count: int,
        details: dict[str, str] | None = None,
        improve: bool = False,
        references: list[str] | None = None,
        resolution: str = "1K",
    ) -> list[dict[str, Any]]:
        if kind not in PICTURE_KINDS:
            raise QuickCreateError("Unknown picture tool.")
        if model_id not in IMAGE_MODELS:
            raise QuickCreateError("Choose one of the offered image models.")
        if aspect_ratio not in qc.ASPECT_RATIOS:
            raise QuickCreateError("Choose one of the offered ratios.")
        if resolution not in qc.IMAGE_RESOLUTIONS:
            raise QuickCreateError("Choose 1K, 2K or 4K.")
        prompt = prompt.strip()
        if not prompt:
            raise QuickCreateError("Describe what you want to see.")
        if len(prompt) > LIMITS["prompt"]:
            raise QuickCreateError(f"Keep the description under {LIMITS['prompt']} characters.")
        count = max(1, min(int(count), LIMITS["images"]))
        details = {k: " ".join(str(v).split())[:40] for k, v in (details or {}).items() if k in PICTURE_DETAILS and str(v).strip()}
        refs = self._references(references or [])
        self._check_daily(user, "picture")

        wording = await self._polish(prompt) if improve else prompt
        extra = "".join(f"\n{PICTURE_DETAILS[k]}: {v}." for k, v in details.items())
        if refs:
            extra += "\nFollow the reference pictures for the subject's face, clothes and look."
        try:
            images = await qc.generate_images(
                model_id=model_id,
                prompt=PICTURE_PROMPTS[kind].format(prompt=wording) + extra,
                aspect_ratio=aspect_ratio,
                count=count,
                references=refs,
                resolution=resolution,
            )
        except qc.QuickCreateProviderError as exc:
            raise QuickCreateError(str(exc), 502) from exc

        made = []
        for data, _ in images[:count]:
            try:
                mime, ext = inspect_image(data)
            except ValueError:
                continue
            item = QuickCreation(
                user_id=user.id,
                kind=kind,
                status="done",
                title=_short(prompt, 80),
                prompt=prompt,
                model_id=model_id,
                settings={"aspect_ratio": aspect_ratio, "resolution": resolution, **details, "references": len(refs), **({"improved_prompt": wording} if improve else {})},
                storage_key=self._save(user.id, data, ext),
                mime_type=mime,
                file_size_bytes=len(data),
                content={},
            )
            self.db.add(item)
            made.append(item)
        if not made:
            raise QuickCreateError("The image model sent back no usable picture. Please try again.", 502)
        self.db.commit()
        return [self.serialize(i) for i in made]

    # ============================================================ story
    async def create_story(self, user: User, request: StoryRequest) -> dict[str, Any]:
        model = get_model(request.model)
        if model is None:
            raise QuickCreateError("Choose one of the offered story models.")
        self._check_daily(user, "story")
        from app.services.story_service import StoryService  # the story module's own checks, reused

        helper = StoryService(self.db)
        try:
            outline_system, outline_user = build_outline_prompts(request)
            raw_outline = await helper.llm_client.generate(model_id=model.id, system_prompt=outline_system, user_prompt=outline_user, temperature=0.3)
            outline = helper._parse_outline_response(raw_outline)
            helper._validate_outline(outline)
            story_system, story_user = build_story_from_outline_prompts(request, outline)
            raw_story = await helper.llm_client.generate(model_id=model.id, system_prompt=story_system, user_prompt=story_user, temperature=0.7)
            result = helper._parse_llm_response(raw_story)
            helper._validate_story_result(result)
        except LLMProviderError as exc:
            raise QuickCreateError(str(exc), 502) from exc
        except ValueError as exc:
            raise QuickCreateError(f"The story could not be written: {exc}", 502) from exc

        title = str(result.get("title") or "Untitled story").strip()[:300]
        text = str(result.get("content") or "").strip()
        options = request.model_dump(exclude={"model", "prompt"})
        item = QuickCreation(
            user_id=user.id,
            kind="story",
            status="done",
            title=title,
            prompt=request.prompt,
            model_id=model.id,
            settings=options,
            content={"versions": [{"no": 1, "title": title, "content": text, "instruction": None, "at": _now().isoformat()}], "current": 1},
        )
        self.db.add(item)
        self.db.commit()
        return self.serialize(item)

    async def edit_story(self, user: User, item_id: int, instruction: str) -> dict[str, Any]:
        item = self._get(user, item_id)
        if item.kind != "story":
            raise QuickCreateError("Only a story can be edited.")
        instruction = instruction.strip()
        if not instruction:
            raise QuickCreateError("Tell the AI what to change.")
        if len(instruction) > LIMITS["instruction"]:
            raise QuickCreateError(f"Keep the change under {LIMITS['instruction']} characters.")
        versions = list((item.content or {}).get("versions") or [])
        current_no = (item.content or {}).get("current") or (versions[-1]["no"] if versions else 1)
        base = next((v for v in versions if v["no"] == current_no), versions[-1] if versions else None)
        if base is None:
            raise QuickCreateError("This story has no text to edit.")
        from app.services.story_service import StoryService

        helper = StoryService(self.db)
        user_prompt = (
            f"\nExisting Story Title:\n{base['title']}\n\nExisting Story:\n{base['content']}\n\n"
            f"User's Editing Instruction:\n{instruction}\n\nReturn the complete revised story as JSON.\n"
        )
        try:
            raw = await helper.llm_client.generate(model_id=item.model_id, system_prompt=STORY_EDIT_SYSTEM_PROMPT, user_prompt=user_prompt, temperature=0.7)
            result = helper._parse_llm_response(raw)
            helper._validate_story_result(result)
        except LLMProviderError as exc:
            raise QuickCreateError(str(exc), 502) from exc
        except ValueError as exc:
            raise QuickCreateError(f"The change could not be made: {exc}", 502) from exc

        number = max(v["no"] for v in versions) + 1
        title = str(result.get("title") or base["title"]).strip()[:300]
        versions.append({"no": number, "title": title, "content": str(result.get("content") or "").strip(), "instruction": instruction, "at": _now().isoformat(), "from": base["no"]})
        item.content = {**(item.content or {}), "versions": versions, "current": number}
        item.title = title
        self.db.commit()
        return self.serialize(item)

    def use_story_version(self, user: User, item_id: int, number: int) -> dict[str, Any]:
        item = self._get(user, item_id)
        versions = (item.content or {}).get("versions") or []
        chosen = next((v for v in versions if v["no"] == number), None)
        if item.kind != "story" or chosen is None:
            raise QuickCreateError("That version was not found.", 404)
        item.content = {**(item.content or {}), "current": number}
        item.title = chosen["title"]
        self.db.commit()
        return self.serialize(item)

    # ============================================================ avatar video
    def start_avatar_video(
        self,
        user: User,
        *,
        image: bytes,
        script: str,
        model_id: str,
        aspect_ratio: str,
        language: str,
        voice_style: str,
        resolution: str = "",
        details: str = "",
    ) -> dict[str, Any]:
        """
        Starts an avatar video. `language` empty: the words are spoken exactly as written (no translation);
        a language: the script is first rewritten in it. `details`: extra direction (expression, gestures, mood).
        """
        if model_id not in settings.OPENROUTER_VIDEO_MODELS:
            raise QuickCreateError("Choose one of the offered video models.")
        if aspect_ratio not in qc.ASPECT_RATIOS:
            raise QuickCreateError("Choose one of the offered ratios.")
        script = script.strip()
        if not script:
            raise QuickCreateError("Write what the avatar should say.")
        if len(script) > LIMITS["script"]:
            raise QuickCreateError(f"Keep the script under {LIMITS['script']} characters.")
        if len(image) > LIMITS["upload_bytes"]:
            raise QuickCreateError("The picture is too large (10 MB at most).", 413)
        try:
            mime, ext = inspect_image(image)
        except ValueError as exc:
            raise QuickCreateError(str(exc)) from exc
        if len(split_script(script)) > LIMITS["parts"]:
            raise QuickCreateError("This script is too long for one video. Please shorten it.")
        self._check_daily(user, "avatar_video")
        running = (
            self.db.query(QuickCreation)
            .filter(QuickCreation.user_id == user.id, QuickCreation.kind == "avatar_video", QuickCreation.status == "working")
            .all()
        )
        self._expire_stale(running)
        if any(r.status == "working" for r in running):
            raise QuickCreateError("One video is already being made. Please wait until it is ready.", 409)

        language = (language or "").strip()[:50]
        item = QuickCreation(
            user_id=user.id,
            kind="avatar_video",
            status="working",
            title=_short(script, 80),
            prompt=script,
            model_id=model_id,
            settings={
                "aspect_ratio": aspect_ratio,
                "language": language,  # "" = as written
                "voice_style": voice_style[:300],
                "resolution": (resolution or "").strip()[:10],
                "details": (details or "").strip()[:600],
            },
            source_key=self._save(user.id, image, ext),
            source_mime_type=mime,
            # the parts are cut when the video starts, once the video model's longest clip is known
            content={"parts": [], "stage": "parts"},
        )
        self.db.add(item)
        self.db.commit()
        return self.serialize(item)

    async def _script_in_language(self, script: str, language: str) -> str:
        """The script written in `language` (one AI pass; the script as it is when it already is, or if that fails)."""
        if _script_is_in(script, language):
            return script
        models = get_all_models()
        if not models:
            return script
        from app.clients.openrouter_client import OpenRouterClient

        system = SCRIPT_LANGUAGE_SYSTEM_PROMPT.format(language=language, script_hint=SCRIPT_HINTS.get(language, "in its usual script."))
        try:
            text = await OpenRouterClient().generate(model_id=models[0].id, system_prompt=system, user_prompt=script, temperature=0.2)
        except LLMProviderError:
            return script
        text = (text or "").strip().strip('"').strip()
        if not text or len(text) > LIMITS["script"] * 2:
            return script
        return text

    @staticmethod
    async def _voice_of(picture: bytes, mime: str, style: str) -> str:
        """
        One fixed description of the voice for every clip of a video made of several clips (the video model makes
        the voice anew for each clip; the same words each time keep it the same person). One small vision call.
        """
        import httpx

        ask = (
            "Look at this person. In at most 14 words, describe the speaking voice that fits them for a video: "
            "gender, approximate age, pitch, and tone. Answer with the description only."
        )
        payload = {
            "model": "google/gemini-2.5-flash",
            "messages": [{"role": "user", "content": [
                {"type": "text", "text": ask},
                {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{base64.b64encode(picture).decode('ascii')}"}},
            ]}],
            "temperature": 0,
        }
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(60.0, connect=15.0)) as client:
                response = await client.post(
                    f"{settings.OPENROUTER_BASE_URL.rstrip('/')}/chat/completions",
                    headers={"Authorization": f"Bearer {settings.OPENROUTER_API_KEY}", "Content-Type": "application/json", "X-Title": "Cinemor"},
                    json=payload,
                )
            text = response.json()["choices"][0]["message"]["content"] if not response.is_error else ""
        except Exception:  # noqa: BLE001 - the clips are made with the chosen style only
            text = ""
        text = re.sub(r"\s+", " ", str(text or "")).strip().strip(".")[:160]
        return f"{text}; {style}" if text else style

    def run_avatar_video(self, item_id: int) -> None:
        """Make the video (a background task with its own database session)."""
        asyncio.run(self._run_avatar_video(item_id))

    def _set_part(self, item: QuickCreation, no: int, **changes) -> None:
        self.db.refresh(item)
        content = dict(item.content or {})
        content["parts"] = [{**p, **changes} if p["no"] == no else p for p in content.get("parts", [])]
        item.content = content
        self.db.commit()

    def _set_content(self, item: QuickCreation, **changes) -> None:
        self.db.refresh(item)
        content = dict(item.content or {})
        content.update(changes)
        item.content = content
        self.db.commit()

    async def _run_avatar_video(self, item_id: int) -> None:
        """
        Makes (or, after a server restart, goes on making) an avatar video:

        - the words: as written, or rewritten once in the chosen language;
        - as few clips as possible: each clip is as long as the video model allows (a 20-second script is one clip,
          so there is no join at all); a longer script is cut only at the end of a sentence;
        - the next clip starts from the LAST FRAME of the clip before (not from the uploaded picture again), so the
          person does not jump back to the first pose; the camera is held still (no zoom);
        - every clip: the same seed and the same voice description, so the voice stays the same;
        - every clip is saved as soon as it is made, and a clip sent to the video model is saved (its job id)
          before waiting, so a restart never pays for a clip twice;
        - the clips are joined with the silent start and end of each cut away and a short crossfade.
        """
        from app.services import clip_joiner
        from app.services.job_runner import heartbeat

        item = self.db.get(QuickCreation, item_id)
        if item is None or item.status != "working":
            return
        beat = heartbeat(QuickCreation, item_id)
        parts_dir = STORAGE / str(item.user_id) / "parts"
        parts_dir.mkdir(parents=True, exist_ok=True)
        try:
            client = OpenRouterVideoClient()
            info = await client.get_model(item.model_id)
            if "first_frame" not in (info.get("supported_frame_images") or []):
                raise QuickCreateError("This video model cannot start from a picture. Please choose another model.")
            source = self.path_of(item.source_key)
            if source is None:
                raise QuickCreateError("The uploaded picture was not found.")
            cfg = item.settings or {}
            ratio = cfg.get("aspect_ratio") or "16:9"
            ratios = info.get("supported_aspect_ratios") or []
            aspect = ratio if not ratios or ratio in ratios else None
            resolutions = info.get("supported_resolutions") or []
            wanted = cfg.get("resolution")
            resolution = wanted if wanted and (not resolutions or wanted in resolutions) else next(
                (r for r in ["720p", "768p", "480p", "1080p"] if r in resolutions), resolutions[0] if resolutions else None
            )
            durations = sorted(d for d in (info.get("supported_durations") or []) if isinstance(d, int))
            longest = durations[-1] if durations else 15
            audio = info.get("generate_audio")
            generate_audio = None if "heygen" in item.model_id else (True if audio is True else None)
            language = cfg.get("language") or ""
            style = cfg.get("voice_style") or "natural, clear"
            details = cfg.get("details") or ""

            # ---------------------------------------------------------------- the words and the parts (once)
            if not item.content.get("parts"):
                text = await self._script_in_language(item.prompt, language) if language else item.prompt
                words_per_part = max(12, min(150, int((longest - 1.5) * WORDS_PER_SECOND)))
                parts = split_script(text, words_per_part)
                if len(parts) > LIMITS["parts"]:
                    raise QuickCreateError("This script is too long for one video. Please shorten it.")
                voice = await self._voice_of(source.read_bytes(), item.source_mime_type or "image/png", style) if len(parts) > 1 else style
                self._set_content(
                    item,
                    parts=[{"no": i + 1, "text": t, "status": "waiting"} for i, t in enumerate(parts)],
                    spoken_script=text,
                    script_language=language or "as written",
                    voice=voice,
                    stage="parts",
                )
            voice = item.content.get("voice") or style
            if language:
                spoken = SPOKEN_AS.get(language, language)
                say = (
                    f"Spoken language: {spoken} only. Do not translate the words and never switch to another language. "
                    f'They say exactly these {spoken} words, nothing more: "{{text}}"'
                )
            else:
                say = (
                    "They say exactly these words, as written, in the language they are written in (keep names, "
                    'numbers and dates exactly), nothing more and nothing left out: "{text}"'
                )
            # every clip with the same seed, so the voice stays the same from clip to clip
            seed = (item.id * 7919) % 2_000_000_000 if info.get("seed") is not False else None

            all_parts = list(item.content.get("parts", []))
            total = len(all_parts)
            clips: list[Path] = []
            for part in all_parts:
                beat()
                fresh = next(p for p in item.content.get("parts", []) if p["no"] == part["no"])
                done_clip = self.path_of(fresh.get("clip_key"))
                if fresh.get("status") == "done" and done_clip is not None:
                    clips.append(done_clip)  # made before a restart: kept
                    continue
                if self._stopped(item):
                    return
                job_id = fresh.get("job_id")
                if not job_id:
                    # the first clip starts from the uploaded picture, every next one from where the last one ended
                    if clips:
                        start_frame = clip_joiner.last_frame(clips[-1], parts_dir / f"{item.id}-{part['no']:02d}-start.png")
                        frame_url = f"data:image/png;base64,{base64.b64encode(start_frame.read_bytes()).decode('ascii')}"
                    else:
                        frame_url = f"data:{item.source_mime_type};base64,{base64.b64encode(source.read_bytes()).decode('ascii')}"
                    seconds = max(3, round(len(part["text"].split()) / WORDS_PER_SECOND) + 1)
                    duration = next((d for d in durations if d >= seconds), durations[-1] if durations else None)
                    prompt = (
                        "The person in the first frame looks into the camera and speaks, with natural lip-sync, natural "
                        "head movement and expressions. Static, locked-off camera: no zoom, no push-in, no camera "
                        "movement; keep exactly the framing of the first frame from start to end. "
                        f"Voice (identical in every clip): {voice}. "
                        + (f"Direction: {details}. " if details else "")
                        + f"This is clip {part['no']} of {total} of one continuous video: the same person, the same voice, "
                        "the same accent and the same delivery as every other clip. "
                        + say.format(text=part["text"])
                    )
                    submission = await client.submit_video(
                        model=item.model_id,
                        prompt=prompt,
                        duration=duration,
                        aspect_ratio=aspect,
                        resolution=resolution,
                        generate_audio=generate_audio,
                        frame_images=[{"type": "image_url", "image_url": {"url": frame_url}, "frame_type": "first_frame"}],
                        seed=seed,
                    )
                    job_id = submission["id"]
                    # saved before waiting: after a restart this clip is only checked again, never paid for twice
                    self._set_part(item, part["no"], status="making", job_id=job_id, resolution=resolution)
                else:
                    self._set_part(item, part["no"], status="making")
                job = await client.poll_job(job_id, interval_seconds=8, max_wait_seconds=2400, on_wait=beat)
                key = f"{item.user_id}/parts/{item.id}-{part['no']:02d}.mp4"
                await client.download_with_retry(job, str(STORAGE / key))
                clips.append(STORAGE / key)
                self._set_part(item, part["no"], status="done", clip_key=key)

            # ---------------------------------------------------------------- one smooth video
            self._set_content(item, stage="joining")
            size = {"16:9": (1280, 720), "9:16": (720, 1280), "1:1": (720, 720), "4:3": (960, 720), "3:4": (720, 960), "21:9": (1680, 720)}.get(ratio, (1280, 720))
            key = f"{item.user_id}/{uuid.uuid4().hex}.mp4"
            target = STORAGE / key
            try:
                await asyncio.to_thread(clip_joiner.join, clips, target, size=size, crossfade=0.15, trim_silence=True)
            except Exception:  # noqa: BLE001 - the plain join (moviepy) as a fallback
                from app.services.video_assembly_service import VideoAssemblyService

                final = clips[0] if len(clips) == 1 else await asyncio.to_thread(
                    VideoAssemblyService().assemble, clips, f"quick-{item.id}-{uuid.uuid4().hex[:8]}.mp4", resolution=size, crossfade=0
                )
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(final, target)
            self.db.refresh(item)
            if item.status != "working":
                target.unlink(missing_ok=True)
                return
            item.storage_key = key
            item.mime_type = "video/mp4"
            item.file_size_bytes = target.stat().st_size
            item.status = "done"
            content = dict(item.content)
            content["stage"] = "done"
            item.content = content
            self.db.commit()
        except Exception as exc:  # noqa: BLE001 - every failure is shown on the item
            self.db.rollback()
            item = self.db.get(QuickCreation, item_id)
            if item is not None and item.status == "working":
                item.status = "failed"
                message = exc.message if isinstance(exc, QuickCreateError) else str(exc)
                if isinstance(exc, (OpenRouterVideoError, TimeoutError)):
                    message = f"The video model could not make this: {message}"
                item.error_message = message[:1000] or "The video could not be made."
                content = dict(item.content or {})
                content["parts"] = [{**p, "status": "failed"} if p.get("status") == "making" else p for p in content.get("parts", [])]
                item.content = content
                self.db.commit()

    def _stopped(self, item: QuickCreation) -> bool:
        self.db.refresh(item)
        return item.status != "working"

    # ============================================================ short video
    def start_short_video(
        self,
        user: User,
        *,
        prompt: str,
        style: str,
        seconds: int,
        aspect_ratio: str,
        language: str,
        sound: bool,
        resolution: str = "",
    ) -> dict[str, Any]:
        from app.services import short_video_service as sv

        prompt = prompt.strip()
        if not prompt:
            raise QuickCreateError("Describe the video you want.")
        if len(prompt) > LIMITS["short_prompt"]:
            raise QuickCreateError(f"Keep the prompt under {LIMITS['short_prompt']} characters.")
        if style not in sv.STYLES:
            raise QuickCreateError("Choose one of the offered looks.")
        if seconds not in sv.LENGTHS:
            raise QuickCreateError(f"Choose a length of {sv.MAX_SECONDS} seconds or less.")
        if aspect_ratio not in sv.RATIOS:
            raise QuickCreateError("Choose one of the offered ratios.")
        if language not in sv.LANGUAGES:
            language = "English"
        self._check_daily(user, "short_video")
        running = (
            self.db.query(QuickCreation)
            .filter(QuickCreation.user_id == user.id, QuickCreation.kind == "short_video", QuickCreation.status == "working")
            .all()
        )
        self._expire_stale(running)
        if any(r.status == "working" for r in running):
            raise QuickCreateError("One short video is already being made. Please wait until it is ready, or stop it.", 409)

        item = QuickCreation(
            user_id=user.id,
            kind="short_video",
            status="working",
            title=_short(prompt, 80),
            prompt=prompt,
            model_id=sv.VIDEO_MODEL,
            settings={
                "style": style,
                "style_label": sv.STYLES[style]["label"],
                "seconds": seconds,
                "aspect_ratio": aspect_ratio,
                "language": language,
                "sound": bool(sound),
                "resolution": (resolution or "").strip()[:10],
            },
            content={"stage": "queued", "shots": []},
        )
        self.db.add(item)
        self.db.commit()
        return self.serialize(item)

    def run_short_video(self, item_id: int) -> None:
        """Make the short video (a background task with its own database session)."""
        from app.services.short_video_service import ShortVideoMaker

        asyncio.run(ShortVideoMaker(self.db, self).run(item_id))

    def stop_short_video(self, user: User, item_id: int) -> dict[str, Any]:
        """Stops a short video being made (the shots already sent to the video model still finish there)."""
        item = self._get(user, item_id)
        if item.kind != "short_video":
            raise QuickCreateError("Only a short video can be stopped.")
        if item.status == "working":
            item.status = "failed"
            item.error_message = "You stopped this video."
            content = dict(item.content or {})
            content["stopped"] = True
            item.content = content
            self.db.commit()
        return self.serialize(item)

    # ============================================================ audio
    async def create_audio(
        self,
        user: User,
        *,
        model_id: str,
        voice: str,
        text: str,
        instructions: str,
        speed: float,
        language: str,
    ) -> dict[str, Any]:
        models = {m["id"]: m for m in await qc.audio_models()}
        model = models.get(model_id)
        if model is None:
            raise QuickCreateError("Choose one of the offered voice models.")
        if voice not in model["voices"]:
            raise QuickCreateError("Choose one of this model's voices.")
        text = text.strip()
        if not text:
            raise QuickCreateError("Write the text to be spoken.")
        if len(text) > LIMITS["audio_text"]:
            raise QuickCreateError(f"Keep the text under {LIMITS['audio_text']} characters.")
        speed = min(max(float(speed or 1.0), 0.5), 2.0)
        instructions = instructions.strip()[:500]
        if language and model["instructions"]:
            instructions = f"Speak in {language}. {instructions}".strip()
        self._check_daily(user, "audio")

        pieces = split_text(text)
        results: list[tuple[bytes, str]] = []
        try:
            for piece in pieces:
                results.append(await qc.speak(model_id=model_id, text=piece, voice=voice, instructions=instructions, speed=speed))
        except qc.QuickCreateProviderError as exc:
            raise QuickCreateError(str(exc), 502) from exc

        if all(kind == "pcm" for _, kind in results):
            data, ext, mime = qc.join_pcm([d for d, _ in results]), ".wav", "audio/wav"
        elif len(results) == 1:
            data, ext, mime = results[0][0], ".mp3", "audio/mpeg"
        else:
            data, ext, mime = await asyncio.to_thread(_join_mp3, results), ".mp3", "audio/mpeg"

        item = QuickCreation(
            user_id=user.id,
            kind="audio",
            status="done",
            title=_short(text, 80),
            prompt=text,
            model_id=model_id,
            settings={"voice": voice, "instructions": instructions, "speed": speed, "language": language[:50]},
            storage_key=self._save(user.id, data, ext),
            mime_type=mime,
            file_size_bytes=len(data),
            content={"pieces": len(pieces)},
        )
        self.db.add(item)
        self.db.commit()
        return self.serialize(item)


_caps_cache: dict[str, Any] = {"at": None, "caps": {}}


async def video_capabilities() -> dict[str, dict[str, Any]]:
    """{model id: {resolutions, ratios, durations}} from OpenRouter's live video-model list (kept for 10 minutes)."""
    now = _now()
    if _caps_cache["at"] and now - _caps_cache["at"] < timedelta(minutes=10):
        return _caps_cache["caps"]
    caps: dict[str, dict[str, Any]] = {}
    try:
        for model in await OpenRouterVideoClient().list_models():
            caps[model.get("id")] = {
                "resolutions": model.get("supported_resolutions") or [],
                "ratios": model.get("supported_aspect_ratios") or [],
                "durations": [d for d in (model.get("supported_durations") or []) if isinstance(d, int)],
            }
    except Exception:  # noqa: BLE001 - the page then offers the usual choices
        return _caps_cache["caps"]
    _caps_cache.update(at=now, caps=caps)
    return caps


def short_video_options() -> dict[str, Any]:
    """What the Short video tool offers (the video model is fixed: Wan 3.0)."""
    from app.services import short_video_service as sv

    return {
        "model": sv.VIDEO_MODEL,
        "model_name": sv.VIDEO_MODEL_NAME,
        "styles": [{"id": k, "label": v["label"]} for k, v in sv.STYLES.items()],
        "lengths": sv.LENGTHS,
        "max_seconds": sv.MAX_SECONDS,
        "ratios": sv.RATIOS,
        "languages": sv.LANGUAGES,
    }


def _video_name(model_id: str) -> str:
    names = {
        "heygen/heygen-video-1": "HeyGen Video 1",
        "x-ai/grok-imagine-video-1.5-lite": "Grok Imagine Video 1.5 Lite",
        "black-forest-labs/flux-video-edit": "FLUX Video Edit",
        "minimax/hailuo-3-max": "Hailuo 3 Max",
        "alibaba/wan-3.0-prime": "Wan 3.0 Prime",
        "kwaivgi/kling-v3.0-std": "Kling 3.0",
    }
    return names.get(model_id, model_id.split("/")[-1])


def _join_mp3(results: list[tuple[bytes, str]]) -> bytes:
    """Several mp3 pieces -> one mp3 (moviepy)."""
    from moviepy import AudioFileClip, concatenate_audioclips

    work = Path(tempfile.mkdtemp(prefix="qc-audio-"))
    clips = []
    try:
        for i, (data, _) in enumerate(results):
            path = work / f"{i:02d}.mp3"
            path.write_bytes(data)
            clips.append(AudioFileClip(str(path)))
        joined = concatenate_audioclips(clips)
        out = work / "joined.mp3"
        joined.write_audiofile(str(out), codec="libmp3lame", logger=None)
        joined.close()
        return out.read_bytes()
    finally:
        for clip in clips:
            clip.close()
        shutil.rmtree(work, ignore_errors=True)