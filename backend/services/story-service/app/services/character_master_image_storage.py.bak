
import re
import uuid
from pathlib import Path

from fastapi import UploadFile

from app.services.storage.local_storage import LocalStorage
from app.services.storage.storage_factory import get_storage


class CharacterMasterImageStorage:
    """Store character master images locally or in Google Cloud Storage."""

    PREFIX = "character-master-images"

    ALLOWED_MIME_TYPES = {
        "image/png": ".png",
        "image/jpeg": ".jpg",
        "image/webp": ".webp",
    }

    MAX_FILE_SIZE = 15 * 1024 * 1024

    def __init__(self, storage_dir: str | None = None) -> None:
        self.backend = get_storage()

        # Keep this property as a Path because existing application
        # routes and deletion services depend on it.
        if storage_dir:
            self.storage_dir = Path(storage_dir).resolve()
        elif isinstance(self.backend, LocalStorage):
            self.storage_dir = (
                self.backend.root / self.PREFIX
            ).resolve()
        else:
            # Compatibility path for existing local-path consumers.
            # GCS files are NOT written here.
            self.storage_dir = (
                self.backend.root / self.PREFIX
            ).resolve()

    @staticmethod
    def _safe_segment(value: str) -> str:
        value = re.sub(
            r"[^a-zA-Z0-9_-]",
            "_",
            value,
        )
        return value[:80] or "unknown"

    def _object_key(self, storage_key: str) -> str:
        normalized = storage_key.replace("\\", "/").lstrip("/")
        parts = normalized.split("/")

        if not normalized or ".." in parts:
            raise ValueError("Invalid character image storage key.")

        return f"{self.PREFIX}/{normalized}"

    def save_bytes(
        self,
        *,
        image_bytes: bytes,
        project_id: int,
        story_id: int,
        character_id: int,
        image_type: str,
        extension: str,
    ) -> tuple[str | None, str]:
        if not image_bytes:
            raise ValueError("Image content cannot be empty.")

        if len(image_bytes) > self.MAX_FILE_SIZE:
            raise ValueError("Image size exceeds the 15 MB limit.")

        if extension not in {".png", ".jpg", ".webp"}:
            raise ValueError("Unsupported image extension.")

        directory = (
            Path(str(project_id))
            / str(story_id)
            / str(character_id)
            / self._safe_segment(image_type)
        )

        filename = f"{uuid.uuid4().hex}{extension}"
        storage_key = (directory / filename).as_posix()

        content_type = {
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".webp": "image/webp",
        }[extension]

        self.backend.save(
            self._object_key(storage_key),
            image_bytes,
            content_type=content_type,
        )

        local_path = None

        if isinstance(self.backend, LocalStorage):
            local_path = str(
                self.storage_dir / storage_key
            )

        return local_path, storage_key

    async def save_upload(
        self,
        *,
        upload: UploadFile,
        project_id: int,
        story_id: int,
        character_id: int,
        image_type: str,
    ) -> tuple[str | None, str, bytes]:
        extension = self.ALLOWED_MIME_TYPES.get(
            upload.content_type or ""
        )

        if extension is None:
            raise ValueError(
                "Only PNG, JPEG, and WebP images are supported."
            )

        image_bytes = await upload.read(
            self.MAX_FILE_SIZE + 1
        )

        if len(image_bytes) > self.MAX_FILE_SIZE:
            raise ValueError(
                "Image size exceeds the 15 MB limit."
            )

        path, storage_key = self.save_bytes(
            image_bytes=image_bytes,
            project_id=project_id,
            story_id=story_id,
            character_id=character_id,
            image_type=image_type,
            extension=extension,
        )

        return path, storage_key, image_bytes

    def read_bytes(self, storage_key: str) -> bytes:
        return self.backend.read(
            self._object_key(storage_key)
        )

    def get_local_path(self, storage_key: str) -> Path:
        return self.backend.get_local_path(
            self._object_key(storage_key)
        )

    def delete_file(self, storage_key: str) -> bool:
        return self.backend.delete(
            self._object_key(storage_key)
        )

    def exists(self, storage_key: str) -> bool:
        return self.backend.exists(
            self._object_key(storage_key)
        )
