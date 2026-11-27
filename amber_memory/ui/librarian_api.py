"""The Librarian in the Control UI (mixed into backend.Backend)."""

import os

from ..owner import OwnerActionError
from .librarian.service import Librarian, read_text_file


class LibrarianApi:
    def _librarian(self) -> Librarian:
        if self._librarian_obj is None:
            self._librarian_obj = Librarian(self._paths)
        return self._librarian_obj

    def librarian_chat(self, message) -> dict:
        self._require_healthy()
        return self._librarian().chat(message)

    def librarian_clear(self) -> dict:
        self._librarian().clear()
        return {"cleared": True}

    def librarian_import(self) -> dict:
        """Asks the owner to pick a .txt or .md file, then proposes memories from it."""
        self._require_healthy()
        path = self._pick_file()
        if not path:
            return {"cancelled": True}
        if not path.lower().endswith((".txt", ".md")):
            raise OwnerActionError("Choose a .txt or .md file.")
        result = self._librarian().import_text(read_text_file(path), os.path.basename(path))
        result["file"] = os.path.basename(path)
        return result

    def _pick_file(self):
        import webview
        chosen = webview.windows[0].create_file_dialog(
            webview.FileDialog.OPEN, allow_multiple=False,
            file_types=("Text files (*.txt;*.md)", "All files (*.*)"))
        if not chosen:
            return None
        return chosen[0] if isinstance(chosen, (list, tuple)) else chosen
