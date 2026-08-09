"""Tests for regenerable-folder exclusion rules."""

from backup_app.exclusions import should_exclude


def test_excludes_unity_library() -> None:
    assert should_exclude(("Library", "ArtifactDB"))
    assert should_exclude(("Assets", "Scripts", "foo.cs")) is False


def test_excludes_nested_godot_cache() -> None:
    assert should_exclude((".godot", "imported", "tex.ctex"))


def test_excludes_os_junk_files() -> None:
    assert should_exclude(("Assets", "Thumbs.db"))
    assert should_exclude((".DS_Store",))


def test_disabled_skips_nothing() -> None:
    assert should_exclude(("Library", "x"), enabled=False) is False
    assert should_exclude(("Thumbs.db",), enabled=False) is False


def test_empty_parts() -> None:
    assert should_exclude(()) is False
