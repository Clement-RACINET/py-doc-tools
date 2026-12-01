# SPDX-FileCopyrightText: 2026 C. RACINET
#
# SPDX-License-Identifier: X11

"""Tests for class diagram generation."""

from __future__ import annotations

from typing import TYPE_CHECKING, cast

import pytest

from py_doc_tools.config.model import DiagramsConfig, DocToolsConfig
from py_doc_tools.core.console import Console
from py_doc_tools.core.exceptions import MissingConfigSectionError
from py_doc_tools.diagrams.generator import generate_class_diagram_docs

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


def _make_config(**kwargs: object) -> DocToolsConfig:
    config_cls = cast("Callable[..., DocToolsConfig]", DocToolsConfig)
    return config_cls(**kwargs)


def _make_diagrams_config(**kwargs: object) -> DiagramsConfig:
    config_cls = cast("Callable[..., DiagramsConfig]", DiagramsConfig)
    return config_cls(**kwargs)


def _base_config(
    tmp_path: Path,
    diagrams: DiagramsConfig | None,
) -> DocToolsConfig:
    return _make_config(
        project_root=tmp_path,
        docs_dir=tmp_path / "docs",
        docs_src_dir=tmp_path / "docs",
        zensical_config=tmp_path / "mkdocs.yml",
        packages=["demo"],
        enable_diagrams=diagrams is not None,
        diagrams=diagrams,
    )


def _write_classes(
    path: Path,
    names: list[str],
    bases: dict[str, str] | None = None,
) -> None:
    """Write a module defining the given classes."""
    bases = bases or {}
    lines: list[str] = []
    for name in names:
        parent = f"({bases[name]})" if name in bases else ""
        lines.append(f"class {name}{parent}:\n    pass\n")
    _ = path.write_text("\n".join(lines), encoding="utf-8")


def test_generate_class_diagram_docs(tmp_path: Path) -> None:
    """Diagram generator extracts classes and inheritance."""
    src = tmp_path / "src"
    src.mkdir()

    _ = (src / "models.py").write_text(
        """
class Base:
    pass

class Child(Base):
    pass

class _Private:
    pass
""".strip(),
        encoding="utf-8",
    )

    output = tmp_path / "docs" / "diagrams" / "classes.md"

    cfg = _base_config(
        tmp_path,
        _make_diagrams_config(
            output_file=output,
            scan_roots=[src],
            title="Project classes",
            exclude_dirs=[],
            exclude_files=[],
            include_private=False,
        ),
    )

    code = generate_class_diagram_docs(cfg, Console())

    assert code == 0
    content = output.read_text(encoding="utf-8")
    assert "# Project classes" in content
    assert "classDiagram" in content
    assert "class Base" in content
    assert "class Child" in content
    assert "Base <|-- Child" in content
    assert "_Private" not in content


def test_generate_class_diagram_docs_include_private(tmp_path: Path) -> None:
    """Diagram generator can include private classes."""
    src = tmp_path / "src"
    src.mkdir()
    _ = (src / "private.py").write_text("class _Private:\n    pass\n", encoding="utf-8")

    output = tmp_path / "docs" / "classes.md"
    cfg = _base_config(
        tmp_path,
        _make_diagrams_config(
            output_file=output,
            scan_roots=[src],
            include_private=True,
        ),
    )

    code = generate_class_diagram_docs(cfg, Console())

    assert code == 0
    assert "`_Private`" in output.read_text(encoding="utf-8")


def test_generate_class_diagram_docs_skips_invalid_and_excluded(
    tmp_path: Path,
) -> None:
    """Diagram generator skips syntax errors, non-Python files and excluded paths."""
    src = tmp_path / "src"
    excluded = src / "__pycache__"
    src.mkdir()
    excluded.mkdir()

    _ = (src / "bad.py").write_text("class Broken(:\n", encoding="utf-8")
    _ = (src / "skip.txt").write_text("class NotPython:\n    pass\n", encoding="utf-8")
    _ = (src / "skip.py").write_text("class Skipped:\n    pass\n", encoding="utf-8")
    _ = (excluded / "ignored.py").write_text(
        "class Ignored:\n    pass\n",
        encoding="utf-8",
    )

    output = tmp_path / "docs" / "classes.md"
    cfg = _base_config(
        tmp_path,
        _make_diagrams_config(
            output_file=output,
            scan_roots=[src],
            exclude_dirs=["__pycache__"],
            exclude_files=["skip.py"],
        ),
    )

    code = generate_class_diagram_docs(cfg, Console())

    assert code == 0
    content = output.read_text(encoding="utf-8")
    assert "Ignored" not in content
    assert "NotPython" not in content
    assert "Skipped" not in content


def test_generate_class_diagram_docs_keeps_non_excluded_nested_file(
    tmp_path: Path,
) -> None:
    """Diagram generator keeps nested files when exclude rules do not match."""
    src = tmp_path / "src"
    package = src / "package"
    package.mkdir(parents=True)

    _ = (package / "models.py").write_text(
        "class NestedModel:\n    pass\n",
        encoding="utf-8",
    )

    output = tmp_path / "docs" / "classes.md"
    cfg = _base_config(
        tmp_path,
        _make_diagrams_config(
            output_file=output,
            scan_roots=[src],
            exclude_dirs=["ignored"],
            exclude_files=["*.txt"],
        ),
    )

    code = generate_class_diagram_docs(cfg, Console())

    assert code == 0
    assert "`NestedModel`" in output.read_text(encoding="utf-8")


def test_generate_class_diagram_docs_missing_roots(tmp_path: Path) -> None:
    """Diagram generator ignores missing roots."""
    output = tmp_path / "docs" / "classes.md"
    cfg = _base_config(
        tmp_path,
        _make_diagrams_config(
            output_file=output,
            scan_roots=[tmp_path / "missing"],
        ),
    )

    code = generate_class_diagram_docs(cfg, Console())

    assert code == 0
    content = output.read_text(encoding="utf-8")
    assert "Aucune classe trouvée." in content
    assert "```mermaid" not in content


def test_generate_class_diagram_docs_multiple_roots(tmp_path: Path) -> None:
    """Diagram generator scans multiple configured roots."""
    first_src = tmp_path / "first"
    second_src = tmp_path / "second"
    first_src.mkdir()
    second_src.mkdir()

    _ = (first_src / "alpha.py").write_text(
        "class Alpha:\n    pass\n",
        encoding="utf-8",
    )
    _ = (second_src / "beta.py").write_text(
        "class Beta:\n    pass\n",
        encoding="utf-8",
    )

    output = tmp_path / "docs" / "classes.md"
    cfg = _base_config(
        tmp_path,
        _make_diagrams_config(
            output_file=output,
            scan_roots=[first_src, second_src],
            title="Multiple roots",
        ),
    )

    code = generate_class_diagram_docs(cfg, Console())

    assert code == 0
    content = output.read_text(encoding="utf-8")
    assert "# Multiple roots" in content
    assert "`Alpha`" in content
    assert "`Beta`" in content


def test_generate_class_diagram_docs_handles_nested_inheritance(
    tmp_path: Path,
) -> None:
    """Diagram generator extracts inheritance chains."""
    src = tmp_path / "src"
    src.mkdir()

    _ = (src / "inheritance.py").write_text(
        """
class GrandParent:
    pass

class Parent(GrandParent):
    pass

class Child(Parent):
    pass
""".strip(),
        encoding="utf-8",
    )

    output = tmp_path / "docs" / "classes.md"
    cfg = _base_config(
        tmp_path,
        _make_diagrams_config(
            output_file=output,
            scan_roots=[src],
        ),
    )

    code = generate_class_diagram_docs(cfg, Console())

    assert code == 0
    content = output.read_text(encoding="utf-8")
    assert "class GrandParent" in content
    assert "class Parent" in content
    assert "class Child" in content
    assert "GrandParent <|-- Parent" in content
    assert "Parent <|-- Child" in content


def test_generate_class_diagram_docs_handles_empty_python_file(
    tmp_path: Path,
) -> None:
    """Diagram generator writes a clear page when there is no class."""
    src = tmp_path / "src"
    src.mkdir()
    _ = (src / "empty.py").write_text("", encoding="utf-8")

    output = tmp_path / "docs" / "classes.md"
    cfg = _base_config(
        tmp_path,
        _make_diagrams_config(
            output_file=output,
            scan_roots=[src],
            title="Empty diagram",
        ),
    )

    code = generate_class_diagram_docs(cfg, Console())

    assert code == 0
    content = output.read_text(encoding="utf-8")
    assert "# Empty diagram" in content
    assert "Aucune classe trouvée." in content
    assert "```mermaid" not in content


def test_generate_class_diagram_docs_handles_complex_base_expressions(
    tmp_path: Path,
) -> None:
    """Diagram generator handles attribute, subscript and unsupported base nodes."""
    src = tmp_path / "src"
    src.mkdir()

    _ = (src / "complex_bases.py").write_text(
        """
class AttributeChild(pkg.ExternalBase):
    pass

class SubscriptChild(list[int]):
    pass

class UnsupportedChild(42):
    pass
""".strip(),
        encoding="utf-8",
    )

    output = tmp_path / "docs" / "classes.md"
    cfg = _base_config(
        tmp_path,
        _make_diagrams_config(
            output_file=output,
            scan_roots=[src],
            title="Complex bases",
            include_private=True,
        ),
    )

    code = generate_class_diagram_docs(cfg, Console())

    assert code == 0
    content = output.read_text(encoding="utf-8")

    assert "class AttributeChild" in content
    assert "class SubscriptChild" in content
    # No usable base: the class has no link, so it is listed, not drawn.
    assert "`UnsupportedChild`" in content

    assert "ExternalBase <|-- AttributeChild" in content
    assert "list <|-- SubscriptChild" in content
    assert "<|-- UnsupportedChild" not in content


def test_generate_class_diagram_docs_missing_config(tmp_path: Path) -> None:
    """Missing diagrams config raises a dedicated error."""
    cfg = _base_config(tmp_path, None)

    with pytest.raises(MissingConfigSectionError, match="diagrams"):
        _ = generate_class_diagram_docs(cfg, Console())


def test_generate_class_diagram_docs_splits_big_projects(tmp_path: Path) -> None:
    """Folders are split into sub-pages when there are too many classes."""
    src = tmp_path / "src"
    (src / "a").mkdir(parents=True)
    (src / "b").mkdir()
    # Every class inherits from the first one, so a diagram is drawn.
    _write_classes(
        src / "a" / "m.py",
        [f"A{i}" for i in range(25)],
        bases={f"A{i}": "A0" for i in range(1, 25)},
    )
    _write_classes(
        src / "b" / "m.py",
        [f"B{i}" for i in range(25)],
        bases={f"B{i}": "B0" for i in range(1, 25)},
    )

    output = tmp_path / "docs" / "classes.md"
    cfg = _base_config(
        tmp_path,
        _make_diagrams_config(output_file=output, scan_roots=[src]),
    )

    assert generate_class_diagram_docs(cfg, Console()) == 0

    root = output.read_text(encoding="utf-8")
    sub_a = tmp_path / "docs" / "classes" / "a" / "index.md"
    sub_b = tmp_path / "docs" / "classes" / "b" / "index.md"

    assert sub_a.exists()
    assert sub_b.exists()
    assert "classes/a/index.md" in root
    assert "classes/b/index.md" in root
    assert "## Diagramme global" in root

    sub_content = sub_a.read_text(encoding="utf-8")
    assert "← Retour à" in sub_content
    assert "```mermaid" in sub_content
    assert "class A0" in sub_content
    assert "class B0" not in sub_content


def test_generate_class_diagram_docs_shows_external_bases(tmp_path: Path) -> None:
    """A parent class located in another folder is shown as an external node."""
    src = tmp_path / "src"
    (src / "a").mkdir(parents=True)
    (src / "b").mkdir()
    _write_classes(src / "a" / "m.py", [f"A{i}" for i in range(25)] + ["Base"])
    _write_classes(
        src / "b" / "m.py",
        [f"B{i}" for i in range(25)],
        bases={"B0": "Base"},
    )

    output = tmp_path / "docs" / "classes.md"
    cfg = _base_config(
        tmp_path,
        _make_diagrams_config(output_file=output, scan_roots=[src]),
    )

    assert generate_class_diagram_docs(cfg, Console()) == 0

    sub_b = (tmp_path / "docs" / "classes" / "b" / "index.md").read_text(
        encoding="utf-8",
    )
    assert 'class Base["Base (a.m)"]' in sub_b
    assert "Base <|-- B0" in sub_b
    assert "cssClass" in sub_b


def test_generate_class_diagram_docs_keeps_same_name_classes_apart(
    tmp_path: Path,
) -> None:
    """Two classes with the same name in different modules stay distinct."""
    src = tmp_path / "src"
    src.mkdir()
    _write_classes(src / "a.py", ["Dup"])
    _write_classes(src / "b.py", ["Dup"])

    output = tmp_path / "docs" / "classes.md"
    cfg = _base_config(
        tmp_path,
        _make_diagrams_config(output_file=output, scan_roots=[src]),
    )

    assert generate_class_diagram_docs(cfg, Console()) == 0

    content = output.read_text(encoding="utf-8")
    assert "`a` : `Dup`" in content
    assert "`b` : `Dup`" in content


def test_generate_class_diagram_docs_ignores_generic_bases(tmp_path: Path) -> None:
    """ABC and similar bases are not drawn, library bases like Enum are."""
    src = tmp_path / "src"
    src.mkdir()
    _write_classes(src / "m.py", ["X", "Y"], bases={"X": "ABC", "Y": "Enum"})

    output = tmp_path / "docs" / "classes.md"
    cfg = _base_config(
        tmp_path,
        _make_diagrams_config(output_file=output, scan_roots=[src]),
    )

    assert generate_class_diagram_docs(cfg, Console()) == 0

    content = output.read_text(encoding="utf-8")
    assert "ABC" not in content
    assert "Enum <|-- Y" in content


def test_generate_class_diagram_docs_writes_viewer_assets(tmp_path: Path) -> None:
    """The zoom/scroll viewer files are written next to the sub-pages."""
    src = tmp_path / "src"
    src.mkdir()
    _write_classes(src / "m.py", ["A"])

    output = tmp_path / "docs" / "classes.md"
    cfg = _base_config(
        tmp_path,
        _make_diagrams_config(output_file=output, scan_roots=[src]),
    )

    assert generate_class_diagram_docs(cfg, Console()) == 0

    assets = tmp_path / "docs" / "classes" / "assets"
    assert (assets / "diagram-viewer.css").exists()
    assert (assets / "diagram-viewer.js").exists()


def test_generate_class_diagram_docs_lists_isolated_classes(tmp_path: Path) -> None:
    """Classes without inheritance link are listed, not drawn."""
    src = tmp_path / "src"
    src.mkdir()
    _write_classes(
        src / "m.py",
        ["Alone", "Parent", "Child"],
        bases={"Child": "Parent"},
    )

    output = tmp_path / "docs" / "classes.md"
    cfg = _base_config(
        tmp_path,
        _make_diagrams_config(output_file=output, scan_roots=[src]),
    )

    assert generate_class_diagram_docs(cfg, Console()) == 0

    content = output.read_text(encoding="utf-8")
    assert "direction LR" in content
    assert "Parent <|-- Child" in content
    assert "class Alone" not in content
    assert "`Alone`" in content


def test_generate_class_diagram_docs_writes_nav(tmp_path: Path) -> None:
    """The navigation is written between the markers of mkdocs.yml."""
    src = tmp_path / "src"
    (src / "a").mkdir(parents=True)
    (src / "b").mkdir()
    _write_classes(src / "a" / "m.py", [f"A{i}" for i in range(25)])
    _write_classes(src / "b" / "m.py", [f"B{i}" for i in range(25)])

    marker_start = "      # --- AUTOGEN_DIAGRAMS_CLASSES_START ---"
    marker_end = "      # --- AUTOGEN_DIAGRAMS_CLASSES_END ---"
    zensical = tmp_path / "mkdocs.yml"
    _ = zensical.write_text(
        "\n".join(["nav:", "  - Classes:", marker_start, marker_end, ""]),
        encoding="utf-8",
    )

    output = tmp_path / "docs" / "classes.md"
    cfg = _base_config(
        tmp_path,
        _make_diagrams_config(output_file=output, scan_roots=[src]),
    )

    assert generate_class_diagram_docs(cfg, Console()) == 0

    content = zensical.read_text(encoding="utf-8")
    assert "classes.md" in content
    assert "classes/a/index.md" in content
    assert "classes/b/index.md" in content
    assert "AUTOGEN_DIAGRAMS_CLASSES_START" in content
