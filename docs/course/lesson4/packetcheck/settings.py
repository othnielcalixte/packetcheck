"""
settings.py - Lesson 3 of PacketCheck

Job: collect every setting PacketCheck needs (which AI provider, which model,
your API key, a few limits) into ONE object, so the rest of the code never
has to go looking for them.

The settings live in a file named .env in the folder you run from:

    PROVIDER=claude
    MODEL=claude-sonnet-5-5
    API_KEY=sk-ant-...

Why a file and not the code? Because the code will be shared, copied to your
work laptop and shown in class, and your key must never be in it. Change .env
and the same code talks to Claude at home and to the company AI at work.

Run it:   python -m packetcheck.settings
"""

# ============================================================================
# PART 1 - Imports and the list of known providers
# ============================================================================

import os                           # os.environ = the "environment variables" of this program
import sys
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv      # python-dotenv: copies the lines of .env into os.environ

# The AI services PacketCheck knows how to talk to (Lesson 5 builds each one).
KNOWN_PROVIDERS = {"claude", "gemini", "openai", "azure", "ollama", "fake"}

# Gemini can be reached through an OpenAI-style address. Lesson 5 uses it.
GEMINI_OPENAI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"


# ============================================================================
# PART 2 - Reading one setting
# ============================================================================
# Everything in os.environ is TEXT, even "8192". These helpers read one name
# and turn it into the right type. Each takes a default for when it's not set.

def read_text(name: str, default: str = "") -> str:
    """A setting as text, with spaces trimmed off the ends. Missing -> default."""
    value = os.environ.get(name, default)       # .get(key, default): no crash if the key is missing
    return value.strip()


def read_whole_number(name: str, default: int) -> int:
    """A setting that must be a whole number, like MAX_TOKENS=8192."""
    text = read_text(name)
    if text == "":
        return default                          # not set (or set to nothing): use the default
    try:
        return int(text)                        # "8192" -> 8192
    except ValueError:
        # int("8k") fails with a confusing message; replace it with a clear one
        raise ValueError(f"{name} in .env must be a whole number, but it is {text!r}") from None


def read_decimal_or_none(name: str) -> float | None:
    """A setting that is a decimal number OR nothing at all, like TEMPERATURE.
    Empty means "don't send one": newer Claude models refuse a temperature."""
    text = read_text(name)
    if text == "":
        return None                             # None = "no value", which is different from 0.0
    try:
        return float(text)                      # "0" -> 0.0, "0.7" -> 0.7
    except ValueError:
        raise ValueError(f"{name} in .env must be a number or empty, but it is {text!r}") from None


def read_on_off(name: str, default: str) -> bool:
    """A setting that is on or off. Only off / 0 / no / false mean off."""
    text = read_text(name, default).lower()
    return text not in ("off", "0", "no", "false")


# ============================================================================
# PART 3 - The Settings object
# ============================================================================

@dataclass
class Settings:
    """Every setting in one place. Lesson 5 builds the AI connection from this."""
    provider: str               # claude | gemini | openai | azure | ollama | fake
    model: str                  # e.g. "claude-sonnet-5-5"
    base_url: str               # web address of the AI service ("" = the provider's normal one)
    api_key: str                # your secret key: NEVER print this
    api_version: str            # Azure only
    auth_header: str            # some company gateways want the key in a header like "api-key"
    structured_mode: str        # auto | json_schema | function_calling | prompt (Lesson 5)
    temperature: float | None   # None = don't send one ("float | None" means: a float, or None)
    num_ctx: int                # Ollama only: how much text the local model can hold
    max_tokens: int             # the longest reply the AI may write
    chunk_chars: int            # the most document text sent in one AI call (Lesson 6)
    max_rpm: int                # max requests per minute (free plans); 0 = no limit
    output_dir: Path            # where reviews are saved
    profile: str = "open"       # open = any documents + your instructions | ppap = PPAP only
    intro: bool = True          # the shatter intro in the app (Lesson 12)

    # @classmethod: a function that belongs to the CLASS, not to one object.
    # You call it on the class itself, Settings.load(), and it builds the object.
    # "cls" is the class (here: Settings), so cls(...) is the same as Settings(...).
    @classmethod
    def load(cls) -> "Settings":
        """Read .env (if there is one) plus the environment, and return Settings."""
        # Path.cwd() = the folder you ran the command from. load_dotenv copies each
        # NAME=value line into os.environ, but never overwrites a name already set.
        load_dotenv(Path.cwd() / ".env")

        provider = read_text("PROVIDER", "claude").lower()
        if provider not in KNOWN_PROVIDERS:
            known = ", ".join(sorted(KNOWN_PROVIDERS))
            raise ValueError(f"PROVIDER={provider!r} in .env is not one of: {known}")

        if read_text("PROFILE", "open").lower().startswith("ppap"):
            profile = "ppap"
        else:
            profile = "open"                    # anything that isn't ppap means the open version

        return cls(
            provider=provider,
            model=read_text("MODEL", "claude-sonnet-5-5"),
            base_url=read_text("BASE_URL"),
            api_key=read_text("API_KEY"),
            api_version=read_text("API_VERSION"),
            auth_header=read_text("AUTH_HEADER"),
            structured_mode=read_text("STRUCTURED_MODE", "auto").lower(),
            temperature=read_decimal_or_none("TEMPERATURE"),
            num_ctx=read_whole_number("NUM_CTX", 16384),
            max_tokens=read_whole_number("MAX_TOKENS", 8192),
            chunk_chars=read_whole_number("CHUNK_CHARS", 12000),
            max_rpm=read_whole_number("MAX_RPM", 0),
            output_dir=Path(read_text("OUTPUT_DIR", "reviews")),
            profile=profile,
            intro=read_on_off("INTRO", "on"),
        )

    def masked(self) -> dict:
        """The settings as a dictionary of text, SAFE TO PRINT: the key is hidden.
        'sk-ant-abc123xyz' -> 'sk-a...yz'. Enough to see WHICH key, not to use it."""
        shown = {}
        for name, value in vars(self).items():  # vars(object) = its fields as a dictionary
            shown[name] = str(value)
        if self.api_key:
            if len(self.api_key) > 8:
                shown["api_key"] = self.api_key[:4] + "..." + self.api_key[-2:]
            else:
                shown["api_key"] = "***"        # too short to show any of it safely
        return shown


# ============================================================================
# PART 4 - Try it from the terminal
# ============================================================================
#   python -m packetcheck.settings
# Prints what PacketCheck will use, with the key hidden. Run it from the
# folder that holds your .env.

if __name__ == "__main__":
    try:
        settings = Settings.load()
    except ValueError as problem:
        print(f"Settings problem: {problem}")
        sys.exit(1)

    env_file = Path.cwd() / ".env"
    if env_file.exists():
        print(f"Read {env_file.name} from {Path.cwd().name}/\n")
    else:
        print("No .env file here, so these are all defaults.\n")

    for name, value in settings.masked().items():
        print(f"{name:16} {value}")

    if settings.provider != "fake":                       # the fake model needs no key
        if not settings.api_key:
            print("\nnote: API_KEY is empty. Add your key to .env before Lesson 5.")
        elif settings.api_key.startswith("paste_"):
            print("\nnote: API_KEY is still the example text. Paste your real key into .env before Lesson 5.")
