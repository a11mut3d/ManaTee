from __future__ import annotations

import argparse

import uvicorn

from .config import get_settings
from .provider import (
    EXTERNAL,
    MODES,
    apply_provider,
    can_prompt,
    choose_provider_interactive,
    get_provider,
)


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="manatee",
        description="ManaTee — untrusted LLM proxy PoC",
    )
    p.add_argument(
        "--mode",
        choices=MODES,
        help="upstream: local (Ollama) or external (OpenAI-compatible API)",
    )
    p.add_argument("--base-url", help="external base URL, e.g. https://api.example.com/v1")
    p.add_argument("--api-key", help="external API key")
    p.add_argument("--model", help="model name on the chosen upstream")
    p.add_argument(
        "--no-prompt",
        action="store_true",
        help="never ask interactively (use env/.env as-is)",
    )
    return p.parse_args()


def _select_provider(args: argparse.Namespace):
    if args.mode:
        return apply_provider(
            args.mode,
            base_url=args.base_url,
            api_key=args.api_key,
            model=args.model,
        )

    if args.base_url or args.api_key or args.model:
        # без явного режима подразумеваем внешний апстрим
        return apply_provider(
            EXTERNAL,
            base_url=args.base_url,
            api_key=args.api_key,
            model=args.model,
        )

    if not args.no_prompt and can_prompt():
        return choose_provider_interactive()

    return get_provider()


def main() -> None:
    args = _parse_args()
    provider = _select_provider(args)
    s = get_settings()

    print("=" * 72)
    print("ManaTee — untrusted LLM proxy PoC")
    print(f"  upstream : {provider.label}")
    print(f"  endpoint : {provider.chat_completions_url()}")
    print(f"  model    : {provider.model}")
    print(f"  listen   : {s.host}:{s.port}")
    print(f"  admin UI : http://127.0.0.1:{s.port}/admin/ui")
    print(f"  admin tok: {s.admin_token}")
    print("=" * 72)
    uvicorn.run("manatee.app:app", host=s.host, port=s.port, log_level=s.log_level)


if __name__ == "__main__":
    main()
