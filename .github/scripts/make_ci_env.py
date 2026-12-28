"""Write .env for CI from .env.example, with a random password for every CHANGE_ME* token.

Each distinct token (CHANGE_ME, CHANGE_ME_OWNER, CHANGE_ME_APP, ...) gets one random value,
so a role's password and the URLs that use it stay consistent. Every generated value is
masked in the GitHub Actions log. Standard library only.

    python3 .github/scripts/make_ci_env.py [--example .env.example] [--output .env]
"""

import argparse
import re
import secrets
from collections.abc import Callable
from pathlib import Path

TOKEN_RE = re.compile(r"CHANGE_ME(?:_[A-Z0-9]+)*")


def fill(example: str, new_secret: Callable[[], str]) -> tuple[str, list[str]]:
    """Replace each distinct placeholder token; return the text and the generated values."""
    values: dict[str, str] = {}

    def replace(match: re.Match[str]) -> str:
        token = match.group(0)
        if token not in values:
            values[token] = new_secret()
        return values[token]

    return TOKEN_RE.sub(replace, example), list(values.values())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--example", default=".env.example", type=Path)
    parser.add_argument("--output", default=".env", type=Path)
    args = parser.parse_args(argv)

    # Hex only: the passwords also appear inside database URLs (see .env.example).
    text, generated = fill(args.example.read_text(encoding="utf-8"), lambda: secrets.token_hex(24))
    for value in generated:
        print(f"::add-mask::{value}")
    args.output.write_text(text, encoding="utf-8", newline="\n")
    print(f"make_ci_env: wrote {args.output} ({len(generated)} generated secrets)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
