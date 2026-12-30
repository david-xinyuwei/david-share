"""Local-first question answering: d3.1-nano decides, Foundry Local or Microsoft Foundry answers."""
from __future__ import annotations

from .config import Config, load_config
from .router import Answer, LocalFirstRouter, PlaceFailed

__all__ = ["Answer", "Config", "LocalFirstRouter", "PlaceFailed", "load_config", "open_router"]


def open_router(config: Config | None = None) -> LocalFirstRouter:
    """Load the selector and the on-device model once; keep the returned object for the life of your program."""
    from .engines import CloudModel, OnDeviceModel
    from .selector import D3Selector

    config = config or load_config()
    return LocalFirstRouter(
        selector=D3Selector(config.selector_path, both_orders=config.selector_both_orders),
        on_device=OnDeviceModel(config.on_device_model, config.context_tokens),
        cloud=CloudModel(config.cloud_endpoint, config.cloud_deployment, config.cloud_effort),
        cutoff=config.cutoff,
    )
