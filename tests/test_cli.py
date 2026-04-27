from pathlib import Path

import pytest

from design_smoke.cli import PROJECT_CONFIG_FILENAME, create_project


def test_create_project_creates_directory_and_config(tmp_path: Path):
    projects_root = tmp_path / "projects"
    project_dir = create_project(
        projects_root=projects_root,
        project_name="my-site",
        base_url="https://example.com",
    )

    assert project_dir.exists()
    assert (project_dir / PROJECT_CONFIG_FILENAME).exists()
    assert (project_dir / "runs").exists()


def test_create_project_rejects_duplicate(tmp_path: Path):
    projects_root = tmp_path / "projects"
    create_project(projects_root, "my-site", "https://example.com")
    with pytest.raises(FileExistsError):
        create_project(projects_root, "my-site", "https://example.com")
