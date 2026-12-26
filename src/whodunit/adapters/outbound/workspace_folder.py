import hashlib
import json
import shutil
import tempfile
import threading
from collections import defaultdict
from collections.abc import Callable, Mapping
from pathlib import Path


class ContentAddressedFolder:
    def __init__(self, root: Path) -> None:
        self._root = root
        self._guard = threading.Lock()
        self._locks: dict[str, threading.Lock] = defaultdict(threading.Lock)

    def get_or_build(self, inputs: Mapping[str, str], artifact: str, build: Callable[[Path], None]) -> Path:
        key = hashlib.sha256(json.dumps(dict(inputs), sort_keys=True).encode()).hexdigest()[:32]
        folder = self._root / key
        with self._guard:
            lock = self._locks[key]
        with lock:
            if not (folder / artifact).is_file():
                self._build(inputs, folder, build)
        return folder / artifact

    def _build(self, inputs: Mapping[str, str], folder: Path, build: Callable[[Path], None]) -> None:
        self._root.mkdir(parents=True, exist_ok=True, mode=0o700)
        draft = Path(tempfile.mkdtemp(prefix="draft-", dir=self._root))
        try:
            for name, text in inputs.items():
                (draft / name).write_text(text)
            build(draft)
            shutil.rmtree(folder, ignore_errors=True)
            draft.rename(folder)
        finally:
            shutil.rmtree(draft, ignore_errors=True)
