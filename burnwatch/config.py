"""Explicit configuration objects for the modular monolith.

These are the contract the web layer, worker, CLI, and tests should share.
The legacy module-level globals in ``conformal`` remain for compatibility
while call sites migrate.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ScoringConfig:
    model: str
    corpus: str
    device: str
    binoculars: bool = False
    fastdetect: bool = False
    budgets: tuple[int, ...] = (128, 256, 512, 1024)
    min_tokens: int = 32

    def as_dict(self) -> dict[str, Any]:
        return {
            "model": self.model,
            "corpus": self.corpus,
            "device": self.device,
            "binoculars": self.binoculars,
            "fastdetect": self.fastdetect,
            "budgets": list(self.budgets),
            "min_tokens": self.min_tokens,
        }


@dataclass(frozen=True)
class CalibrationSpec:
    m: int
    n_dev: int
    corpus: str
    model: str

    def as_dict(self) -> dict[str, Any]:
        return {"m": self.m, "n_dev": self.n_dev, "corpus": self.corpus,
                "model": self.model}


@dataclass(frozen=True)
class ScreenRequest:
    text: str
    alpha: float
    construction: str = "both"
    source: str = "paste"
    sampling: str = "prefix"
    sampling_seed: int | None = None
    window_words: int = 900
    file_name: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {"alpha": self.alpha, "construction": self.construction,
                "source": self.source, "sampling": self.sampling,
                "sampling_seed": self.sampling_seed,
                "window_words": self.window_words}


@dataclass
class ScreenReport:
    construction: str
    alpha: float
    m: int
    data: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {"construction": self.construction, "alpha": self.alpha,
                "m": self.m, **self.data}
