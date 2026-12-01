# SPDX-FileCopyrightText: 2026 C. RACINET
#
# SPDX-License-Identifier: X11

"""API documentation generation."""

from __future__ import annotations

import ast
import fnmatch
from dataclasses import dataclass
from typing import TYPE_CHECKING

from py_doc_tools.core.exceptions import MissingConfigSectionError
from py_doc_tools.core.filesystem import ensure_dir, remove_dir, write_text
from py_doc_tools.core.titles import human_title

if TYPE_CHECKING:
    from pathlib import Path

    from py_doc_tools.config.model import ApiConfig, DocToolsConfig
    from py_doc_tools.core.console import Console


# Name of the page attached to each folder (section index page).
# "index.md" is the convention understood by MkDocs Material (navigation.indexes).
INDEX_PAGE_NAME = "index.md"

# A module called "index.py" would collide with INDEX_PAGE_NAME.
_RESERVED_MODULE_STEM = "index"
_RENAMED_RESERVED_MODULE_PAGE = "index_module.md"

# Labels used in generated folder pages.
_LABEL_SUBFOLDERS = "Sous-dossiers"
_LABEL_MODULES = "Modules"


@dataclass(slots=True)
class ApiGenerationContext:
    """Runtime context for API documentation generation."""

    cfg: DocToolsConfig
    api_cfg: ApiConfig
    console: Console
    overview_lines: list[str]

    def __init__(
        self,
        *,
        cfg: DocToolsConfig,
        api_cfg: ApiConfig,
        console: Console,
        overview_lines: list[str],
    ) -> None:
        """Initialize API generation context."""
        self.cfg = cfg
        self.api_cfg = api_cfg
        self.console = console
        self.overview_lines = overview_lines


def generate_api_docs(cfg: DocToolsConfig, console: Console) -> str:
    """Generate API Markdown pages and return a Zensical nav block.

    Args:
        cfg: Root tool configuration.
        console: Console logger.

    Returns:
        Generated Zensical navigation block.
    """
    if cfg.api is None:
        msg = "api"
        raise MissingConfigSectionError(msg)

    api_cfg = cfg.api

    if api_cfg.clean_output_dir:
        console.info(f"Cleaning API output directory: {api_cfg.output_dir}")
        remove_dir(api_cfg.output_dir)

    ensure_dir(api_cfg.output_dir)

    ctx = ApiGenerationContext(
        cfg=cfg,
        api_cfg=api_cfg,
        console=console,
        overview_lines=[
            "# API overview",
            "",
            "Automatically generated API documentation.",
            "",
        ],
    )

    nav_lines: list[str] = []

    if api_cfg.overview_enabled:
        overview_path = api_cfg.output_dir / "api_overview.md"
        overview_rel = _relative_to_docs_src(overview_path, cfg)
        nav_lines.append(
            _nav_line(
                indent=0,
                label="API overview",
                rel_path=overview_rel,
                use_emojis=cfg.use_emojis,
                kind="overview",
            ),
        )

    strip_root = _should_strip_root(cfg, api_cfg)

    for package in cfg.packages:
        package_lines = _generate_package(
            package,
            ctx,
            indent=0 if strip_root else 1,
        )

        if not package_lines:
            continue

        if not strip_root:
            nav_lines.append(
                _folder_line(
                    indent=0,
                    label=human_title(package),
                    use_emojis=cfg.use_emojis,
                ),
            )
        nav_lines.extend(package_lines)

    if api_cfg.overview_enabled:
        write_text(
            api_cfg.output_dir / "api_overview.md",
            "\n".join(ctx.overview_lines),
        )

    return "\n".join(nav_lines)


def _should_strip_root(cfg: DocToolsConfig, api_cfg: ApiConfig) -> bool:
    """Tell whether the root package level must be removed from the menu.

    The root level is removed only when there is exactly one package:
    with several packages, the level is needed to tell them apart.
    Only the menu is affected, never the generated files or the
    mkdocstrings directives.

    The option ``strip_single_root_package`` may be added to ``ApiConfig``
    later; until then the default is True.
    """
    enabled = bool(getattr(api_cfg, "strip_single_root_package", True))
    return enabled and len(cfg.packages) == 1


def _generate_package(
    package: str,
    ctx: ApiGenerationContext,
    *,
    indent: int,
) -> list[str]:
    src_root = ctx.cfg.project_root / package
    dst_root = ctx.api_cfg.output_dir / package

    if not src_root.exists():
        ctx.console.warn(f"Package directory not found: {src_root}")
        return []

    ctx.console.info(f"Generating API pages for package: {package}")

    return _walk_package(
        src=src_root,
        dst=dst_root,
        indent=indent,
        ctx=ctx,
    )


def _walk_package(
    *,
    src: Path,
    dst: Path,
    indent: int,
    ctx: ApiGenerationContext,
) -> list[str]:
    ensure_dir(dst)
    lines: list[str] = []

    py_files = _iter_python_files(src, ctx.api_cfg)
    subdirs = _iter_subdirs(src, ctx.api_cfg)

    # The folder page must be the FIRST child of the section,
    # this is what makes the folder clickable (navigation.indexes).
    if ctx.api_cfg.folder_intro_enabled:
        intro_line = _generate_folder_intro(
            src=src,
            dst=dst,
            ctx=ctx,
            py_files=py_files,
            subdirs=subdirs,
        )
        lines.append(_indent_line(intro_line, indent))

    for py_file in py_files:
        module_line = _generate_module_page(py_file=py_file, dst=dst, ctx=ctx)
        lines.append(_indent_line(module_line, indent))

    for subdir in subdirs:
        sub_lines = _walk_package(
            src=subdir,
            dst=dst / subdir.name,
            indent=indent + 1,
            ctx=ctx,
        )

        if sub_lines:
            lines.append(
                _folder_line(
                    indent=indent,
                    label=human_title(subdir.name),
                    use_emojis=ctx.cfg.use_emojis,
                ),
            )
            lines.extend(sub_lines)

    return lines


def _generate_folder_intro(
    *,
    src: Path,
    dst: Path,
    ctx: ApiGenerationContext,
    py_files: list[Path],
    subdirs: list[Path],
) -> str:
    """Write the index page of a folder and return its nav line."""
    intro_src = src / ctx.api_cfg.folder_intro_filename
    intro_dst = dst / INDEX_PAGE_NAME

    parts: list[str] = [f"# {human_title(src.name)}", ""]

    if intro_src.exists():
        parts.extend([intro_src.read_text(encoding="utf-8").strip(), ""])
    else:
        parts.extend(
            [
                f"No description provided. Add `{ctx.api_cfg.folder_intro_filename}`.",
                "",
            ],
        )

    if subdirs:
        parts.extend([f"## {_LABEL_SUBFOLDERS}", ""])
        parts.extend(
            f"- [{human_title(subdir.name)}]({subdir.name}/{INDEX_PAGE_NAME})"
            for subdir in subdirs
        )
        parts.append("")

    if py_files:
        parts.extend([f"## {_LABEL_MODULES}", ""])
        for py_file in py_files:
            entry = (
                f"- [{human_title(py_file.stem)}]({_module_page_name(py_file.stem)})"
            )
            summary = _first_doc_line(py_file)
            if summary:
                entry += f" — {summary}"
            parts.append(entry)
        parts.append("")

    write_text(intro_dst, "\n".join(parts))

    rel = _relative_to_docs_src(intro_dst, ctx.cfg)

    # Bare path (no label): the page title comes from its "# Title".
    return f"- {rel}"


def _generate_module_page(
    *,
    py_file: Path,
    dst: Path,
    ctx: ApiGenerationContext,
) -> str:
    module_name = py_file.stem
    module_path = _module_path(py_file, ctx.cfg.project_root)
    title = human_title(module_name)
    dst_md = dst / _module_page_name(module_name)

    content = _render_module_page(
        py_file=py_file,
        module_path=module_path,
        title=title,
        api_cfg=ctx.api_cfg,
    )

    write_text(dst_md, content)

    rel = _relative_to_docs_src(dst_md, ctx.cfg)

    # The overview page lives in api_cfg.output_dir, so its links
    # must be relative to that directory (fixes the api/api/... links).
    overview_rel = dst_md.relative_to(ctx.api_cfg.output_dir).as_posix()
    ctx.overview_lines.append(f"- [{title}]({overview_rel})")
    ctx.console.debug(f"Generated {module_path} -> {rel}")

    return _nav_line(
        indent=0,
        label=title,
        rel_path=rel,
        use_emojis=ctx.cfg.use_emojis,
        kind="file",
    )


def _render_module_page(
    *,
    py_file: Path,
    module_path: str,
    title: str,
    api_cfg: ApiConfig,
) -> str:
    parts: list[str] = [f"# {title}", ""]

    pre = py_file.with_name(f"{py_file.stem}{api_cfg.module_pre_suffix}")
    post = py_file.with_name(f"{py_file.stem}{api_cfg.module_post_suffix}")

    if pre.exists():
        parts.extend([pre.read_text(encoding="utf-8").strip(), ""])

    parts.extend([f"::: {module_path}", ""])

    if post.exists():
        parts.extend([post.read_text(encoding="utf-8").strip(), ""])

    return "\n".join(parts)


def _module_page_name(stem: str) -> str:
    """Return the Markdown file name of a module page."""
    if stem == _RESERVED_MODULE_STEM:
        return _RENAMED_RESERVED_MODULE_PAGE
    return f"{stem}.md"


def _first_doc_line(py_file: Path) -> str:
    """Return the first line of a module docstring, or an empty string."""
    try:
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
    except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
        return ""

    doc = ast.get_docstring(tree)
    if not doc:
        return ""

    return doc.strip().splitlines()[0].strip()


def _iter_python_files(src: Path, api_cfg: ApiConfig) -> list[Path]:
    return sorted(
        [
            item
            for item in src.iterdir()
            if item.is_file()
            and item.suffix == ".py"
            and not _is_excluded_file(item.name, api_cfg)
        ],
        key=lambda item: item.name.lower(),
    )


def _iter_subdirs(src: Path, api_cfg: ApiConfig) -> list[Path]:
    return sorted(
        [
            item
            for item in src.iterdir()
            if item.is_dir() and not _is_excluded_dir(item.name, api_cfg)
        ],
        key=lambda item: item.name.lower(),
    )


def _module_path(py_file: Path, project_root: Path) -> str:
    rel = py_file.relative_to(project_root).with_suffix("")
    return ".".join(rel.parts)


def _relative_to_docs_src(path: Path, cfg: DocToolsConfig) -> str:
    return path.relative_to(cfg.docs_src_dir).as_posix()


def _is_excluded_dir(name: str, api_cfg: ApiConfig) -> bool:
    return name in api_cfg.exclude_dirs


def _is_excluded_file(name: str, api_cfg: ApiConfig) -> bool:
    return any(fnmatch.fnmatch(name, pattern) for pattern in api_cfg.exclude_files)


def _folder_line(*, indent: int, label: str, use_emojis: bool) -> str:
    prefix = "  " * indent
    icon = "📂 " if use_emojis else ""
    return f"{prefix}- {icon}{label}:"


def _nav_line(
    *,
    indent: int,
    label: str,
    rel_path: str,
    use_emojis: bool,
    kind: str,
) -> str:
    prefix = "  " * indent
    icon = ""

    if use_emojis:
        icon = {
            "overview": "🗺️ ",
            "file": "📄 ",
        }.get(kind, "")

    return f"{prefix}- {icon}{label}: {rel_path}"


def _indent_line(line: str, indent: int) -> str:
    return f"{'  ' * indent}{line}" if line.strip() else ""
