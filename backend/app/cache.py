"""JSON 파일 저장소. Qwen 결과(기한·금액 추출, 제목 번역)를 한 번만 만들고 재사용하기 위함."""
import json
import threading
from pathlib import Path


class JsonCache:
    def __init__(self, path: Path):
        self.path = path
        self._lock = threading.Lock()
        self._data: dict | None = None

    def _load(self) -> dict:
        if self._data is None:
            self._data = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {}
        return self._data

    def get(self, key: str):
        with self._lock:
            return self._load().get(key)

    def set(self, key: str, value) -> None:
        with self._lock:
            data = self._load()
            data[key] = value
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
            tmp.replace(self.path)
