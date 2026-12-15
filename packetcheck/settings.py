"""Settings come from a .env file in the folder you run from (see .env.example)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

GEMINI_OPENAI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"


def _load_dotenv() -> None:
    try:
        from dotenv import load_dotenv
    except ImportError:  # python-dotenv not installed: fall back to real env vars only
        return
    load_dotenv(Path.cwd() / ".env")


@dataclass
class Settings:
    provider: str  # claude | gemini | openai | azure | ollama | fake
    model: str
    base_url: str
    api_key: str
    api_version: str  # azure only
    auth_header: str  # optional custom header for company gateways, e.g. "api-key"
    structured_mode: str  # auto | json_schema | function_calling | prompt
    temperature: float | None
    num_ctx: int  # ollama context window
    max_tokens: int  # longest reply allowed (Claude requires a value)
    chunk_chars: int  # max characters of document text per model call
    max_rpm: int  # requests per minute cap (free tiers); 0 = no cap
    output_dir: Path
    profile: str = "open"  # open (any documents + your instructions) | ppap (PPAP only, no instructions box)
    intro: bool = True  # the shatter intro in the UI
    vision: bool = True  # read pages with no text layer (scans) as images with the model

    @classmethod
    def load(cls) -> "Settings":
        _load_dotenv()
        e = lambda k, d="": os.environ.get(k, d).strip()
        # Empty by default = don't send a temperature at all. Newer Claude models
        # reject non-default values; set TEMPERATURE=0 in .env for models that accept it.
        temp = e("TEMPERATURE")
        return cls(
            provider=e("PROVIDER", "gemini").lower(),
            model=e("MODEL", "gemini-2.5-flash"),
            base_url=e("BASE_URL"),
            api_key=e("API_KEY"),
            api_version=e("API_VERSION"),
            auth_header=e("AUTH_HEADER"),
            structured_mode=e("STRUCTURED_MODE", "auto").lower(),
            temperature=float(temp) if temp else None,
            num_ctx=int(e("NUM_CTX", "16384")),
            max_tokens=int(e("MAX_TOKENS", "8192")),
            chunk_chars=int(e("CHUNK_CHARS", "12000")),
            max_rpm=int(e("MAX_RPM", "0")),
            output_dir=Path(e("OUTPUT_DIR", "reviews")),
            profile="ppap" if e("PROFILE", "open").lower().startswith("ppap") else "open",
            intro=e("INTRO", "on").lower() not in ("off", "0", "no", "false"),
            vision=e("VISION", "on").lower() not in ("off", "0", "no", "false"),
        )

    def masked(self) -> dict:
        d = {
            k: (str(v) if not isinstance(v, Path) else str(v))
            for k, v in self.__dict__.items()
        }
        if self.api_key:
            d["api_key"] = (
                self.api_key[:4] + "..." + self.api_key[-2:]
                if len(self.api_key) > 8
                else "***"
            )
        return d
