from __future__ import annotations

import re
import tempfile
from pathlib import Path

from app.core.config import STORY_SERVICE_DIR
from app.services.storage import get_storage


class SceneVideoStorage:
    """Store scene videos and continuation frames using the configured backend.

    Video tools still need writable local paths while generating or assembling
    media. Those paths live in a temporary workspace; completed files are
    uploaded to the configured storage backend.
    """

    STORAGE_PREFIX = "scene-videos"

    def __init__(self) -> None:
        self.storage = get_storage()
        self.storage_dir = Path(
            tempfile.mkdtemp(prefix="cinemor-scene-videos-")
        ).resolve()

    @staticmethod
    def _safe_name(value: str) -> str:
        cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "_", value).strip("_")
        return cleaned or "file"

    def _relative_path(
        self,
        *,
        project_id: int,
        story_id: int,
        scene_id: int,
    ) -> Path:
        # IDs are numeric model identifiers; normalize them before using them
        # in an object key or local workspace path.
        project_id = int(project_id)
        story_id = int(story_id)
        scene_id = int(scene_id)
        if min(project_id, story_id, scene_id) < 0:
            raise ValueError("Storage identifiers cannot be negative.")

        return (
            Path(f"project_{project_id}")
            / f"story_{story_id}"
            / f"scene_{scene_id}"
        )

    def scene_directory(
        self,
        *,
        project_id: int,
        story_id: int,
        scene_id: int,
    ) -> Path:
        directory = (self.storage_dir / self._relative_path(
            project_id=project_id,
            story_id=story_id,
            scene_id=scene_id,
        )).resolve()

        if self.storage_dir not in directory.parents:
            raise ValueError("Invalid video storage path.")

        directory.mkdir(parents=True, exist_ok=True)
        return directory

    def video_path(
        self,
        *,
        project_id: int,
        story_id: int,
        scene_id: int,
        clip_id: int,
        extension: str = ".mp4",
    ) -> Path:
        if extension not in {".mp4", ".webm", ".mov"}:
            raise ValueError("Unsupported video extension.")

        if int(clip_id) < 0:
            raise ValueError("clip_id cannot be negative.")

        directory = self.scene_directory(
            project_id=project_id,
            story_id=story_id,
            scene_id=scene_id,
        )
        return directory / f"clip_{int(clip_id)}{extension}"

    def continuation_frame_path(
        self,
        *,
        project_id: int,
        story_id: int,
        scene_id: int,
        clip_id: int,
    ) -> Path:
        if int(clip_id) < 0:
            raise ValueError("clip_id cannot be negative.")

        directory = self.scene_directory(
            project_id=project_id,
            story_id=story_id,
            scene_id=scene_id,
        )
        return directory / f"clip_{int(clip_id)}_last_frame.png"

    def relative_key(self, path: Path) -> str:
        """Upload a generated local file and return its DB-compatible key.

        The database key remains relative to the scene-videos namespace,
        e.g. project_1/story_2/scene_3/clip_4.mp4.
        """
        resolved = Path(path).resolve()

        if self.storage_dir not in resolved.parents:
            raise ValueError("File is outside the video storage workspace.")

        if not resolved.is_file():
            raise FileNotFoundError(f"Generated video file not found: {resolved}")

        relative_key = resolved.relative_to(self.storage_dir).as_posix()
        object_key = f"{self.STORAGE_PREFIX}/{relative_key}"
        self.storage.save(object_key, resolved.read_bytes())
        return relative_key

    def exists(self, relative_key: str) -> bool:
        return self.storage.exists(self._object_key(relative_key))

    def resolve_path(self, relative_key: str) -> Path:
        """Return a local readable path, downloading from remote storage if needed."""
        return Path(self.storage.get_local_path(self._object_key(relative_key)))

    def read_bytes(self, relative_key: str) -> bytes:
        return self.storage.read(self._object_key(relative_key))

    def delete(self, relative_key: str) -> None:
        self.storage.delete(self._object_key(relative_key))

    def _object_key(self, relative_key: str) -> str:
        normalized = Path(relative_key)
        if normalized.is_absolute() or ".." in normalized.parts:
            raise ValueError("Invalid video storage key.")
        key = normalized.as_posix().lstrip("/")
        if not key or key == ".":
            raise ValueError("Video storage key cannot be empty.")
        return f"{self.STORAGE_PREFIX}/{key}"
