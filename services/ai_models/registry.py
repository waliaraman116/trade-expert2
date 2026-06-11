"""Model registry: load/activate model versions, shadow + canary support.

In production, artifacts live in S3 and metadata in model_versions (Postgres).
Here we keep an in-process registry with the same lifecycle semantics.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .confidence import ConfidenceModel, HeuristicConfidence


@dataclass
class RegisteredModel:
    model: ConfidenceModel
    is_active: bool = False
    is_shadow: bool = False
    metrics: dict = field(default_factory=dict)


class ModelRegistry:
    def __init__(self) -> None:
        self._models: dict[str, RegisteredModel] = {}

    def register(self, model: ConfidenceModel, *, active: bool = False,
                 shadow: bool = False, metrics: dict | None = None) -> str:
        key = f"{model.name}:{model.version}"
        self._models[key] = RegisteredModel(model, active, shadow, metrics or {})
        if active:  # ensure single active per name
            for k, rm in self._models.items():
                if k != key and rm.model.name == model.name:
                    rm.is_active = False
        return key

    def active(self, name: str) -> Optional[ConfidenceModel]:
        for rm in self._models.values():
            if rm.model.name == name and rm.is_active:
                return rm.model
        return None

    def shadows(self, name: str) -> list[ConfidenceModel]:
        return [rm.model for rm in self._models.values()
                if rm.model.name == name and rm.is_shadow]

    def activate(self, key: str) -> None:
        target = self._models[key]
        for k, rm in self._models.items():
            if rm.model.name == target.model.name:
                rm.is_active = (k == key)
                rm.is_shadow = False


def default_registry() -> ModelRegistry:
    reg = ModelRegistry()
    reg.register(HeuristicConfidence(), active=True,
                 metrics={"note": "dependency-free baseline"})
    return reg
