from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from typing import Mapping

from .config import get_settings

LOCAL = "local"
EXTERNAL = "external"
MODES = (LOCAL, EXTERNAL)


@dataclass(frozen=True)
class Provider:
    mode: str
    base_url: str
    model: str
    api_key: str = ""
    headers: Mapping[str, str] = field(default_factory=dict)

    @property
    def is_local(self) -> bool:
        return self.mode == LOCAL

    @property
    def label(self) -> str:
        return "Ollama (local)" if self.is_local else "external OpenAI-compatible"

    def chat_completions_url(self) -> str:
        base = self.base_url.strip().rstrip("/")
        if base.endswith("/chat/completions"):
            return base
        if base.endswith("/v1"):
            return base + "/chat/completions"
        if base.endswith("/v1beta") or base.endswith("/openai"):
            return base + "/chat/completions"
        return base + "/v1/chat/completions"

    def request_headers(self) -> dict[str, str]:
        out: dict[str, str] = dict(self.headers)
        if self.api_key:
            out.setdefault("Authorization", f"Bearer {self.api_key}")
        return out


def get_provider() -> Provider:
    s = get_settings()
    mode = (s.upstream_mode or LOCAL).strip().lower()
    if mode not in MODES:
        mode = LOCAL

    if mode == LOCAL:
        return Provider(
            mode=LOCAL,
            base_url=s.ollama_url,
            model=s.default_model,
        )

    return Provider(
        mode=EXTERNAL,
        base_url=s.external_base_url,
        model=s.external_model,
        api_key=s.external_api_key,
        headers=s.external_headers,
    )


def apply_provider(
    mode: str,
    *,
    base_url: str | None = None,
    api_key: str | None = None,
    model: str | None = None,
    headers: Mapping[str, str] | None = None,
) -> Provider:
    """Переопределяет апстрим во время выполнения и сбрасывает кэш настроек."""
    mode = (mode or LOCAL).strip().lower()
    if mode not in MODES:
        raise ValueError(f"unknown upstream mode: {mode!r}")

    os.environ["PROXY_UPSTREAM_MODE"] = mode
    if base_url is not None:
        os.environ["PROXY_EXTERNAL_BASE_URL"] = base_url
    if api_key is not None:
        os.environ["PROXY_EXTERNAL_API_KEY"] = api_key
    if model is not None:
        os.environ["PROXY_EXTERNAL_MODEL"] = model
    if headers is not None:
        import json

        os.environ["PROXY_EXTERNAL_HEADERS"] = json.dumps(dict(headers))

    get_settings.cache_clear()
    return get_provider()


def _ask(prompt: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    try:
        answer = input(f"{prompt}{suffix}: ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        raise SystemExit(130)
    return answer or default


def choose_provider_interactive() -> Provider:
    """Меню выбора апстрима при старте. Возвращает применённого провайдера."""
    s = get_settings()
    print()
    print("Выбери апстрим:")
    print(f"  1) Локальная модель (Ollama) — {s.ollama_url} / {s.default_model}")
    print(f"  2) Внешняя модель (OpenAI-совместимый API) — {s.external_model}")
    print("  0) Оставить как есть (из .env)")
    choice = _ask("выбор", "1")

    if choice in ("0", ""):
        return get_provider()

    if choice == "1":
        return apply_provider(LOCAL)

    if choice != "2":
        print(f"неизвестный выбор {choice!r} — остаюсь на локальной модели")
        return apply_provider(LOCAL)

    base_url = _ask("base URL", s.external_base_url or "https://api.openai.com/v1")
    api_key = _ask(
        f"api key{' (Enter — оставить текущий)' if s.external_api_key else ''}",
        s.external_api_key,
    )
    model = _ask("model", s.external_model or "gpt-4o-mini")

    if not api_key:
        print("! api key пустой — внешний API может ответить 401")

    return apply_provider(
        EXTERNAL,
        base_url=base_url,
        api_key=api_key,
        model=model,
    )


def can_prompt() -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty()
