"""Record MangaDex contract fixtures from the live API (read-only).

Usage: ``uv run python scripts/record_mangadex_fixtures.py [--out DIR]``

Sends about 10 GET requests, one per second, with the project's generic User-Agent, and
writes the raw JSON bodies to ``tests/fixtures/mangadex/``. Personal or contact data is
removed before writing: uploaders become ``uploader-redacted`` with a fixed ID, scanlation group
contact fields are dropped, manga descriptions are emptied. No image is downloaded.

Tests never call this script or the live API; it is rerun by hand when MangaDex changes.
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

import httpx

from manga_translation.ingestion.mangadex.config import DEFAULT_API_URL, DEFAULT_USER_AGENT
from manga_translation.ingestion.mangadex.rate_limit import TokenBucket

DEFAULT_OUT = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "mangadex"

# Samples chosen on 2026-12-29 (see tests/fixtures/mangadex/README.md).
MANGA_ID = "9d3d3403-1a87-4737-9803-bc3d99db1424"
"""Ki ni Natteru Hito ga Otoko ja Nakatta: 214 English chapters (3 pages), decimal ones."""
CHAPTER_DECIMAL_ID = "cf36caad-2c81-455a-96c1-1f0f89b5e3f9"
"""Chapter 152.5 of the manga above, hosted on MangaDex."""
CHAPTER_EXTERNAL_ID = "2fa99504-9691-4e51-be8f-57da9c431309"
"""One Piece chapter 1202 (en): licensed, ``externalUrl`` on MANGA Plus, 0 pages."""
CHAPTER_MULTI_GROUP_ID = "cddae261-7cda-48a1-9e28-abe726113488"
"""Kage no Jitsuryokusha ni Naritakute! chapter 1 (fr), released by two groups together."""
CHAPTER_NO_GROUP_ID = "af9a4326-9934-41bb-b666-fd5d8784fe4b"
"""Ki ni Natteru Hito ga Otoko ja Nakatta chapter 1 (en), uploaded without a scanlation group."""
MISSING_ID = "00000000-0000-4000-8000-000000000000"
REDACTED_USER_ID = "00000000-0000-4000-8000-0000000000aa"

LISTING_PARAMS: dict[str, Any] = {
    "manga": MANGA_ID,
    "translatedLanguage[]": ["en"],
    "limit": 100,
    "includes[]": ["scanlation_group", "user"],
    "contentRating[]": ["safe", "suggestive", "erotica", "pornographic"],
    "includeFuturePublishAt": 0,
    "order[chapter]": "asc",
    "order[createdAt]": "asc",
}
CHAPTER_PARAMS = {"includes[]": ["scanlation_group", "user"]}

GROUP_KEEP = {"name", "altNames", "locked", "official", "verified", "inactive", "version"}
"""Group attributes kept; contact fields (email, Discord, IRC, Twitter, website) are dropped."""

REQUESTS: list[tuple[str, str, dict[str, Any] | None]] = [
    ("manga.json", f"/manga/{MANGA_ID}", None),
    ("chapter_list_page_1.json", "/chapter", {**LISTING_PARAMS, "offset": 0}),
    ("chapter_list_page_2.json", "/chapter", {**LISTING_PARAMS, "offset": 100}),
    ("chapter_list_page_3.json", "/chapter", {**LISTING_PARAMS, "offset": 200}),
    ("chapter_decimal.json", f"/chapter/{CHAPTER_DECIMAL_ID}", CHAPTER_PARAMS),
    ("chapter_external.json", f"/chapter/{CHAPTER_EXTERNAL_ID}", CHAPTER_PARAMS),
    ("chapter_multi_group.json", f"/chapter/{CHAPTER_MULTI_GROUP_ID}", CHAPTER_PARAMS),
    ("chapter_no_group.json", f"/chapter/{CHAPTER_NO_GROUP_ID}", CHAPTER_PARAMS),
    ("at_home_server.json", f"/at-home/server/{CHAPTER_DECIMAL_ID}", None),
    ("error_not_found.json", f"/manga/{MISSING_ID}", None),
    (
        "error_result_window.json",
        "/chapter",
        {"manga": MANGA_ID, "limit": 20, "offset": 9990},
    ),
]


def redact(value: Any) -> Any:
    """Remove personal and contact data from a MangaDex response body (in place)."""
    if isinstance(value, list):
        for item in value:
            redact(item)
    elif isinstance(value, dict):
        attributes = value.get("attributes")
        kind = value.get("type")
        if isinstance(attributes, dict):
            if kind == "user":
                value["id"] = REDACTED_USER_ID
                value["attributes"] = {"username": "uploader-redacted"}
            elif kind == "scanlation_group":
                value["attributes"] = {k: v for k, v in attributes.items() if k in GROUP_KEEP}
            elif kind == "manga" and "description" in attributes:
                attributes["description"] = {}
        for item in value.values():
            redact(item)
    return value


async def record(out: Path, only: set[str] | None = None) -> None:
    out.mkdir(parents=True, exist_ok=True)
    bucket = TokenBucket(1.0, 1)
    async with httpx.AsyncClient(
        base_url=DEFAULT_API_URL, headers={"User-Agent": DEFAULT_USER_AGENT}, timeout=30
    ) as http:
        for name, path, params in REQUESTS:
            if only is not None and name not in only:
                continue
            await bucket.acquire()
            response = await http.get(path, params=params)
            body = redact(response.json())
            limits = {k: v for k, v in response.headers.items() if k.startswith("x-ratelimit")}
            print(f"{response.status_code} {path} -> {name} {limits}")
            (out / name).write_text(_dump(body), encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument(
        "--redact-only",
        action="store_true",
        help="apply the redaction to the JSON files already in --out, without any request",
    )
    parser.add_argument(
        "--only",
        action="append",
        choices=[name for name, _, _ in REQUESTS],
        help="record only this file (repeatable); the other fixtures are left untouched",
    )
    args = parser.parse_args(argv)
    if args.redact_only:
        for path in sorted(args.out.glob("*.json")):
            body = redact(json.loads(path.read_text(encoding="utf-8")))
            path.write_text(_dump(body), encoding="utf-8", newline="\n")
        return 0
    asyncio.run(record(args.out, set(args.only) if args.only else None))
    return 0


def _dump(body: Any) -> str:
    return json.dumps(body, ensure_ascii=False, indent=1, sort_keys=True) + "\n"


if __name__ == "__main__":
    sys.exit(main())
