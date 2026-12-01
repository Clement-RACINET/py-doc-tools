# SPDX-FileCopyrightText: 2026 C. RACINET
#
# SPDX-License-Identifier: X11

"""Helpers to locate and invoke the Zensical command line."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path


def zensical_command() -> list[str]:
    """Return the command prefix used to invoke Zensical.

    The executable installed next to the current Python interpreter is
    preferred, so that the active environment is always used. Then ``PATH``
    is searched. As a last resort, ``python -m zensical`` is returned.

    Returns:
        Command prefix, without any sub-command.
    """
    python_dir = Path(sys.executable).parent
    candidates = (
        python_dir / "Scripts" / "zensical.exe",
        python_dir / "zensical.exe",
        python_dir / "zensical",
    )

    for candidate in candidates:
        if candidate.is_file():
            return [str(candidate)]

    found = shutil.which("zensical")
    if found is not None:
        return [found]

    return [sys.executable, "-m", "zensical"]
