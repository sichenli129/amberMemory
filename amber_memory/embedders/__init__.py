"""Embedders for amber memory meaning search.

memory_system/ stays standard-library only and defines the embedder
contract (memory_system/retrieval/vectors.py). Everything that needs a model or an
SDK lives here, behind that contract:

- presets.py  the known models and their stored keys
- api.py      OpenAI-compatible HTTP APIs (DashScope, SiliconFlow, Gemini)
- local.py    a model on this PC (sentence-transformers), lazy-loaded
- config.py   the owner's choice (embedder.json) and API keys

The memory server (M2) loads the chosen embedder once, in a background thread.
"""

from .config import EmbedderChoice, build_embedder, read_choice, write_choice
from .presets import PRESETS, Preset, get_preset

__all__ = ["EmbedderChoice", "PRESETS", "Preset", "build_embedder", "get_preset",
           "read_choice", "write_choice"]
