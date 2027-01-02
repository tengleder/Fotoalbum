"""Pure rules turning picture folders into meaningful album suggestions."""

from __future__ import annotations

import os
import re
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import PurePath

from .models import FAVORITES_ALBUM_NAME, Album, PictureItem

DEFAULT_MIN_PICTURES: int = 5
"""Smaller named folders are listed in the preview but not selected."""

_YEAR = r"((?:19|20)\d{2})"
_MONTH = r"(0[1-9]|1[0-2])"
_DAY = r"(?:0[1-9]|[12]\d|3[01])"
_DATE_FOLDER = re.compile(rf"{_YEAR}[\s._-]?{_MONTH}(?:[\s._-]?{_DAY})?")
_GERMAN_DATE_FOLDER = re.compile(
    r"(?:0?[1-9]|[12]\d|3[01])[._-](0?[1-9]|1[0-2])[._-]" + _YEAR
)
_YEAR_FOLDER = re.compile(_YEAR)
_MONTH_FOLDER = re.compile(r"0?[1-9]|1[0-2]")
_TECHNICAL_FOLDER = re.compile(
    r"\d+|\d{3}[a-z_][\w-]{2,}|dcim|serienbilder\s*\d*"
    r"|(?:neuer ordner|new folder)(?:\s*\(\d+\))?"
    r"|bilder|fotos|photos|images|pictures|camera|camera roll"
    r"|photofunstudio|users|benutzer|public|öffentlich|onedrive|desktop|downloads"
    r"|documents|dokumente",
    re.IGNORECASE,
)


class FolderKind(StrEnum):
    """Reason why pictures were grouped into one suggested album."""

    NAMED = "named"
    MONTH = "month"
    TECHNICAL = "technical"


@dataclass(frozen=True, slots=True)
class AlbumSuggestion:
    """One album that can be created from one or more folders."""

    name: str
    kind: FolderKind
    picture_ids: frozenset[int]
    folder_count: int

    def is_recommended(self, min_pictures: int = DEFAULT_MIN_PICTURES) -> bool:
        """Return ``True`` when the album should be selected by default.

        Months are always selected, so that the list of months has no gaps.
        """
        if self.kind is FolderKind.MONTH:
            return True
        return self.kind is FolderKind.NAMED and len(self.picture_ids) >= min_pictures


class CleanupReason(StrEnum):
    """Reason why an existing folder album is listed for clean-up."""

    DATE = "date"
    TECHNICAL = "technical"
    SAME_NAME = "same_name"
    SMALL = "small"


@dataclass(frozen=True, slots=True)
class CleanupCandidate:
    """Existing album that still contains exactly the pictures of its folders."""

    album: Album
    reason: CleanupReason

    @property
    def recommended(self) -> bool:
        """Return ``True`` when the album should be selected by default."""
        return self.reason is not CleanupReason.SMALL


def album_sort_key(name: str) -> tuple[str, str]:
    """Sort names alphabetically, ignoring case and accents, numbers by value."""
    plain = unicodedata.normalize("NFKD", name.casefold())
    plain = "".join(char for char in plain if not unicodedata.combining(char))
    return re.sub(r"\d+", lambda match: match.group().zfill(12), plain.strip()), name


def _month_name(parts: tuple[str, ...]) -> str | None:
    """Return ``yyyy-mm`` when the last folder only denotes a day or month."""
    folder = parts[-1].strip()
    match = _DATE_FOLDER.fullmatch(folder)
    if match is not None:
        return f"{match.group(1)}-{match.group(2)}"
    match = _GERMAN_DATE_FOLDER.fullmatch(folder)
    if match is not None:
        return f"{match.group(2)}-{int(match.group(1)):02d}"
    if len(parts) > 1 and _MONTH_FOLDER.fullmatch(folder):
        year = _YEAR_FOLDER.fullmatch(parts[-2].strip())
        if year is not None:
            return f"{year.group(1)}-{int(folder):02d}"
    return None


def _classify(parts: tuple[str, ...]) -> tuple[FolderKind, tuple[str, ...]]:
    """Return the group of a folder; technical folders belong to their parent."""
    for end in range(len(parts), 0, -1):
        current = parts[:end]
        month = _month_name(current)
        if month is not None:
            return FolderKind.MONTH, (month,)
        folder = current[-1].strip()
        is_year = _YEAR_FOLDER.fullmatch(folder) is not None
        if is_year or _TECHNICAL_FOLDER.fullmatch(folder) is None:
            return FolderKind.NAMED, current
    return FolderKind.TECHNICAL, parts


def _relative_folders(
    pictures: Iterable[PictureItem], source_dirs: Collection[PurePath]
) -> Iterable[tuple[PictureItem, int, tuple[str, ...]]]:
    """Yield pictures inside subfolders with root number and folder names."""
    roots = sorted(
        (os.path.normcase(os.path.abspath(str(root))) for root in source_dirs),
        key=len,
        reverse=True,
    )
    cache: dict[str, tuple[int, tuple[str, ...]] | None] = {}
    for picture in pictures:
        folder = os.path.dirname(os.path.abspath(str(picture.path)))
        if folder not in cache:
            cache[folder] = None
            compare = os.path.normcase(folder)
            for number, root in enumerate(roots):
                prefix = root.rstrip("\\/") + os.sep
                if compare.startswith(prefix):
                    cache[folder] = number, PurePath(folder[len(prefix) :]).parts
                    break
        found = cache[folder]
        if picture.picture_id is not None and found is not None:
            yield picture, *found


def _clean(name: str) -> str:
    return " ".join(name.split())


def album_match_key(name: str) -> str:
    """Return a key treating names with other case or spacing as the same."""
    return _clean(name).casefold()


def _unique_names(
    groups: Collection[tuple[int, tuple[str, ...]]],
) -> dict[tuple[int, tuple[str, ...]], str]:
    """Add parent folders to names that would otherwise occur several times."""
    depth = dict.fromkeys(groups, 1)
    while True:
        names = {
            group: " – ".join(_clean(part) for part in group[1][-depth[group] :])
            for group in groups
        }
        counts = Counter(name.casefold() for name in names.values())
        clashes = [
            group
            for group, name in names.items()
            if counts[name.casefold()] > 1 and depth[group] < len(group[1])
        ]
        if not clashes:
            break
        for group in clashes:
            depth[group] += 1
    used: Counter[str] = Counter()
    for group in sorted(names):
        used[names[group].casefold()] += 1
        number = used[names[group].casefold()]
        if number > 1:
            names[group] = f"{names[group]} ({number})"
    return names


def suggest_folder_albums(
    pictures: Iterable[PictureItem], source_dirs: Collection[PurePath]
) -> tuple[AlbumSuggestion, ...]:
    """Group pictures by named folder or month, sorted alphabetically.

    Pictures directly inside a source folder are not part of any suggestion.
    """
    ids: dict[tuple[FolderKind, int, tuple[str, ...]], set[int]] = defaultdict(set)
    folders: dict[tuple[FolderKind, int, tuple[str, ...]], set[tuple[str, ...]]]
    folders = defaultdict(set)
    for picture, root, parts in _relative_folders(pictures, source_dirs):
        kind, group = _classify(parts)
        # Months are combined across all source folders.
        key = (kind, -1 if kind is FolderKind.MONTH else root, group)
        assert picture.picture_id is not None
        ids[key].add(picture.picture_id)
        folders[key].add((str(root), *parts))
    names = _unique_names([(root, group) for _, root, group in ids])
    return tuple(
        sorted(
            (
                AlbumSuggestion(
                    name=names[root, group],
                    kind=kind,
                    picture_ids=frozenset(members),
                    folder_count=len(folders[kind, root, group]),
                )
                for (kind, root, group), members in ids.items()
            ),
            key=lambda item: album_sort_key(item.name),
        )
    )


def find_cleanup_candidates(
    albums: Iterable[Album],
    members: Mapping[int, frozenset[int]],
    pictures: Iterable[PictureItem],
    source_dirs: Collection[PurePath],
) -> tuple[CleanupCandidate, ...]:
    """Find unchanged folder albums of earlier versions that are not needed.

    Earlier versions created one album per folder name. Albums that were renamed
    or whose pictures were changed are never listed, nor are Favorites and albums
    that would be suggested in the same way today. Date-only, technical, and mixed
    folders are recommended for deletion; small named ones are only listed.
    """
    pictures = tuple(pictures)
    by_folder_name: dict[str, set[int]] = defaultdict(set)
    locations: dict[str, set[tuple[int, tuple[str, ...]]]] = defaultdict(set)
    kinds: dict[str, set[FolderKind]] = defaultdict(set)
    for picture, root, parts in _relative_folders(pictures, source_dirs):
        name = parts[-1].strip().casefold()
        assert picture.picture_id is not None
        by_folder_name[name].add(picture.picture_id)
        if (root, parts) not in locations[name]:
            locations[name].add((root, parts))
            kind, group = _classify(parts)
            own = kind is not FolderKind.NAMED or group == parts
            kinds[name].add(kind if own else FolderKind.TECHNICAL)
    wanted = {
        album_match_key(item.name): item.picture_ids
        for item in suggest_folder_albums(pictures, source_dirs)
        if item.is_recommended()
    }
    found: list[CleanupCandidate] = []
    for album in albums:
        key = album.name.strip().casefold()
        content = members.get(album.album_id, frozenset())
        if (
            key == FAVORITES_ALBUM_NAME.casefold()
            or not content
            or content != frozenset(by_folder_name.get(key, ()))
            or content == wanted.get(album_match_key(album.name))
        ):
            continue
        if FolderKind.NAMED not in kinds[key]:
            is_date = FolderKind.MONTH in kinds[key]
            reason = CleanupReason.DATE if is_date else CleanupReason.TECHNICAL
        elif len(locations[key]) > 1:
            reason = CleanupReason.SAME_NAME
        else:
            reason = CleanupReason.SMALL
        found.append(CleanupCandidate(album, reason))
    return tuple(sorted(found, key=lambda item: album_sort_key(item.album.name)))
