"""Shared lazy loader for the project's spaCy model."""

from threading import Lock

import spacy
from spacy.language import Language

_model: Language | None = None
_model_lock = Lock()


def get_nlp() -> Language:
    """Load en_core_web_lg once, on first use."""
    global _model
    if _model is None:
        with _model_lock:
            if _model is None:
                _model = spacy.load("en_core_web_lg")
    return _model
