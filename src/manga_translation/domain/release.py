"""Release source of a chapter (OVR-10, CLAUDE.md invariant 5).

A release source is the *set* of scanlation groups that released a chapter, in one
language, for one manga. Chapters of a manga are only combined when their release sources
are equal, so groups are never mixed. The uploader is a different concept and is never
part of a release source.
"""

from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class ReleaseSource:
    manga_id: UUID
    language: str
    group_ids: frozenset[UUID]
    """Scanlation groups; empty for a chapter uploaded without a group."""

    def __post_init__(self) -> None:
        if not self.language.strip():
            raise ValueError("a release source needs a language")

    @property
    def is_groupless(self) -> bool:
        return not self.group_ids
