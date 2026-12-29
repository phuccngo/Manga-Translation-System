"""TC-06: temporary CLI — output and exit codes, with a fake MangaDex reader."""

import io
import json
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

from manga_translation import cli
from manga_translation.application.ingest.resolve import MangaDexReader
from manga_translation.ingestion.mangadex.errors import MangaDexUnavailableError
from manga_translation.ingestion.mangadex.models import Chapter, Manga, parse_chapter, parse_manga
from tests import mangadex_fixtures
from tests.unit.test_resolve_input import FakeReader

pytestmark = pytest.mark.unit

MANGA_ID = "9d3d3403-1a87-4737-9803-bc3d99db1424"
DECIMAL_ID = "cf36caad-2c81-455a-96c1-1f0f89b5e3f9"
NO_GROUP_ID = "af9a4326-9934-41bb-b666-fd5d8784fe4b"


def _reader(chapters: list[Chapter] | None = None, mangas: list[Manga] | None = None) -> FakeReader:
    if mangas is None:
        mangas = [parse_manga(mangadex_fixtures.load("manga.json"))]
    if chapters is None:
        chapters = [
            parse_chapter(mangadex_fixtures.load(name))
            for name in ("chapter_decimal.json", "chapter_no_group.json")
        ]
    return FakeReader(mangas, chapters)


def _factory(reader: MangaDexReader) -> cli.ReaderFactory:
    @asynccontextmanager
    async def factory() -> AsyncIterator[MangaDexReader]:
        yield reader

    def make() -> AbstractAsyncContextManager[MangaDexReader]:
        return factory()

    return make


def _run(*argv: str, reader: MangaDexReader | None = None) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    code = cli.main(list(argv), reader_factory=_factory(reader or _reader()), out=out, err=err)
    return code, out.getvalue(), err.getvalue()


def test_resolve_manga_text() -> None:
    code, out, err = _run("resolve", f"https://mangadex.org/title/{MANGA_ID}")
    assert code == cli.ExitCode.OK
    assert "Manga:        Ki ni Natteru Hito ga Otoko ja Nakatta" in out
    assert "Status:       ongoing   Last chapter: -" in out
    assert "Vietnamese" not in out
    assert err == ""


def test_resolve_manga_with_vietnamese_release() -> None:
    body = mangadex_fixtures.load("manga.json")
    body["data"]["attributes"]["availableTranslatedLanguages"].append("vi")
    reader = _reader(chapters=[], mangas=[parse_manga(body)])
    code, out, _ = _run("resolve", f"mangadex.org/title/{MANGA_ID}", reader=reader)
    assert code == cli.ExitCode.OK
    assert "a Vietnamese release exists" in out


def test_resolve_chapter_text() -> None:
    code, out, _ = _run("resolve", f"https://mangadex.org/chapter/{DECIMAL_ID}/1")
    assert code == cli.ExitCode.OK
    assert "Chapter:      152.5" in out
    assert "Groups:       Rehashed Scans [" in out
    assert "Uploader:     uploader-redacted (uploader, not a translator)" in out
    assert "Downloadable: yes" in out
    assert "Warning" not in out
    assert "Manga:        Ki ni Natteru Hito ga Otoko ja Nakatta" in out


def test_groupless_chapter_warns_but_succeeds() -> None:
    code, out, _ = _run("resolve", f"https://mangadex.org/chapter/{NO_GROUP_ID}")
    assert code == cli.ExitCode.OK
    assert "Groups:       (none)" in out
    assert "Warning:      uploaded without a scanlation group" in out


def test_external_oneshot_chapter_text() -> None:
    body = mangadex_fixtures.load("chapter_external.json")
    body["data"]["attributes"].update({"chapter": None, "title": "Finale"})
    chapter = parse_chapter(body)
    manga_body = mangadex_fixtures.load("manga.json")
    manga_body["data"]["id"] = str(chapter.manga_id)
    reader = _reader(chapters=[chapter], mangas=[parse_manga(manga_body)])
    code, out, _ = _run("resolve", f"https://mangadex.org/chapter/{chapter.id}", reader=reader)
    assert code == cli.ExitCode.OK
    assert "Chapter:      (oneshot) - Finale" in out
    assert "External URL: https://mangaplus.shueisha.co.jp/" in out
    assert "Downloadable: no" in out
    assert "Warning:      hosted outside MangaDex" in out


def test_resolve_chapter_json() -> None:
    code, out, _ = _run("resolve", "--json", f"https://mangadex.org/chapter/{NO_GROUP_ID}")
    assert code == cli.ExitCode.OK
    data = json.loads(out)
    assert data["kind"] == "chapter"
    assert data["number"] == "1"
    assert data["flags"] == ["no_group"]
    assert data["source"] == {"group_ids": [], "language": "en", "manga_id": MANGA_ID}
    assert data["downloadable"] is True
    assert data["manga"]["id"] == MANGA_ID
    assert data["readable_at"].startswith("20")


def test_resolve_manga_json() -> None:
    code, out, _ = _run("resolve", f"https://mangadex.org/title/{MANGA_ID}", "--json")
    assert code == cli.ExitCode.OK
    data = json.loads(out)
    assert data["kind"] == "manga"
    assert data["id"] == MANGA_ID
    assert "en" in data["available_languages"]


@pytest.mark.parametrize(
    ("url", "code", "message"),
    [
        (MANGA_ID, cli.ExitCode.INVALID_URL, "bare ID"),
        ("https://example.com/title/x", cli.ExitCode.INVALID_URL, "mangadex.org"),
        (
            "https://mangadex.org/title/00000000-0000-4000-8000-000000000000",
            cli.ExitCode.NOT_FOUND,
            "does not exist",
        ),
        (
            "https://mangadex.org/chapter/00000000-0000-4000-8000-000000000000",
            cli.ExitCode.NOT_FOUND,
            "does not exist",
        ),
    ],
)
def test_errors(url: str, code: int, message: str) -> None:
    result, out, err = _run("resolve", url)
    assert result == code
    assert out == ""
    assert err.startswith("error: ")
    assert message in err


def test_unresolvable_chapter() -> None:
    body = mangadex_fixtures.load("chapter_decimal.json")
    body["data"]["attributes"]["translatedLanguage"] = "vi"
    code, _, err = _run(
        "resolve", f"mangadex.org/chapter/{DECIMAL_ID}", reader=_reader([parse_chapter(body)])
    )
    assert code == cli.ExitCode.UNRESOLVABLE
    assert "already in Vietnamese" in err


def test_source_error() -> None:
    class Down(FakeReader):
        async def get_manga(self, manga_id: UUID) -> Manga:
            raise MangaDexUnavailableError("GET", f"/manga/{manga_id}", 4, "ConnectError")

    code, _, err = _run("resolve", f"mangadex.org/title/{MANGA_ID}", reader=Down([], []))
    assert code == cli.ExitCode.SOURCE_ERROR
    assert "no response after 4 attempts" in err


def test_invalid_configuration(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    err = io.StringIO()
    code = cli.main(["resolve", f"mangadex.org/title/{MANGA_ID}"], err=err)
    assert code == cli.ExitCode.SOURCE_ERROR
    assert "invalid configuration" in err.getvalue()


def test_usage_error_exits_with_argparse_code() -> None:
    with pytest.raises(SystemExit) as excinfo:
        cli.main([])
    assert excinfo.value.code == 2


def test_default_reader_is_built_from_settings(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@localhost:5432/db")
    monkeypatch.setenv("MANGADEX_USER_AGENT", "FromSettings/1")
    seen: list[str] = []
    reader = _reader()

    def fake_create(settings: Any) -> AbstractAsyncContextManager[MangaDexReader]:
        seen.append(settings.mangadex_user_agent)
        return _factory(reader)()

    monkeypatch.setattr(cli, "create_mangadex_client", fake_create)
    out = io.StringIO()
    code = cli.main(["resolve", f"mangadex.org/title/{MANGA_ID}"], out=out)
    assert code == cli.ExitCode.OK
    assert seen == ["FromSettings/1"]
    assert "Ki ni Natteru" in out.getvalue()
