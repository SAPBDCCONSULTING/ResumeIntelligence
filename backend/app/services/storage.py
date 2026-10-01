import uuid
from pathlib import Path

from app.config import get_settings

_settings = get_settings()


class StorageBackend:
    def save(self, filename: str, content: bytes) -> str:
        raise NotImplementedError

    def path(self, key: str) -> Path:
        raise NotImplementedError


class LocalStorageBackend(StorageBackend):
    def __init__(self, base_dir: str) -> None:
        self.base = Path(base_dir)
        self.base.mkdir(parents=True, exist_ok=True)

    def save(self, filename: str, content: bytes) -> str:
        safe = filename.replace("/", "_").replace("\\", "_")
        key = f"{uuid.uuid4().hex}/{safe}"
        target = self.base / key
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        return key

    def path(self, key: str) -> Path:
        return self.base / key


def get_storage() -> StorageBackend:
    return LocalStorageBackend(_settings.storage_dir)
