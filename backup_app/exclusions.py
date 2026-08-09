"""Default folder/file exclusions for common game engines and tooling."""

from __future__ import annotations

# Directory names skipped when "Skip regenerable folders" is enabled.
# These are typically rebuilt by the engine/toolchain and bloat backups.
DEFAULT_EXCLUDE_DIRS: frozenset[str] = frozenset(
    {
        # Unity
        "Library",
        "Temp",
        "Obj",
        "Logs",
        "MemoryCaptures",
        "Recordings",
        # Unreal
        "Intermediate",
        "DerivedDataCache",
        "Binaries",
        # Godot
        ".godot",
        # Defold / general build
        "build",
        # Node / web tooling sometimes used with games
        "node_modules",
        # Python / caches
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        # IDE / VCS (optional weight savers)
        ".vs",
        ".vscode",
        ".idea",
        ".git",
    }
)

DEFAULT_EXCLUDE_FILES: frozenset[str] = frozenset(
    {
        ".DS_Store",
        "Thumbs.db",
        "desktop.ini",
    }
)


def should_exclude(
    relative_parts: tuple[str, ...],
    *,
    exclude_dirs: frozenset[str] | set[str] = DEFAULT_EXCLUDE_DIRS,
    exclude_files: frozenset[str] | set[str] = DEFAULT_EXCLUDE_FILES,
    enabled: bool = True,
) -> bool:
    """Return True if a path (as parts relative to project root) should be skipped."""
    if not enabled or not relative_parts:
        return False

    name = relative_parts[-1]
    if name in exclude_files:
        return True

    return any(part in exclude_dirs for part in relative_parts)
