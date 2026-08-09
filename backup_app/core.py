"""ZIP backup create / list / restore / delete / retention."""

from __future__ import annotations

import re
import shutil
import tempfile
import zipfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

from backup_app.exclusions import should_exclude

ProgressCallback = Callable[[str], None]

# MathGame_2026-08-09_01.zip  (also allows longer numeric suffixes)
BACKUP_NAME_RE = re.compile(
    r"^(?P<project>.+)_(?P<date>\d{4}-\d{2}-\d{2})_(?P<seq>\d{2,})(?:_(?P<extra>\d+))?\.zip$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class BackupInfo:
    path: Path
    project_name: str
    created: datetime
    size_bytes: int

    @property
    def display_name(self) -> str:
        return self.path.name

    @property
    def size_label(self) -> str:
        mb = self.size_bytes / (1024 * 1024)
        if mb < 0.1:
            kb = self.size_bytes / 1024
            return f"{kb:.1f} KB"
        return f"{mb:.1f} MB"


class BackupError(Exception):
    """User-facing backup operation failure."""


def project_name_from_path(project_folder: Path) -> str:
    name = project_folder.resolve().name.strip()
    if not name:
        raise BackupError("Could not determine project name from folder.")
    # Keep Windows-friendly archive names
    cleaned = re.sub(r'[<>:"/\\|?*]', "_", name)
    return cleaned


def list_backups(backup_folder: Path, project_name: str | None = None) -> list[BackupInfo]:
    """List ZIP backups in backup_folder, newest first."""
    if not backup_folder.is_dir():
        return []

    results: list[BackupInfo] = []
    for path in backup_folder.glob("*.zip"):
        if not path.is_file():
            continue
        info = _parse_backup(path)
        if info is None:
            # Still show loose zips if they match project prefix or no filter
            if project_name and not path.name.lower().startswith(project_name.lower() + "_"):
                continue
            stat = path.stat()
            info = BackupInfo(
                path=path,
                project_name=project_name or path.stem,
                created=datetime.fromtimestamp(stat.st_mtime),
                size_bytes=stat.st_size,
            )
        elif project_name and info.project_name.lower() != project_name.lower():
            continue
        results.append(info)

    results.sort(key=_backup_sort_key, reverse=True)
    return results


def _backup_sort_key(info: BackupInfo) -> tuple:
    match = BACKUP_NAME_RE.match(info.path.name)
    seq = 0
    date_key = info.created.strftime("%Y-%m-%d")
    if match:
        date_key = match.group("date")
        try:
            seq = int(match.group("seq"))
        except ValueError:
            seq = 0
    return (date_key, seq, info.created.timestamp(), info.path.name)


def _parse_backup(path: Path) -> BackupInfo | None:
    match = BACKUP_NAME_RE.match(path.name)
    if not match:
        return None
    date_str = match.group("date")
    seq = match.group("seq")
    try:
        day = datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError:
        return None

    stat = path.stat()
    # Prefer file mtime; fall back to date + sequence for stable ordering.
    created = datetime.fromtimestamp(stat.st_mtime)
    try:
        seq_num = int(seq)
        # If mtime day differs (copied files), keep listed date with seq as tie-break.
        if created.date() != day.date():
            created = day.replace(
                hour=0,
                minute=0,
                second=min(seq_num, 59),
                microsecond=seq_num,
            )
    except ValueError:
        pass

    return BackupInfo(
        path=path,
        project_name=match.group("project"),
        created=created,
        size_bytes=stat.st_size,
    )


def next_backup_filename(backup_folder: Path, project_name: str, when: datetime | None = None) -> str:
    """Return ProjectName_YYYY-MM-DD_NN.zip with NN unique for that day."""
    when = when or datetime.now()
    date_part = when.strftime("%Y-%m-%d")
    prefix = f"{project_name}_{date_part}_"
    existing = []
    if backup_folder.is_dir():
        for path in backup_folder.glob(f"{project_name}_{date_part}_*.zip"):
            match = BACKUP_NAME_RE.match(path.name)
            if match:
                try:
                    existing.append(int(match.group("seq")))
                except ValueError:
                    pass
    seq = (max(existing) + 1) if existing else 1
    return f"{prefix}{seq:02d}.zip"


def create_backup(
    project_folder: Path,
    backup_folder: Path,
    *,
    max_backups: int = 10,
    skip_regenerable: bool = True,
    progress: ProgressCallback | None = None,
) -> BackupInfo:
    """Create a timestamped ZIP of project_folder inside backup_folder."""
    project_folder = project_folder.expanduser().resolve()
    backup_folder = backup_folder.expanduser().resolve()

    if not project_folder.is_dir():
        raise BackupError(f"Project folder does not exist:\n{project_folder}")

    try:
        backup_folder.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise BackupError(f"Could not create backup folder:\n{backup_folder}\n{exc}") from exc

    if _is_same_or_nested(backup_folder, project_folder):
        raise BackupError(
            "Backup location cannot be inside the project folder.\n"
            "Choose a different backup drive or folder."
        )

    name = project_name_from_path(project_folder)
    filename = next_backup_filename(backup_folder, name)
    dest = backup_folder / filename

    if progress:
        progress("Collecting files…")

    files = _collect_files(project_folder, skip_regenerable=skip_regenerable)
    if not files:
        raise BackupError("No files found to back up.")

    if progress:
        progress(f"Creating {filename}…")

    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            prefix=f".{name}_",
            suffix=".zip.partial",
            dir=backup_folder,
            delete=False,
        ) as tmp:
            tmp_path = Path(tmp.name)

        with zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            root_prefix = name
            total = len(files)
            for index, file_path in enumerate(files, start=1):
                rel = file_path.relative_to(project_folder)
                arcname = Path(root_prefix) / rel
                zf.write(file_path, arcname.as_posix())
                if progress and (index % 25 == 0 or index == total):
                    progress(f"Zipping {index}/{total} files…")

        tmp_path.replace(dest)
        tmp_path = None
    except OSError as exc:
        raise BackupError(f"Failed to create backup:\n{exc}") from exc
    finally:
        if tmp_path is not None and tmp_path.exists():
            tmp_path.unlink(missing_ok=True)

    if progress:
        progress("Applying retention…")
    prune_old_backups(backup_folder, name, max_backups=max_backups)

    backups = list_backups(backup_folder, name)
    for item in backups:
        if item.path == dest:
            return item
    # Fallback if listing filter missed it
    stat = dest.stat()
    return BackupInfo(
        path=dest,
        project_name=name,
        created=datetime.fromtimestamp(stat.st_mtime),
        size_bytes=stat.st_size,
    )


def prune_old_backups(backup_folder: Path, project_name: str, *, max_backups: int) -> list[Path]:
    """Delete oldest backups beyond max_backups. Returns deleted paths."""
    if max_backups < 1:
        return []
    backups = list_backups(backup_folder, project_name)
    deleted: list[Path] = []
    for old in backups[max_backups:]:
        try:
            old.path.unlink()
            deleted.append(old.path)
        except OSError:
            pass
    return deleted


def delete_backup(backup_path: Path) -> None:
    backup_path = backup_path.expanduser().resolve()
    if not backup_path.is_file():
        raise BackupError(f"Backup not found:\n{backup_path}")
    try:
        backup_path.unlink()
    except OSError as exc:
        raise BackupError(f"Could not delete backup:\n{exc}") from exc


def restore_backup(
    backup_path: Path,
    project_folder: Path,
    *,
    clear_destination: bool = True,
    progress: ProgressCallback | None = None,
) -> None:
    """Restore a ZIP backup into project_folder.

    By default, clears the destination folder first (except the folder itself),
    then extracts the archive contents.
    """
    backup_path = backup_path.expanduser().resolve()
    project_folder = project_folder.expanduser().resolve()

    if not backup_path.is_file():
        raise BackupError(f"Backup not found:\n{backup_path}")
    if not zipfile.is_zipfile(backup_path):
        raise BackupError(f"Not a valid ZIP backup:\n{backup_path}")

    try:
        project_folder.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise BackupError(f"Could not create project folder:\n{exc}") from exc

    if clear_destination:
        if progress:
            progress("Clearing project folder…")
        _clear_directory(project_folder)

    if progress:
        progress("Extracting backup…")

    try:
        with zipfile.ZipFile(backup_path, "r") as zf:
            _safe_extract(zf, project_folder)
    except (OSError, zipfile.BadZipFile) as exc:
        raise BackupError(f"Restore failed:\n{exc}") from exc

    # If archive had a single top-level folder matching project name, unwrap it
    _unwrap_single_root(project_folder)

    if progress:
        progress("Restore complete.")


def _collect_files(project_folder: Path, *, skip_regenerable: bool) -> list[Path]:
    files: list[Path] = []
    for path in project_folder.rglob("*"):
        if not path.is_file():
            continue
        try:
            rel_parts = path.relative_to(project_folder).parts
        except ValueError:
            continue
        if should_exclude(rel_parts, enabled=skip_regenerable):
            continue
        files.append(path)
    files.sort()
    return files


def _clear_directory(folder: Path) -> None:
    for child in folder.iterdir():
        if child.is_dir() and not child.is_symlink():
            shutil.rmtree(child)
        else:
            child.unlink(missing_ok=True)


def _safe_extract(zf: zipfile.ZipFile, dest: Path) -> None:
    """Extract zip while preventing path traversal."""
    dest = dest.resolve()
    for member in zf.infolist():
        member_path = Path(member.filename)
        if member_path.is_absolute() or ".." in member_path.parts:
            raise BackupError(f"Unsafe path in archive: {member.filename}")
        target = (dest / member_path).resolve()
        try:
            target.relative_to(dest)
        except ValueError as exc:
            raise BackupError(f"Unsafe path in archive: {member.filename}") from exc
    zf.extractall(dest)


def _unwrap_single_root(project_folder: Path) -> None:
    """If restore produced a single nested root folder, lift its contents up."""
    children = [p for p in project_folder.iterdir()]
    if len(children) != 1 or not children[0].is_dir():
        return
    root = children[0]
    for item in root.iterdir():
        target = project_folder / item.name
        if target.exists():
            if target.is_dir() and not target.is_symlink():
                shutil.rmtree(target)
            else:
                target.unlink()
        shutil.move(str(item), str(target))
    root.rmdir()


def _is_same_or_nested(inner: Path, outer: Path) -> bool:
    try:
        inner.relative_to(outer)
        return True
    except ValueError:
        return False
