# MangaDex fixtures

Raw JSON bodies recorded from the live MangaDex API on **2026-12-29** by
`scripts/record_mangadex_fixtures.py` (Issue #12): about 10 read-only GET requests, one per
second, with the project's generic User-Agent. Tests never call the live API.

Redaction (applied by the script before writing): uploader `username` becomes
`uploader-redacted` and uploader `id` becomes `00000000-0000-4000-8000-0000000000aa`;
scanlation groups keep only `name`, `altNames`, `locked`, `official`, `verified`,
`inactive`, `version` (contact fields dropped); manga `description` is emptied.
No image is stored.

| File | Request | What it covers |
|---|---|---|
| `manga.json` | `GET /manga/9d3d3403-…` | Ki ni Natteru Hito ga Otoko ja Nakatta |
| `chapter_list_page_{1,2,3}.json` | `GET /chapter?manga=…&translatedLanguage[]=en&limit=100&offset=0/100/200` | 214 chapters on 3 pages, decimal chapters, 12 chapters without a group |
| `chapter_decimal.json` | `GET /chapter/cf36caad-…` | chapter `152.5`, 7 pages |
| `chapter_external.json` | `GET /chapter/2fa99504-…` | One Piece 1202 (en): `externalUrl` on MANGA Plus, 0 pages |
| `chapter_multi_group.json` | `GET /chapter/cddae261-…` | chapter released by two groups together (fr) |
| `chapter_no_group.json` | `GET /chapter/af9a4326-…` | chapter 1 (en) uploaded without a scanlation group (recorded 2026-12-29, Issue #14, `--only`) |
| `at_home_server.json` | `GET /at-home/server/cf36caad-…` | `baseUrl` on `*.mangadex.network`, `data`/`dataSaver` file names |
| `error_not_found.json` | `GET /manga/00000000-…` | HTTP 404 body |
| `error_result_window.json` | `GET /chapter?offset=9990&limit=20` | HTTP 400 when `offset + limit > 10000` |

No live oneshot (chapter `null`) sample was found; unit tests edit a copy of
`chapter_decimal.json` for that case.

To refresh after an API change: `uv run python scripts/record_mangadex_fixtures.py`, review
the diff, then run `uv run pytest -m contract`. `--redact-only` reapplies the redaction to
the files already here without any request; `--only NAME` records a single file and leaves
the others untouched.
