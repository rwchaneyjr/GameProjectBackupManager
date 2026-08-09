"""Core backup create / list / restore / delete / prune operations."""

from __future__ import annotations

import re
import shutil
import zipfile
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from game_backup_manager.exclusions import (
    DEFAULT_SKIP_DIR_NAMES,
    DEFAULT_SKIP_FILE_NAMES,
    iter_project_files,
)

# ProjectName_YYYY-MM-DD_NN.zip
BACKUP_NAME_RE = re.compile(
    r"^(?P<name>.+)_(?P<date>\d{4}-\d{2}-\d{2})_(?P<seq>\d{2})\.zip$",
    re.IGNORECASE,
)


@dataclass(frozen=True, order=True)
class BackupInfo:
    """Metadata for a single backup ZIP in the backup folder."""

    path: Path
    project_name: str
    backup_date: date
    sequence: int
    size_bytes: int
    modified: datetime

    @property
    def filename(self) -> str:
        return self.path.name

    def display_size(self) -> str:
        size = float(self.size_bytes)
        for unit in ("B", "KB", "MB", "GB"):
            if size < 1024 or unit == "GB":
                if unit == "B":
                    return f"{int(size)} {unit}"
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{self.size_bytes} B"


def sanitize_project_name(name: str) -> str:
    """Make a folder name safe for use in backup filenames."""
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name.strip())
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" ._")
    return cleaned or "Project"


def project_name_from_path(project_folder: Path) -> str:
    return sanitize_project_name(project_folder.resolve().name)


def next_backup_filename(
    backup_folder: Path,
    project_name: str,
    on_date: date | None = None,
) -> str:
    """
    Return the next available filename: ProjectName_YYYY-MM-DD_NN.zip.

    Sequence NN starts at 01 and increments for backups of the same project
    and calendar day already present in *backup_folder*.
    """
    day = on_date or date.today()
    day_str = day.isoformat()
    safe_name = sanitize_project_name(project_name)
    prefix = f"{safe_name}_{day_str}_"
    max_seq = 0
    if backup_folder.is_dir():
        for entry in backup_folder.iterdir():
            if not entry.is_file():
                continue
            match = BACKUP_NAME_RE.match(entry.name)
            if not match:
                continue
            if sanitize_project_name(match.group("name")) != safe_name:
                continue
            if match.group("date") != day_str:
                continue
            max_seq = max(max_seq, int(match.group("seq")))
    next_seq = max_seq + 1
    if next_seq > 99:
        raise ValueError(
            f"Too many backups for {safe_name} on {day_str} (max 99). "
            "Delete some backups or wait until tomorrow."
        )
    return f"{safe_name}_{day_str}_{next_seq:02d}.zip"


def parse_backup_filename(path: Path) -> BackupInfo | None:
    """Parse a backup ZIP path into BackupInfo, or None if the name does not match."""
    match = BACKUP_NAME_RE.match(path.name)
    if not match or not path.is_file():
        return None
    try:
        backup_date = date.fromisoformat(match.group("date"))
        sequence = int(match.group("seq"))
        stat = path.stat()
    except (ValueError, OSError):
        return None
    return BackupInfo(
        path=path,
        project_name=match.group("name"),
        backup_date=backup_date,
        sequence=sequence,
        size_bytes=stat.st_size,
        modified=datetime.fromtimestamp(stat.st_mtime),
    )


def list_backups(
    backup_folder: Path,
    *,
    project_name: str | None = None,
) -> list[BackupInfo]:
    """
    List backup ZIPs in *backup_folder*, newest first.

    When *project_name* is set, only backups for that project are returned
    (name comparison uses sanitized names).
    """
    if not backup_folder.is_dir():
        return []
    safe = sanitize_project_name(project_name) if project_name else None
    results: list[BackupInfo] = []
    for entry in backup_folder.iterdir():
        info = parse_backup_filename(entry)
        if info is None:
            continue
        if safe is not None and sanitize_project_name(info.project_name) != safe:
            continue
        results.append(info)
    results.sort(key=lambda b: (b.backup_date, b.sequence, b.modified), reverse=True)
    return results


def create_backup(
    project_folder: Path,
    backup_folder: Path,
    *,
    on_date: date | None = None,
    skip_dir_names: frozenset[str] | set[str] = DEFAULT_SKIP_DIR_NAMES,
    skip_file_names: frozenset[str] | set[str] = DEFAULT_SKIP_FILE_NAMES,
    progress_callback=None,
) -> BackupInfo:
    """
    Create a timestamped ZIP of *project_folder* inside *backup_folder*.

    Skips regenerable engine folders. Returns BackupInfo for the new archive.
    """
    project_folder = project_folder.resolve()
    backup_folder = backup_folder.resolve()
    if not project_folder.is_dir():
        raise FileNotFoundError(f"Project folder not found: {project_folder}")
    backup_folder.mkdir(parents=True, exist_ok=True)

    name = project_name_from_path(project_folder)
    filename = next_backup_filename(backup_folder, name, on_date=on_date)
    dest = backup_folder / filename

    files = list(
        iter_project_files(
            project_folder,
            skip_dir_names=skip_dir_names,
            skip_file_names=skip_file_names,
        )
    )
    total = len(files)
    if progress_callback:
        progress_callback(0, total, "Starting backup…")

    # Write to a temp name then rename for atomicity on the same volume.
    temp_dest = dest.with_suffix(dest.suffix + ".partial")
    try:
        if temp_dest.exists():
            temp_dest.unlink()
        with zipfile.ZipFile(
            temp_dest,
            mode="w",
            compression=zipfile.ZIP_DEFLATED,
            compresslevel=6,
        ) as zf:
            # Store project files under a root folder matching the project name.
            for index, (abs_path, rel_posix) in enumerate(files, start=1):
                arcname = f"{name}/{rel_posix}"
                zf.write(abs_path, arcname)
                if progress_callback and (index % 25 == 0 or index == total):
                    progress_callback(index, total, rel_posix)
        temp_dest.replace(dest)
    except Exception:
        if temp_dest.exists():
            try:
                temp_dest.unlink()
            except OSError:
                pass
        raise

    info = parse_backup_filename(dest)
    if info is None:
        raise RuntimeError(f"Created backup but failed to parse: {dest}")
    if progress_callback:
        progress_callback(total, total, f"Done: {dest.name}")
    return info


def restore_backup(
    backup_path: Path,
    destination: Path,
    *,
    clear_destination: bool = False,
    progress_callback=None,
) -> Path:
    """
    Extract *backup_path* into *destination*.

    The ZIP is expected to contain a single top-level project folder. Files are
    extracted into *destination* (created if needed). When *clear_destination*
    is True, existing contents of *destination* are removed first.
    """
    backup_path = backup_path.resolve()
    destination = destination.resolve()
    if not backup_path.is_file():
        raise FileNotFoundError(f"Backup not found: {backup_path}")
    if not zipfile.is_zipfile(backup_path):
        raise ValueError(f"Not a valid ZIP archive: {backup_path}")

    if clear_destination and destination.exists():
        for child in destination.iterdir():
            if child.is_dir():
                shutil.rmtree(child)
            else:
                child.unlink()
    destination.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(backup_path, "r") as zf:
        members = zf.infolist()
        total = len(members)
        if progress_callback:
            progress_callback(0, total, "Starting restore…")
        for index, member in enumerate(members, start=1):
            # Prevent Zip Slip: ensure extracted path stays under destination.
            target = (destination / member.filename).resolve()
            try:
                target.relative_to(destination)
            except ValueError as exc:
                raise ValueError(f"Unsafe path in archive: {member.filename}") from exc
            zf.extract(member, destination)
            if progress_callback and (index % 25 == 0 or index == total):
                progress_callback(index, total, member.filename)

    if progress_callback:
        progress_callback(total, total, f"Restored to {destination}")
    return destination


def delete_backup(backup_path: Path) -> None:
    """Delete a single backup ZIP file."""
    backup_path = backup_path.resolve()
    if not backup_path.is_file():
        raise FileNotFoundError(f"Backup not found: {backup_path}")
    if backup_path.suffix.lower() != ".zip":
        raise ValueError(f"Refusing to delete non-ZIP file: {backup_path}")
    backup_path.unlink()


def prune_backups(
    backup_folder: Path,
    keep_last: int,
    *,
    project_name: str | None = None,
) -> list[BackupInfo]:
    """
    Keep only the newest *keep_last* backups; delete the rest.

    Returns the list of deleted BackupInfo objects.
    """
    if keep_last < 1:
        raise ValueError("keep_last must be >= 1")
    backups = list_backups(backup_folder, project_name=project_name)
    to_delete = backups[keep_last:]
    deleted: list[BackupInfo] = []
    for info in to_delete:
        try:
            delete_backup(info.path)
            deleted.append(info)
        except OSError:
            continue
    return deleted
