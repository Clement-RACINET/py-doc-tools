# SPDX-FileCopyrightText: 2026 C. RACINET
#
# SPDX-License-Identifier: X11

"""Documentation build and serve runners (Zensical)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from py_doc_tools.core.subprocesses import run_command
from py_doc_tools.core.zensical_cli import zensical_command

if TYPE_CHECKING:
    from py_doc_tools.config.model import DocToolsConfig
    from py_doc_tools.core.console import Console


def run_zensical_build(
    cfg: DocToolsConfig,
    console: Console,
    *,
    strict: bool = False,
) -> int:
    """Run ``zensical build``.

    Args:
        cfg: Root tool configuration.
        console: Console logger.
        strict: Whether to pass ``--strict``.

    Returns:
        Process exit code.
    """
    cmd = [*zensical_command(), "build"]

    if strict:
        cmd.append("--strict")

    console.info("Running zensical build.")
    proc = run_command(cmd, cwd=cfg.project_root, check=False)

    if proc.returncode == 0:
        console.ok("zensical build succeeded.")
    else:
        console.error("zensical build failed.")

    return proc.returncode


def run_zensical_serve(cfg: DocToolsConfig, console: Console) -> int:
    """Run ``zensical serve``.

    Zensical does not support ``--strict`` for ``serve``.

    Args:
        cfg: Root tool configuration.
        console: Console logger.

    Returns:
        Process exit code.
    """
    cmd = [*zensical_command(), "serve"]

    console.info("Running zensical serve.")
    proc = run_command(cmd, cwd=cfg.project_root, check=False)
    return proc.returncode
