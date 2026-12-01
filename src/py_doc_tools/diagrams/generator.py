# SPDX-FileCopyrightText: 2026 C. RACINET
#
# SPDX-License-Identifier: X11

"""Class diagram generation using Python AST.

The class hierarchy is split into several Mermaid diagrams, following the
folder structure of the scanned packages:

* a folder whose subtree has at most ``max_classes_per_diagram`` classes
  gets a single diagram;
* a bigger folder gets an index page linking to its sub-folders, plus a
  diagram of the classes it directly contains;
* the root page (``output_file``) can also show a global diagram.
"""

from __future__ import annotations

import ast
import fnmatch
import os
import re
import shutil
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from py_doc_tools.core.exceptions import MissingConfigSectionError
from py_doc_tools.core.titles import human_title

if TYPE_CHECKING:
    from py_doc_tools.config.model import DocToolsConfig
    from py_doc_tools.core.console import Console


# Defaults used when the options are not (yet) present in the configuration.
DEFAULT_MAX_CLASSES_PER_DIAGRAM = 40
DEFAULT_GLOBAL_DIAGRAM = True
DEFAULT_SHOW_EXTERNAL_BASES = True
DEFAULT_IGNORED_BASES = (
    "object",
    "ABC",
    "Generic",
    "Protocol",
    "NamedTuple",
    "TypedDict",
)

INDEX_PAGE_NAME = "index.md"

# Labels written in the generated pages.
_LABEL_SUBFOLDERS = "Sous-dossiers"
_LABEL_MODULES = "Modules"
_LABEL_OWN = "Classes de ce dossier"
_LABEL_GLOBAL = "Diagramme global"
_LABEL_BACK = "← Retour à"
_LABEL_NO_CLASS = "Aucune classe trouvée."

_EXTERNAL_STYLE = (
    "    classDef external fill:#eeeeee,stroke:#999999,"
    "stroke-dasharray:4 4,color:#555555"
)


@dataclass(frozen=True, slots=True)
class ClassInfo:
    """Extracted class information."""

    name: str
    module: str
    bases: list[str]

    @property
    def key(self) -> tuple[str, str]:
        """Return an identifier unique to the class (module + name)."""
        return (self.module, self.name)

    @property
    def folder(self) -> tuple[str, ...]:
        """Return the folder path of the module containing the class."""
        return tuple(self.module.split(".")[:-1])


@dataclass(slots=True)
class _Folder:
    """Folder of the class tree."""

    path: tuple[str, ...]
    own: list[ClassInfo] = field(default_factory=list)
    children: dict[str, _Folder] = field(default_factory=dict)

    def total(self) -> int:
        return len(self.own) + sum(c.total() for c in self.children.values())

    def all_classes(self) -> list[ClassInfo]:
        result = list(self.own)
        for name in sorted(self.children):
            result.extend(self.children[name].all_classes())
        return result


@dataclass(slots=True)
class _Context:
    """Settings and shared state used while building the pages."""

    title: str
    out_file: Path
    base_dir: Path
    max_classes: int
    global_diagram: bool
    show_external: bool
    ignored_bases: frozenset[str]
    by_name: dict[str, list[ClassInfo]]
    name_counts: Counter[str]
    pages: dict[Path, str] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def generate_class_diagram_docs(
    cfg: DocToolsConfig,
    console: Console,
) -> int:
    """Generate the Mermaid class diagram pages.

    Args:
        cfg: Root tool configuration.
        console: Console logger.

    Returns:
        Process exit code.
    """
    if cfg.diagrams is None:
        msg = "diagrams"
        raise MissingConfigSectionError(msg)

    classes = _unique_classes(_collect_classes(cfg))
    ctx = _make_context(cfg, classes)

    if ctx.base_dir.exists():
        shutil.rmtree(ctx.base_dir)

    _emit_folder(ctx, _build_tree(classes), parent=None)

    for page_path, content in ctx.pages.items():
        page_path.parent.mkdir(parents=True, exist_ok=True)
        _ = page_path.write_text(content, encoding="utf-8")

    console.ok(
        f"Class diagram generated: {ctx.out_file} ({len(ctx.pages)} page(s))",
    )
    return 0


def _make_context(cfg: DocToolsConfig, classes: list[ClassInfo]) -> _Context:
    diagrams = cfg.diagrams
    if diagrams is None:
        msg = "diagrams"
        raise MissingConfigSectionError(msg)

    by_name: dict[str, list[ClassInfo]] = {}
    for class_info in classes:
        by_name.setdefault(class_info.name, []).append(class_info)

    max_classes = int(
        getattr(diagrams, "max_classes_per_diagram", DEFAULT_MAX_CLASSES_PER_DIAGRAM),
    )

    return _Context(
        title=diagrams.title,
        out_file=diagrams.output_file,
        base_dir=diagrams.output_file.with_suffix(""),
        max_classes=max(1, max_classes),
        global_diagram=bool(
            getattr(diagrams, "global_diagram", DEFAULT_GLOBAL_DIAGRAM),
        ),
        show_external=bool(
            getattr(diagrams, "show_external_bases", DEFAULT_SHOW_EXTERNAL_BASES),
        ),
        ignored_bases=frozenset(
            getattr(diagrams, "ignored_bases", DEFAULT_IGNORED_BASES),
        ),
        by_name=by_name,
        name_counts=Counter(class_info.name for class_info in classes),
    )


# ---------------------------------------------------------------------------
# Class collection
# ---------------------------------------------------------------------------


def _collect_classes(cfg: DocToolsConfig) -> list[ClassInfo]:
    if cfg.diagrams is None:
        msg = "diagrams"
        raise MissingConfigSectionError(msg)

    classes: list[ClassInfo] = []
    several_roots = len(cfg.diagrams.scan_roots) > 1

    for root in cfg.diagrams.scan_roots:
        if not root.exists():
            continue

        # With several roots, the root name keeps their classes apart.
        prefix = root.name if several_roots else ""

        for file_path in sorted(root.rglob("*.py")):
            if _should_skip(
                file_path=file_path,
                root=root,
                exclude_dirs=cfg.diagrams.exclude_dirs,
                exclude_files=cfg.diagrams.exclude_files,
            ):
                continue

            classes.extend(
                _extract_classes(
                    file_path=file_path,
                    root=root,
                    include_private=cfg.diagrams.include_private,
                    prefix=prefix,
                ),
            )

    return classes


def _unique_classes(classes: list[ClassInfo]) -> list[ClassInfo]:
    """Drop classes defined twice with the same module and name."""
    seen: dict[tuple[str, str], ClassInfo] = {}
    for class_info in classes:
        _ = seen.setdefault(class_info.key, class_info)
    return list(seen.values())


def _extract_classes(
    *,
    file_path: Path,
    root: Path,
    include_private: bool,
    prefix: str = "",
) -> list[ClassInfo]:
    try:
        tree = ast.parse(file_path.read_text(encoding="utf-8"))
    except (SyntaxError, UnicodeDecodeError):
        return []

    parts = file_path.relative_to(root).with_suffix("").parts
    module = ".".join((prefix, *parts) if prefix else parts)
    classes: list[ClassInfo] = []

    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef):
            continue

        if not include_private and node.name.startswith("_"):
            continue

        classes.append(
            ClassInfo(
                name=node.name,
                module=module,
                bases=[_base_name(base) for base in node.bases],
            ),
        )

    return classes


def _base_name(node: ast.expr) -> str:
    if isinstance(node, ast.Name):
        return node.id

    if isinstance(node, ast.Attribute):
        parent = _base_name(node.value)
        if parent:
            return f"{parent}.{node.attr}"
        return node.attr

    if isinstance(node, ast.Subscript):
        return _base_name(node.value)

    return ""


# ---------------------------------------------------------------------------
# Page building
# ---------------------------------------------------------------------------


def _build_tree(classes: list[ClassInfo]) -> _Folder:
    root = _Folder(path=())
    for class_info in classes:
        node = root
        folder = class_info.folder
        for index, part in enumerate(folder):
            node = node.children.setdefault(
                part,
                _Folder(path=folder[: index + 1]),
            )
        node.own.append(class_info)
    return root


def _folder_page_path(ctx: _Context, folder_path: tuple[str, ...]) -> Path:
    if not folder_path:
        return ctx.out_file
    return ctx.base_dir.joinpath(*folder_path) / INDEX_PAGE_NAME


def _module_page_path(
    ctx: _Context,
    folder_path: tuple[str, ...],
    stem: str,
) -> Path:
    # The "module_" prefix can never collide with "index.md".
    return ctx.base_dir.joinpath(*folder_path) / f"module_{stem}.md"


def _link(from_page: Path, to_page: Path) -> str:
    return Path(os.path.relpath(to_page, from_page.parent)).as_posix()


def _count_label(count: int) -> str:
    return f"{count} classe" if count == 1 else f"{count} classes"


def _back_link(page: Path, parent: tuple[Path, str] | None) -> list[str]:
    if parent is None:
        return []
    parent_path, parent_title = parent
    return [f"[{_LABEL_BACK} {parent_title}]({_link(page, parent_path)})", ""]


def _emit_folder(
    ctx: _Context,
    folder: _Folder,
    *,
    parent: tuple[Path, str] | None,
) -> None:
    page = _folder_page_path(ctx, folder.path)
    is_root = not folder.path
    title = ctx.title if is_root else human_title(folder.path[-1])
    total = folder.total()

    lines: list[str] = [f"# {title}", ""]
    lines.extend(_back_link(page, parent))

    if total == 0:
        lines.extend([_LABEL_NO_CLASS, ""])
        ctx.pages[page] = "\n".join(lines)
        return

    lines.extend([f"{_count_label(total)}.", ""])

    # Small enough: a single diagram for the whole subtree.
    if total <= ctx.max_classes:
        lines.extend(_diagram_section(ctx, folder.all_classes(), heading=None))
        ctx.pages[page] = "\n".join(lines)
        return

    if folder.children:
        lines.extend([f"## {_LABEL_SUBFOLDERS}", ""])
        for name in sorted(folder.children):
            child = folder.children[name]
            _emit_folder(ctx, child, parent=(page, title))
            target = _folder_page_path(ctx, child.path)
            label = human_title(name)
            href = _link(page, target)
            count = _count_label(child.total())
            lines.append(f"- [{label}]({href}) — {count}")
        lines.append("")

    if folder.own:
        if len(folder.own) <= ctx.max_classes:
            lines.extend(_diagram_section(ctx, folder.own, heading=_LABEL_OWN))
        else:
            lines.extend(_emit_module_pages(ctx, folder, page, title))

    if is_root and ctx.global_diagram:
        lines.extend(
            _diagram_section(
                ctx,
                folder.all_classes(),
                heading=_LABEL_GLOBAL,
                wide=True,
            ),
        )

    ctx.pages[page] = "\n".join(lines)


def _emit_module_pages(
    ctx: _Context,
    folder: _Folder,
    page: Path,
    title: str,
) -> list[str]:
    """Write one page per module when a folder has too many classes."""
    by_module: dict[str, list[ClassInfo]] = {}
    for class_info in folder.own:
        by_module.setdefault(class_info.module, []).append(class_info)

    lines: list[str] = [f"## {_LABEL_MODULES}", ""]

    for module in sorted(by_module):
        stem = module.rsplit(".", 1)[-1]
        module_page = _module_page_path(ctx, folder.path, stem)
        module_title = human_title(stem)
        module_count = _count_label(len(by_module[module]))

        content = [f"# {module_title}", ""]
        content.extend(_back_link(module_page, (page, title)))
        content.extend([f"{module_count}.", ""])
        content.extend(_diagram_section(ctx, by_module[module], heading=None))
        ctx.pages[module_page] = "\n".join(content)

        href = _link(page, module_page)
        lines.append(f"- [{module_title}]({href}) — {module_count}")

    lines.append("")
    return lines


# ---------------------------------------------------------------------------
# Mermaid rendering
# ---------------------------------------------------------------------------


def _diagram_section(
    ctx: _Context,
    classes: list[ClassInfo],
    *,
    heading: str | None,
    wide: bool = False,
) -> list[str]:
    lines: list[str] = []

    if heading:
        lines.extend([f"## {heading}", ""])

    lines.append("```mermaid")

    if wide:
        # Do not shrink big diagrams to the page width.
        lines.extend(["---", "config:", "  class:", "    useMaxWidth: false", "---"])

    lines.extend(_mermaid_body(ctx, classes))
    lines.extend(["```", ""])
    return lines


def _mermaid_body(ctx: _Context, classes: list[ClassInfo]) -> list[str]:
    in_group = {class_info.key for class_info in classes}
    lines: list[str] = ["classDiagram"]
    lines.extend(f"    {_declare(ctx, class_info)}" for class_info in classes)

    edges: list[str] = []
    externals: dict[str, str] = {}

    for class_info in classes:
        child = _node_id(ctx, class_info)

        for base in class_info.bases:
            if not base:
                continue

            target = _resolve(ctx, base, class_info)

            if target is not None:
                parent = _node_id(ctx, target)
                if target.key not in in_group:
                    if not ctx.show_external:
                        continue
                    _ = externals.setdefault(
                        parent,
                        _declare(ctx, target, external=True),
                    )
            else:
                if base.rsplit(".", 1)[-1] in ctx.ignored_bases:
                    continue
                if not ctx.show_external:
                    continue
                parent, declaration = _library_node(ctx, base)
                _ = externals.setdefault(parent, declaration)

            edge = f"    {parent} <|-- {child}"
            if edge not in edges:
                edges.append(edge)

    lines.extend(f"    {declaration}" for declaration in externals.values())
    lines.extend(edges)

    if externals:
        lines.append(_EXTERNAL_STYLE)
        lines.append(f'    cssClass "{",".join(externals)}" external')

    return lines


def _declare(
    ctx: _Context,
    class_info: ClassInfo,
    *,
    external: bool = False,
) -> str:
    node_id = _node_id(ctx, class_info)
    if external or ctx.name_counts[class_info.name] > 1:
        return f'class {node_id}["{class_info.name} ({class_info.module})"]'
    return f"class {node_id}"


def _node_id(ctx: _Context, class_info: ClassInfo) -> str:
    if ctx.name_counts[class_info.name] == 1:
        return _sanitize(class_info.name)
    return _sanitize(f"{class_info.module}.{class_info.name}")


def _library_node(ctx: _Context, base: str) -> tuple[str, str]:
    """Return the id and declaration of a base class outside the project."""
    last = base.rsplit(".", 1)[-1]
    node_id = _sanitize(last)

    if last in ctx.by_name:
        node_id = f"ext_{_sanitize(base)}"

    if node_id == base:
        return node_id, f"class {node_id}"

    return node_id, f'class {node_id}["{base}"]'


def _resolve(
    ctx: _Context,
    base: str,
    source: ClassInfo,
) -> ClassInfo | None:
    """Find the project class designated by a base name, if any.

    Imports are not analysed: when several classes share the name, the one
    whose module is closest to the source module wins.
    """
    last = base.rsplit(".", 1)[-1]
    candidates = [c for c in ctx.by_name.get(last, []) if c.key != source.key]

    if "." in base:
        qualifier = base.rsplit(".", 1)[0].rsplit(".", 1)[-1]
        candidates = [c for c in candidates if qualifier in c.module.split(".")]

    if not candidates:
        return None

    return max(
        candidates,
        key=lambda c: _common_prefix_length(c.module, source.module),
    )


def _common_prefix_length(first: str, second: str) -> int:
    count = 0
    for left, right in zip(first.split("."), second.split("."), strict=False):
        if left != right:
            break
        count += 1
    return count


def _sanitize(name: str) -> str:
    return re.sub(r"[^0-9A-Za-z_]", "_", name)


# ---------------------------------------------------------------------------
# Filtering
# ---------------------------------------------------------------------------


def _should_skip(
    *,
    file_path: Path,
    root: Path,
    exclude_dirs: list[str],
    exclude_files: list[str],
) -> bool:
    relative_parts = file_path.relative_to(root).parts

    if any(part in exclude_dirs for part in relative_parts[:-1]):
        return True

    return any(fnmatch.fnmatch(file_path.name, pattern) for pattern in exclude_files)
