"""Tests for regenerable-folder exclusion rules."""

from pathlib import Path

from game_backup_manager.exclusions import iter_project_files, should_skip


def test_should_skip_unity_library():
    assert should_skip("Library/Artifacts/foo")
    assert should_skip("library/artifacts/foo")
    assert should_skip(Path("Temp/file.txt"))


def test_should_skip_unreal_and_godot():
    assert should_skip("Intermediate/Build/Win64/x.cpp")
    assert should_skip("Binaries/Win64/Game.exe")
    assert should_skip("DerivedDataCache/cache.bin")
    assert should_skip(".godot/imported/sprite.png")


def test_should_not_skip_source_assets():
    assert not should_skip("Assets/Scripts/Player.cs", is_dir=False)
    assert not should_skip("Content/Maps/Main.umap", is_dir=False)
    assert not should_skip("scenes/level1.tscn", is_dir=False)
    assert not should_skip("README.md", is_dir=False)


def test_should_skip_junk_files():
    assert should_skip("Textures/Thumbs.db", is_dir=False)
    assert should_skip(".DS_Store", is_dir=False)


def test_iter_project_files_prunes_dirs(tmp_path: Path):
    (tmp_path / "Assets" / "Scripts").mkdir(parents=True)
    (tmp_path / "Library" / "Artifacts").mkdir(parents=True)
    (tmp_path / "Temp").mkdir()
    (tmp_path / "Assets" / "Scripts" / "Player.cs").write_text("class Player {}", encoding="utf-8")
    (tmp_path / "Library" / "Artifacts" / "cache").write_text("x", encoding="utf-8")
    (tmp_path / "Temp" / "log.txt").write_text("log", encoding="utf-8")
    (tmp_path / "ProjectSettings" / "ProjectVersion.txt").parent.mkdir(parents=True)
    (tmp_path / "ProjectSettings" / "ProjectVersion.txt").write_text("2022.3", encoding="utf-8")

    files = sorted(rel for _, rel in iter_project_files(tmp_path))
    assert files == [
        "Assets/Scripts/Player.cs",
        "ProjectSettings/ProjectVersion.txt",
    ]
