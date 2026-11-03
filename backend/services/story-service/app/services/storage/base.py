
from abc import ABC, abstractmethod
from pathlib import Path
from typing import BinaryIO


class StorageBackend(ABC):
    """Common interface for local and cloud storage."""

    @abstractmethod
    def save(
        self,
        key: str,
        content: bytes,
        content_type: str | None = None,
    ) -> str:
        """Save content and return its storage key."""
        raise NotImplementedError

    @abstractmethod
    def read(self, key: str) -> bytes:
        """Read an object and return its bytes."""
        raise NotImplementedError

    @abstractmethod
    def delete(self, key: str) -> bool:
        """Delete an object. Return True if deleted."""
        raise NotImplementedError

    @abstractmethod
    def exists(self, key: str) -> bool:
        """Check whether an object exists."""
        raise NotImplementedError

    @abstractmethod
    def get_local_path(self, key: str) -> Path:
        """
        Return a local filesystem path.

        For cloud storage, implementations should download the
        object to a temporary local file.
        """
        raise NotImplementedError

    @abstractmethod
    def upload_file(
        self,
        key: str,
        file_path: str | Path,
        content_type: str | None = None,
    ) -> str:
        """Upload a local file and return its storage key."""
        raise NotImplementedError

    @abstractmethod
    def open(self, key: str) -> BinaryIO:
        """Open an object as a binary stream."""
        raise NotImplementedError
