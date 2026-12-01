# SPDX-FileCopyrightText: 2026 C. RACINET
#
# SPDX-License-Identifier: X11

"""Additional branch tests for API generation."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from py_doc_tools.api.generator import generate_api_docs
from py_doc_tools.api.nav import update_api_nav
from py_doc_tools.config.model import ApiConfig, DocToolsConfig
from py_doc_tools.core.console import Console
from py_doc_tools.core.exceptions import MissingConfigSectionError

if TYPE_CHECKING:
    from pathlib import Path


def test_generate_api_with_overview_intro_pre_post_and_emoji(tmp_path: Path) -> None:
    """API generator supports overview, intro, pre/post files and emojis."""
    package_dir = tmp_path / "demo"
    subdir = package_dir / "sub"
    subdir.mkdir(parents=True)

    _ = (package_dir / "__doc__.md").write_text(
        "Package intro.",
        encoding="utf-8",
    )
    _ = (package_dir / "client.py").write_text(
        "class Client:\n    pass\n",
        encoding="utf-8",
    )
    _ = (package_dir / "client.pre.md").write_text("Before.", encoding="utf-8")
    _ = (package_dir / "client.post.md").write_text("After.", encoding="utf-8")
    _ = (subdir / "tool.py").write_text(
        "class Tool:\n    pass\n",
        encoding="utf-8",
    )

    cfg = DocToolsConfig(
        project_root=tmp_path,
        docs_dir=tmp_path / "docs",
        docs_src_dir=tmp_path / "docs",
        zensical_config=tmp_path / "mkdocs.yml",
        packages=["demo"],
        use_emojis=True,
        api=ApiConfig(
            output_dir=tmp_path / "docs" / "api",
            overview_enabled=True,
            folder_intro_enabled=True,
            exclude_files=["__init__.py"],
        ),
    )

    nav = generate_api_docs(cfg, Console())

    assert "🗺️ API overview" in nav
    # Single package: the root level is removed from the menu.
    assert "📂 Demo:" not in nav
    # Folders are clickable through their index page (no "Intro" entry).
    assert "📖 Intro" not in nav
    assert "- api/demo/index.md" in nav
    assert "📄 Client: api/demo/client.md" in nav
    assert "📂 Sub:" in nav
    assert "  - api/demo/sub/index.md" in nav
    assert "📄 Tool: api/demo/sub/tool.md" in nav

    client_doc = tmp_path / "docs" / "api" / "demo" / "client.md"
    content = client_doc.read_text(encoding="utf-8")

    assert "Before." in content
    assert "::: demo.client" in content
    assert "After." in content


def test_generate_api_missing_package(tmp_path: Path) -> None:
    """Missing package directories are skipped."""
    cfg = DocToolsConfig(
        project_root=tmp_path,
        docs_dir=tmp_path / "docs",
        docs_src_dir=tmp_path / "docs",
        zensical_config=tmp_path / "mkdocs.yml",
        packages=["missing"],
        api=ApiConfig(output_dir=tmp_path / "docs" / "api"),
    )

    nav = generate_api_docs(cfg, Console())

    assert nav == ""


def test_generate_api_without_api_config(tmp_path: Path) -> None:
    """Missing API config raises a dedicated error."""
    cfg = DocToolsConfig(
        project_root=tmp_path,
        docs_dir=tmp_path / "docs",
        docs_src_dir=tmp_path / "docs",
        zensical_config=tmp_path / "mkdocs.yml",
        packages=["demo"],
        api=None,
    )

    with pytest.raises(MissingConfigSectionError, match="api"):
        _ = generate_api_docs(cfg, Console())


def test_update_api_nav_without_api_config(tmp_path: Path) -> None:
    """Missing API config raises on nav update."""
    cfg = DocToolsConfig(
        project_root=tmp_path,
        docs_dir=tmp_path / "docs",
        docs_src_dir=tmp_path / "docs",
        zensical_config=tmp_path / "mkdocs.yml",
        packages=["demo"],
        api=None,
    )

    with pytest.raises(MissingConfigSectionError, match="api"):
        update_api_nav(cfg, "")


def _make_cfg(tmp_path: Path, packages: list[str]) -> DocToolsConfig:
    return DocToolsConfig(
        project_root=tmp_path,
        docs_dir=tmp_path / "docs",
        docs_src_dir=tmp_path / "docs",
        zensical_config=tmp_path / "mkdocs.yml",
        packages=packages,
        use_emojis=True,
        api=ApiConfig(
            output_dir=tmp_path / "docs" / "api",
            overview_enabled=True,
            folder_intro_enabled=True,
            exclude_files=["__init__.py"],
        ),
    )


def test_generate_api_folder_index_lists_children(tmp_path: Path) -> None:
    """Folder index pages list sub-folders and modules as links."""
    package_dir = tmp_path / "demo"
    (package_dir / "sub").mkdir(parents=True)

    _ = (package_dir / "__doc__.md").write_text("Package intro.", encoding="utf-8")
    _ = (package_dir / "client.py").write_text(
        '"""Client helpers."""\n\nclass Client:\n    pass\n',
        encoding="utf-8",
    )
    _ = (package_dir / "sub" / "tool.py").write_text(
        "class Tool:\n    pass\n",
        encoding="utf-8",
    )

    _ = generate_api_docs(_make_cfg(tmp_path, ["demo"]), Console())

    index = (tmp_path / "docs" / "api" / "demo" / "index.md").read_text(
        encoding="utf-8",
    )

    assert "# Demo" in index
    assert "Package intro." in index
    assert "## Sous-dossiers" in index
    assert "[Sub](sub/index.md)" in index
    assert "## Modules" in index
    assert "[Client](client.md) — Client helpers." in index


def test_generate_api_module_named_like_folder_does_not_collide(
    tmp_path: Path,
) -> None:
    """A module with the same name as its folder keeps its own page."""
    folder = tmp_path / "demo" / "core"
    folder.mkdir(parents=True)

    _ = (folder / "core.py").write_text("class Core:\n    pass\n", encoding="utf-8")

    _ = generate_api_docs(_make_cfg(tmp_path, ["demo"]), Console())

    api_dir = tmp_path / "docs" / "api" / "demo" / "core"
    index = (api_dir / "index.md").read_text(encoding="utf-8")
    module = (api_dir / "core.md").read_text(encoding="utf-8")

    assert "::: demo.core.core" not in index
    assert "::: demo.core.core" in module


def test_generate_api_module_named_index_is_renamed(tmp_path: Path) -> None:
    """A module called index.py must not overwrite the folder index page."""
    package_dir = tmp_path / "demo"
    package_dir.mkdir()

    _ = (package_dir / "index.py").write_text(
        "class Idx:\n    pass\n", encoding="utf-8"
    )

    nav = generate_api_docs(_make_cfg(tmp_path, ["demo"]), Console())

    api_dir = tmp_path / "docs" / "api" / "demo"
    assert "::: demo.index" in (api_dir / "index_module.md").read_text(encoding="utf-8")
    assert "::: demo.index" not in (api_dir / "index.md").read_text(encoding="utf-8")
    assert "api/demo/index_module.md" in nav


def test_generate_api_multiple_packages_keep_root_level(tmp_path: Path) -> None:
    """With several packages, the root level stays in the menu."""
    for name in ("demo", "other"):
        package_dir = tmp_path / name
        package_dir.mkdir()
        _ = (package_dir / "mod.py").write_text("x = 1\n", encoding="utf-8")

    nav = generate_api_docs(_make_cfg(tmp_path, ["demo", "other"]), Console())

    assert "📂 Demo:" in nav
    assert "📂 Other:" in nav


def test_generate_api_overview_links_are_relative_to_api_dir(tmp_path: Path) -> None:
    """Overview links must not contain a duplicated api/ prefix."""
    package_dir = tmp_path / "demo"
    package_dir.mkdir()
    _ = (package_dir / "client.py").write_text("x = 1\n", encoding="utf-8")

    _ = generate_api_docs(_make_cfg(tmp_path, ["demo"]), Console())

    overview = (tmp_path / "docs" / "api" / "api_overview.md").read_text(
        encoding="utf-8",
    )

    assert "[Client](demo/client.md)" in overview
    assert "(api/demo/client.md)" not in overview
