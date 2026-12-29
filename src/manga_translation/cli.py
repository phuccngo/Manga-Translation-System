"""Temporary command line for checking ingestion by hand (ROADMAP P1, Issue #14).

    uv run python -m manga_translation.cli resolve <mangadex-url> [--json]

Goes through ``application`` only. Exit codes: 0 resolved (warnings such as a chapter
without groups are printed but do not fail), 1 MangaDex or configuration error, 2 invalid
URL, 3 manga or chapter not found, 4 incomplete metadata or unsupported language.
The web UI replaces this later.
"""

import argparse
import asyncio
import json
import sys
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import asdict
from enum import IntEnum
from typing import Any, TextIO

from pydantic import ValidationError

from manga_translation.application.ingest.mangadex import create_mangadex_client
from manga_translation.application.ingest.resolve import (
    ChapterNotFoundError,
    IncompleteChapterMetadataError,
    InvalidInputUrlError,
    MangaDexReader,
    MangaMismatchError,
    MangaNotFoundError,
    Resolved,
    ResolvedChapter,
    ResolvedManga,
    ResolveFlag,
    SourceError,
    UnsupportedLanguageError,
    resolve_input,
)
from manga_translation.config import Settings

ReaderFactory = Callable[[], AbstractAsyncContextManager[MangaDexReader]]


class ExitCode(IntEnum):
    OK = 0
    SOURCE_ERROR = 1
    INVALID_URL = 2
    NOT_FOUND = 3
    UNRESOLVABLE = 4


_WARNINGS = {
    ResolveFlag.NO_GROUP: "uploaded without a scanlation group (release source = no group)",
    ResolveFlag.EXTERNAL: "hosted outside MangaDex: cannot be downloaded",
    ResolveFlag.UNAVAILABLE: "marked unavailable on MangaDex: cannot be downloaded",
    ResolveFlag.NOT_YET_READABLE: "not released yet (readableAt is in the future)",
}


def main(
    argv: list[str] | None = None,
    *,
    reader_factory: ReaderFactory | None = None,
    out: TextIO | None = None,
    err: TextIO | None = None,
) -> int:
    out = out or sys.stdout
    err = err or sys.stderr
    parser = argparse.ArgumentParser(
        prog="manga_translation.cli", description=__doc__.splitlines()[0]
    )
    commands = parser.add_subparsers(dest="command", required=True)
    resolve = commands.add_parser("resolve", help="resolve a MangaDex manga or chapter URL")
    resolve.add_argument("url")
    resolve.add_argument("--json", action="store_true", help="print the result as JSON")
    args = parser.parse_args(argv)

    if reader_factory is None:
        try:
            settings = Settings()
        except ValidationError as exc:
            print(f"error: invalid configuration (.env): {exc}", file=err)
            return ExitCode.SOURCE_ERROR
        reader_factory = lambda: create_mangadex_client(settings)  # noqa: E731

    try:
        result = asyncio.run(_resolve(args.url, reader_factory))
    except InvalidInputUrlError as exc:
        return _fail(err, exc, ExitCode.INVALID_URL)
    except (MangaNotFoundError, ChapterNotFoundError) as exc:
        return _fail(err, exc, ExitCode.NOT_FOUND)
    except (IncompleteChapterMetadataError, UnsupportedLanguageError) as exc:
        return _fail(err, exc, ExitCode.UNRESOLVABLE)
    except (MangaMismatchError, SourceError) as exc:
        return _fail(err, exc, ExitCode.SOURCE_ERROR)

    if args.json:
        print(json.dumps(_to_json(result), ensure_ascii=False, indent=2, sort_keys=True), file=out)
    else:
        print(_to_text(result), file=out)
    return ExitCode.OK


async def _resolve(url: str, reader_factory: ReaderFactory) -> Resolved:
    async with reader_factory() as reader:
        return await resolve_input(url, reader)


def _fail(err: TextIO, exc: Exception, code: ExitCode) -> int:
    print(f"error: {exc}", file=err)
    return code


def _to_json(result: Resolved) -> dict[str, Any]:
    data = asdict(result)
    data["kind"] = "chapter" if isinstance(result, ResolvedChapter) else "manga"
    if isinstance(result, ResolvedChapter):
        data["downloadable"] = result.downloadable
        data["flags"] = sorted(flag.value for flag in result.flags)
        data["source"]["group_ids"] = sorted(str(g) for g in result.source.group_ids)
    converted: dict[str, Any] = _jsonable(data)
    return converted


def _jsonable(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_jsonable(v) for v in value]
    if value is None or isinstance(value, bool | int | float | str):
        return value
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _to_text(result: Resolved) -> str:
    if isinstance(result, ResolvedManga):
        return "\n".join(_manga_lines(result))
    lines = [
        f"Chapter:      {result.number or '(oneshot)'}"
        + (f" - {result.title}" if result.title else "")
        + f"  [{result.id}]",
        f"Volume:       {result.volume or '-'}",
        f"Language:     {result.language}",
        "Groups:       " + (", ".join(f"{g.name} [{g.id}]" for g in result.groups) or "(none)"),
        f"Uploader:     {result.uploader_name or '-'} (uploader, not a translator)",
        f"Pages:        {result.pages}   Version: {result.version}",
        f"Readable at:  {result.readable_at.isoformat()}",
        f"Downloadable: {'yes' if result.downloadable else 'no'}",
    ]
    if result.external_url:
        lines.append(f"External URL: {result.external_url}")
    lines += [f"Warning:      {_WARNINGS[flag]}" for flag in sorted(result.flags)]
    lines.append("")
    lines += _manga_lines(result.manga)
    return "\n".join(lines)


def _manga_lines(manga: ResolvedManga) -> list[str]:
    lines = [
        f"Manga:        {manga.title}  [{manga.id}]",
        f"Status:       {manga.status or '-'}   Last chapter: {manga.last_chapter or '-'}",
        f"Original:     {manga.original_language or '-'}",
        f"Languages:    {', '.join(manga.available_languages) or '-'}",
    ]
    if manga.has_vietnamese:
        lines.append("Note:         a Vietnamese release exists on MangaDex (read it there)")
    return lines


if __name__ == "__main__":
    sys.exit(main())
