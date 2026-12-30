"""Local-first question answering: d3.1-nano decides, Foundry Local or Microsoft Foundry answers."""
from __future__ import annotations

from .config import Config, load_config
from .router import Answer, LocalFirstRouter, PlaceFailed

__all__ = ["Answer", "Config", "LocalFirstRouter", "PlaceFailed", "load_config", "open_router"]


def open_router(config: Config | None = None, sign_in: bool = True) -> LocalFirstRouter:
    """Load the selector and the on-device model once; keep the returned object for the life of your program.

    Meanwhile the token for the cloud model is fetched, so that the first hard question does not wait for it. sign_in=False leaves
    that out, for a program that asks every question with keep_on_device=True.
    """
    from .engines import CloudModel, OnDeviceModel
    from .selector import SelectorProcess

    config = config or load_config()
    cloud = CloudModel(config.cloud_endpoint, config.cloud_deployment, config.cloud_effort)
    if sign_in:
        cloud.sign_in()
    selector = SelectorProcess(config.selector_path, config.selector_both_orders)
    try:
        on_device = OnDeviceModel(config.on_device_model, config.context_tokens)  # the selector loads in the meantime
        selector.wait_until_loaded()
    except BaseException:
        selector.close()
        raise
    return LocalFirstRouter(selector, on_device, cloud, config.cutoff)
