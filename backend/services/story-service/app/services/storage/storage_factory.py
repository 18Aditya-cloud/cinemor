
from functools import lru_cache

from app.core.config import settings
from app.services.storage.base import StorageBackend
from app.services.storage.local_storage import LocalStorage


@lru_cache(maxsize=1)
def get_storage() -> StorageBackend:
    """
    Return the configured storage backend.

    Local development:
        STORAGE_BACKEND=local

    Production:
        STORAGE_BACKEND=gcs
    """

    backend = settings.STORAGE_BACKEND.lower().strip()

    if backend == "local":
        return LocalStorage()

    if backend == "gcs":
        # Import only when GCS is actually selected.
        # Local development does not require GCS initialization.
        from app.services.storage.gcs_storage import GCSStorage

        return GCSStorage()

    raise ValueError(
        f"Unsupported storage backend: {backend}. "
        "Supported values are 'local' and 'gcs'."
    )
