"""Judge the question here, then answer it here or in the cloud. A failure is reported, never answered by the other side."""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Protocol


class Selector(Protocol):
    def p_cloud(self, question: str) -> float: ...

    def close(self) -> None: ...


class Engine(Protocol):
    name: str

    def answer(self, question: str) -> str: ...

    def close(self) -> None: ...


@dataclass(frozen=True)
class Answer:
    text: str
    place: str  # "on_device" or "cloud"
    model: str
    p_cloud: float | None  # None when the caller kept the question on the device
    selector_seconds: float
    answer_seconds: float


class PlaceFailed(RuntimeError):
    """The chosen place could not answer. `place` says which one; the other place was not asked."""

    def __init__(self, place: str, p_cloud: float | None, cause: Exception):
        self.place, self.p_cloud = place, p_cloud
        where = "the on-device model" if place == "on_device" else "the cloud model"
        super().__init__(f"{where} was chosen and could not answer: {cause}")


class LocalFirstRouter:
    def __init__(self, selector: Selector, on_device: Engine, cloud: Engine, cutoff: float):
        if not 0 < cutoff < 1:
            raise ValueError("cutoff must be between 0 and 1")
        self.selector, self.on_device, self.cloud, self.cutoff = selector, on_device, cloud, cutoff

    def ask(self, question: str, keep_on_device: bool = False) -> Answer:
        """keep_on_device=True never contacts the cloud, whatever the selector would have said."""
        if not question.strip():
            raise ValueError("the question is empty")
        started = time.perf_counter()
        p_cloud = None if keep_on_device else self.selector.p_cloud(question)
        judged = time.perf_counter()
        place = "cloud" if p_cloud is not None and p_cloud >= self.cutoff else "on_device"
        engine = self.cloud if place == "cloud" else self.on_device
        try:
            text = engine.answer(question)
        except Exception as cause:
            raise PlaceFailed(place, p_cloud, cause) from cause
        return Answer(text, place, engine.name, p_cloud, judged - started, time.perf_counter() - judged)

    def close(self) -> None:
        for part in (self.selector, self.on_device, self.cloud):
            part.close()
