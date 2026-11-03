
import mimetypes
import tempfile

from pathlib import Path
from typing import BinaryIO

from google.cloud import storage
from google.api_core.exceptions import NotFound

from app.core.config import settings
from app.services.storage.base import StorageBackend


class GCSStorage(StorageBackend):
    """Google Cloud Storage implementation."""

    def __init__(self) -> None:
        if not settings.GCS_BUCKET_NAME:
            raise ValueError(
                "GCS_BUCKET_NAME must be configured when "
                "STORAGE_BACKEND=gcs."
            )

        self.client = storage.Client(
            project=settings.GCS_PROJECT_ID or None
        )

        self.bucket = self.client.bucket(
            settings.GCS_BUCKET_NAME
        )

        # Verify that the bucket exists and is accessible.
        if not self.bucket.exists():
            raise ValueError(
                f"GCS bucket does not exist or is inaccessible: "
                f"{settings.GCS_BUCKET_NAME}"
            )

        self._temp_dir = Path(
            tempfile.gettempdir()
        ) / "cinemor-gcs"

        self._temp_dir.mkdir(
            parents=True,
            exist_ok=True,
        )

    @staticmethod
    def _normalize_key(key: str) -> str:
        """Normalize and validate GCS object keys."""

        if not key or not key.strip():
            raise ValueError(
                "Storage key cannot be empty."
            )

        normalized = key.replace("\\", "/").lstrip("/")

        parts = normalized.split("/")

        if ".." in parts:
            raise ValueError(
                "Storage key cannot contain parent-directory traversal."
            )

        return normalized

    def _get_blob(self, key: str):
        """Return the GCS blob for a storage key."""

        return self.bucket.blob(
            self._normalize_key(key)
        )

    def save(
        self,
        key: str,
        content: bytes,
        content_type: str | None = None,
    ) -> str:
        """Upload bytes to GCS."""

        blob = self._get_blob(key)

        if content_type is None:
            content_type = (
                mimetypes.guess_type(key)[0]
                or "application/octet-stream"
            )

        blob.upload_from_string(
            content,
            content_type=content_type,
        )

        return self._normalize_key(key)

    def read(self, key: str) -> bytes:
        """Download an object as bytes."""

        blob = self._get_blob(key)

        try:
            return blob.download_as_bytes()
        except NotFound as exc:
            raise FileNotFoundError(
                f"GCS object not found: {key}"
            ) from exc

    def delete(self, key: str) -> bool:
        """Delete an object from GCS."""

        blob = self._get_blob(key)

        try:
            blob.delete()
            return True
        except NotFound:
            return False

    def exists(self, key: str) -> bool:
        """Check whether an object exists in GCS."""

        return self._get_blob(key).exists()

    def get_local_path(self, key: str) -> Path:
        """
        Download a GCS object to a local temporary path.

        Useful for MoviePy, FFmpeg and frame extraction.

        Note: The caller is responsible for cleaning up the
        temporary file after processing.
        """

        blob = self._get_blob(key)

        if not blob.exists():
            raise FileNotFoundError(
                f"GCS object not found: {key}"
            )

        # Use a unique temporary filename to prevent
        # collisions between concurrent generation jobs.
        suffix = Path(key).suffix

        with tempfile.NamedTemporaryFile(
            prefix="cinemor_",
            suffix=suffix,
            dir=self._temp_dir,
            delete=False,
        ) as temporary_file:
            local_path = Path(temporary_file.name)

        try:
            blob.download_to_filename(
                str(local_path)
            )
        except Exception:
            local_path.unlink(missing_ok=True)
            raise

        return local_path

    def upload_file(
        self,
        key: str,
        file_path: str | Path,
        content_type: str | None = None,
    ) -> str:
        """Upload an existing local file to GCS."""

        source_path = Path(file_path)

        if not source_path.is_file():
            raise FileNotFoundError(
                f"Source file not found: {source_path}"
            )

        blob = self._get_blob(key)

        if content_type is None:
            content_type = (
                mimetypes.guess_type(source_path.name)[0]
                or "application/octet-stream"
            )

        blob.upload_from_filename(
            str(source_path),
            content_type=content_type,
        )

        return self._normalize_key(key)

    def open(self, key: str) -> BinaryIO:
        """
        Return a binary stream containing the object.

        Downloads into memory before returning the stream.
        For large video files, prefer get_local_path().
        """

        import io

        return io.BytesIO(
            self.read(key)
        )
