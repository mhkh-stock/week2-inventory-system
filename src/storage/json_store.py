"""JSON file persistence with atomic saves and graceful recovery."""

import json
import os
import tempfile

from src.exceptions import StorageError

EMPTY_STATE = {"products": [], "orders": [], "next_order_id": 1}


class JsonStore:
    """Loads/saves the whole inventory state as one JSON document.

    - Missing file  -> starts from an empty state.
    - Corrupt file  -> the bad file is preserved as ``<name>.corrupt``
      and the system starts empty instead of crashing.
    - Saves are atomic: data is written to a temp file in the same
      folder and moved over the target with os.replace(), so a crash
      mid-save can never leave a half-written data file.
    """

    def __init__(self, path):
        self._path = str(path)
        self.recovered_from_corruption = False

    @property
    def path(self):
        return self._path

    def load(self):
        if not os.path.exists(self._path):
            return dict(EMPTY_STATE)
        try:
            with open(self._path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
        except (json.JSONDecodeError, UnicodeDecodeError):
            backup = self._path + ".corrupt"
            os.replace(self._path, backup)
            self.recovered_from_corruption = True
            return dict(EMPTY_STATE)
        except OSError as exc:
            raise StorageError(f"Could not read data file: {exc}") from exc
        if not isinstance(data, dict) or "products" not in data:
            backup = self._path + ".corrupt"
            os.replace(self._path, backup)
            self.recovered_from_corruption = True
            return dict(EMPTY_STATE)
        data.setdefault("orders", [])
        data.setdefault("next_order_id", 1)
        return data

    def save(self, state):
        folder = os.path.dirname(os.path.abspath(self._path))
        os.makedirs(folder, exist_ok=True)
        try:
            fd, temp_path = tempfile.mkstemp(dir=folder, suffix=".tmp")
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(state, handle, indent=2)
            os.replace(temp_path, self._path)
        except OSError as exc:
            raise StorageError(f"Could not save data file: {exc}") from exc
