"""The two places a question can be answered: Foundry Local on this computer, Microsoft Foundry in the cloud."""
from __future__ import annotations

import contextlib
import json
import logging
import os
import threading
from pathlib import Path

from .config import HOME


class OnDeviceModel:
    """A model from the Foundry Local catalog, run in this process. No server, no port, no network once it is downloaded."""

    def __init__(self, name: str, context_tokens: int = 8192, max_output_tokens: int = 1024):
        """name is one exact version, such as qwen3.5-4b-generic-cpu:3, or an alias, such as qwen3.5-4b: then Foundry Local picks
        the version for this computer. With a small GPU that is the GPU version, which leaves the selector too little GPU memory."""
        from foundry_local_sdk import Configuration, FoundryLocalManager

        if FoundryLocalManager.instance is None:
            FoundryLocalManager.initialize(Configuration(app_name="local_first_router", app_data_dir=str(HOME / "foundry-local")))
        self._manager = FoundryLocalManager.instance
        if "-cpu:" not in name:  # a CPU version runs without the execution providers for GPUs and NPUs, about 0.5 GB of downloads
            missing = [ep.name for ep in self._manager.discover_eps() if not ep.is_registered]
            if missing:
                self._manager.download_and_register_eps(missing)
        catalog = self._manager.catalog
        model = catalog.get_model_variant(name) if ":" in name else catalog.get_model(name)
        if model is None:
            raise RuntimeError(f"Foundry Local has no model called {name!r} for this computer")
        if not model.is_cached:
            model.download()
        self.name = model.id
        self._model = self._with_short_context(model, context_tokens)
        self._model.load()
        self._max_output_tokens = max_output_tokens

    def _with_short_context(self, model, tokens: int):
        """The same model files, registered in the local catalog with a shorter context.

        For every answer Foundry Local reserves memory for the longest context the model allows: 17 GB for the 262,144 tokens
        of Qwen3.5-4B, 0.5 GB for 8,192. The weights are hard links, so this takes no disk space and leaves the download as it is.
        """
        from foundry_local_sdk import CatalogType, ModelInfoBuilder

        source = next(Path(model.get_path()).rglob("genai_config.json")).parent
        settings = json.loads((source / "genai_config.json").read_text(encoding="utf-8"))
        if settings["model"]["context_length"] <= tokens:
            return model
        settings["model"]["context_length"] = settings["search"]["max_length"] = tokens
        target = HOME / "foundry-local" / "short-context" / f"{model.id.replace(':', '-')}-{tokens}"
        target.mkdir(parents=True, exist_ok=True)
        for file in source.iterdir():
            link = target / file.name
            if file.is_file() and file.suffix != ".dlverified" and file.name != "genai_config.json" and not link.exists():
                os.link(file, link)
        (target / "genai_config.json").write_text(json.dumps(settings), encoding="utf-8")
        info = ModelInfoBuilder().set_string_property("task", model.info.task)
        name, version = model.id.split(":")
        short_id, catalog = f"{name}-{tokens}:{version}", self._manager.get_catalog(CatalogType.LOCAL)
        if any(registered.id == short_id for registered in catalog.list_models()):
            catalog.unregister_model(short_id)  # a registration outlives the program that made it
        return catalog.register_model(target, short_id, info)

    def answer(self, question: str) -> str:
        from foundry_local_sdk import ChatSession, MessageItem, Request, RequestOptions, SearchOptions, TextItem, TextItemType

        options = RequestOptions(
            search=SearchOptions(temperature=0.0, max_output_tokens=self._max_output_tokens),
            # Qwen3.5-4B thinks aloud by default, which takes minutes on a CPU. Hard questions go to the cloud model instead.
            additional_options={"chat_template_kwargs": '{"enable_thinking": false}'},
        )
        with ChatSession(self._model) as session:
            session.set_options(options)
            session.set_streaming(True)
            with Request().add_item(MessageItem.user(question)) as request:
                with session.process_streaming_request(request) as stream:
                    text = "".join(i.text for i in stream if isinstance(i, TextItem) and i.type == TextItemType.DEFAULT)
        if not text.strip():
            raise RuntimeError(f"{self.name} returned no text")
        return text.strip()

    def close(self) -> None:
        if self._model.is_loaded:
            self._model.unload()
        self._manager.close()


class CloudModel:
    """A deployment in Microsoft Foundry, called with the signed-in user's Entra ID token. There is no key to store."""

    def __init__(self, endpoint: str, deployment: str, effort: str = "medium", timeout: float = 120):
        from azure.identity import DefaultAzureCredential, get_bearer_token_provider
        from openai import OpenAI

        # A failed sign-in arrives as an exception with the same text; the library would also print it.
        logging.getLogger("azure.identity").setLevel(logging.ERROR)
        credential = DefaultAzureCredential(exclude_managed_identity_credential=True)
        self._token = get_bearer_token_provider(credential, "https://cognitiveservices.azure.com/.default")
        self._client = OpenAI(base_url=endpoint.rstrip("/") + "/openai/v1/", api_key=self._token, timeout=timeout)
        self.name = deployment
        self.input_tokens = self.output_tokens = 0  # running totals, for watching the bill
        self._effort = effort

    def sign_in(self) -> None:
        """Get the token now, in the background, so that the first hard question does not wait for it. No question is sent. When
        this fails, the first hard question fails too and gives the reason."""

        def fetch():
            with contextlib.suppress(Exception):
                self._token()

        threading.Thread(target=fetch, daemon=True).start()

    def answer(self, question: str) -> str:
        # store=False: the service keeps no copy of the question for later retrieval.
        response = self._client.responses.create(
            model=self.name, input=question, reasoning={"effort": self._effort}, store=False
        )
        if response.usage:
            self.input_tokens += response.usage.input_tokens
            self.output_tokens += response.usage.output_tokens
        if response.status != "completed" or not response.output_text.strip():
            raise RuntimeError(f"{self.name} returned status {response.status!r} without a complete answer")
        return response.output_text.strip()

    def close(self) -> None:
        self._client.close()
