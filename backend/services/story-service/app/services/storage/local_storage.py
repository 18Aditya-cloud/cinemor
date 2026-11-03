
import shutil
from pathlib import Path
from typing import BinaryIO

from app.core.config import STORY_SERVICE_DIR, settings
from app.services.storage.base import StorageBackend


class LocalStorage(StorageBackend):
    """Local filesystem storage implementation."""

    def __init__(self) -> None:
        configured_root = Path(settings.LOCAL_STORAGE_ROOT)

        if configured_root.is_absolute():
            self.root = configured_root.resolve()
        else:
            self.root = (
                STORY_SERVICE_DIR / configured_root
            ).resolve()

        self.root.mkdir(parents=True, exist_ok=True)

    def _resolve_key(self, key: str) -> Path:
        """Resolve and validate a storage key."""

        if not key or not key.strip():
            raise ValueError("Storage key cannot be empty.")

        # Storage keys always use forward slashes.
        normalized_key = key.replace("\\", "/")

        relative_path = Path(normalized_key)

        if relative_path.is_absolute():
            raise ValueError(
                "Absolute paths are not valid storage keys."
            )

        if ".." in relative_path.parts:
            raise ValueError(
                "Storage key cannot contain parent-directory traversal."
            )

        file_path = (self.root / relative_path).resolve()

        # Ensure the resolved path remains inside storage root.
        try:
            file_path.relative_to(self.root)
        except ValueError as exc:
            raise ValueError(
                "Storage key points outside the storage directory."
            ) from exc

        return file_path

    def save(
        self,
        key: str,
        content: bytes,
        content_type: str | None = None,
    ) -> str:
        """Save bytes to local storage."""

        file_path = self._resolve_key(key)

        file_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        file_path.write_bytes(content)

        return key.replace("\\", "/")

    def read(self, key: str) -> bytes:
        """Read a file from local storage."""

        file_path = self._resolve_key(key)

        if not file_path.is_file():
            raise FileNotFoundError(
                f"Storage object not found: {key}"
            )

        return file_path.read_bytes()

    def delete(self, key: str) -> bool:
        """Delete a local storage object."""

        file_path = self._resolve_key(key)

        if not file_path.is_file():
            return False

        file_path.unlink()

        return True

    def exists(self, key: str) -> bool:
        """Check whether a local storage object exists."""

        file_path = self._resolve_key(key)

        return file_path.is_file()

    def get_local_path(self, key: str) -> Path:
        """Return the actual local filesystem path."""

        return self._resolve_key(key)

    def upload_file(
        self,
        key: str,
        file_path: str | Path,
        content_type: str | None = None,
    ) -> str:
        """Copy an existing local file into storage."""

        source_path = Path(file_path)

        if not source_path.is_file():
            raise FileNotFoundError(
                f"Source file not found: {source_path}"
            )

        destination_path = self._resolve_key(key)

        destination_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        shutil.copy2(
            source_path,
            destination_path,
        )

        return key.replace("\\", "/")

    def open(self, key: str) -> BinaryIO:
        """Open a local storage object in binary-read mode."""

        file_path = self._resolve_key(key)

        if not file_path.is_file():
            raise FileNotFoundError(
                f"Storage object not found: {key}"
            )

        return file_path.open("rb")
