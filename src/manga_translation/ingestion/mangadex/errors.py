"""Errors raised by the MangaDex client. Messages never contain headers or secrets."""


class MangaDexError(Exception):
    """Base class for every MangaDex client error."""


class MangaDexApiError(MangaDexError):
    """MangaDex answered with an error status, or with ``"result": "error"``."""

    def __init__(self, method: str, path: str, status: int, details: list[str]) -> None:
        self.method = method
        self.path = path
        self.status = status
        self.details = details
        detail = "; ".join(details) if details else "no detail"
        super().__init__(f"MangaDex {method} {path} failed with HTTP {status}: {detail}")


class MangaDexNotFoundError(MangaDexApiError):
    """The requested manga, chapter or resource does not exist (HTTP 404)."""


class MangaDexRateLimitedError(MangaDexApiError):
    """MangaDex kept answering HTTP 429 after every allowed retry."""


class MangaDexUnavailableError(MangaDexError):
    """No response after every allowed retry (timeout or connection error)."""

    def __init__(self, method: str, path: str, attempts: int, cause: str) -> None:
        self.method = method
        self.path = path
        self.attempts = attempts
        super().__init__(
            f"MangaDex {method} {path}: no response after {attempts} attempts ({cause})"
        )


class MangaDexResponseError(MangaDexError):
    """The response is not valid JSON or does not match the expected schema."""


class MangaDexPaginationLimitError(MangaDexError):
    """A listing needs more than MangaDex allows in one query (``offset + limit <= 10000``).

    Nothing is truncated silently: the caller must split the query (for example by
    language) and retry.
    """

    def __init__(self, path: str, total: int, max_window: int) -> None:
        self.path = path
        self.total = total
        self.max_window = max_window
        super().__init__(
            f"MangaDex {path} has {total} results but at most {max_window} can be listed "
            "in one query; split the query (for example by language)"
        )
