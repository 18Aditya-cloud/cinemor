
import re
import uuid
from pathlib import Path

from app.services.storage import get_storage
from app.services.storage.local_storage import LocalStorage


class SceneSketchStorage:
    """Store generated and uploaded scene-sketch images."""

    MAX_FILE_SIZE = 15 * 1024 * 1024
    ALLOWED_EXTENSIONS = {".png", ".jpg", ".webp"}
    PREFIX = "scene-sketches"

    def __init__(self, storage_dir: str | None = None) -> None:
        self.backend = get_storage()

        if storage_dir:
            self.storage_dir = Path(storage_dir).resolve()
        elif isinstance(self.backend, LocalStorage):
            self.storage_dir = self.backend.root / self.PREFIX
        else:
            # Compatibility for existing code that expects storage_dir.
            self.storage_dir = self.backend.root / self.PREFIX

        self.storage_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _safe_segment(value: str) -> str:
        value = re.sub(r"[^a-zA-Z0-9_-]", "_", value)
        return value[:80] or "unknown"

    def _object_key(self, storage_key: str) -> str:
        normalized = storage_key.replace("\\", "/").strip("/")
        parts = normalized.split("/")

        if not normalized or any(
            part in {"", ".", ".."} for part in parts
        ):
            raise ValueError("Invalid storage key.")

        return f"{self.PREFIX}/{normalized}"

    def save_bytes(
        self,
        *,
        image_bytes: bytes,
        project_id: int,
        story_id: int,
        scene_id: int,
        sketch_number: int,
        version: int,
        extension: str,
    ) -> tuple[str | None, str]:
        if not image_bytes:
            raise ValueError("Image content cannot be empty.")

        if len(image_bytes) > self.MAX_FILE_SIZE:
            raise ValueError("Image size exceeds the 15 MB limit.")

        extension = extension.lower()
        if extension not in self.ALLOWED_EXTENSIONS:
            raise ValueError("Unsupported image extension.")

        directory = (
            Path(str(project_id))
            / str(story_id)
            / str(scene_id)
            / self._safe_segment(
                f"sketch-{sketch_number}-v{version}"
            )
        )

        filename = f"{uuid.uuid4().hex}{extension}"
        storage_key = (directory / filename).as_posix()

        content_type = {
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".webp": "image/webp",
        }[extension]

        object_key = self._object_key(storage_key)

        self.backend.save(
            object_key,
            image_bytes,
            content_type=content_type,
        )

        local_path = None
        if isinstance(self.backend, LocalStorage):
            local_path = str(self.backend.get_local_path(object_key))

        return local_path, storage_key

    def read_bytes(self, storage_key: str) -> bytes:
        return self.backend.read(self._object_key(storage_key))

    def get_local_path(self, storage_key: str) -> Path:
        return self.backend.get_local_path(
            self._object_key(storage_key)
        )

    def exists(self, storage_key: str) -> bool:
        return self.backend.exists(self._object_key(storage_key))

    def delete_file(self, storage_key: str) -> bool:
        return self.backend.delete(self._object_key(storage_key))
