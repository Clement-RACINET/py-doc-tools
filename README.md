<div align="center">

# 📚 py-doc-tools

**Typed, configurable documentation generator for Python projects built with [Zensical](https://zensical.org).**

One CLI, `pydocs`, to generate and maintain your API reference, examples, coverage, diagnostics, TODO reports and class diagrams.

![Python](https://img.shields.io/badge/python-%E2%89%A53.12-blue)
![Docs](https://img.shields.io/badge/docs-Zensical-6c5ce7)
![Typed](https://img.shields.io/badge/typing-mypy-2a6db2)
![Lint](https://img.shields.io/badge/lint-ruff-d7ff64)
![License](https://img.shields.io/badge/license-X11-green)

[Quick start](#-quick-start) ·
[CLI](#-cli) ·
[Features](#-features) ·
[Configuration](#-configuration-reference) ·
[Migration](#-migrating-from-mkdocs-based-versions)

</div>

---

## 📖 Table of contents

- [Features](#-features)
- [Requirements](#-requirements)
- [Installation](#-installation)
- [Quick start](#-quick-start)
- [CLI](#-cli)
- [Configuration reference](#-configuration-reference)
  - [API documentation](#api-documentation)
  - [Examples](#examples-documentation)
  - [Coverage](#coverage)
  - [TODO and diagnostics](#todo-and-diagnostics)
  - [Class diagrams](#class-diagrams)
  - [Source tags](#source-tags)
- [Pixi tasks](#-pixi-tasks)
- [Migrating from MkDocs-based versions](#-migrating-from-mkdocs-based-versions)
- [Development](#-development)
- [Repository structure](#-repository-structure)
- [Design principles](#-design-principles)
- [License](#-license)

---

## ✨ Features

|     | Feature            | What you get                                                                         |
| --- | ------------------ | ------------------------------------------------------------------------------------ |
| 🧩  | **API reference**  | Pages generated from your Python packages, using `mkdocstrings` directives           |
| 🧪  | **Examples**       | Pages from files or directories, with downloadable inputs/outputs and image previews |
| 📊  | **Coverage**       | A coverage report page, with optional backlinks                                      |
| ✅  | **TODO / FIXME**   | A report of all markers found in your sources                                        |
| 🔍  | **Diagnostics**    | Ruff and Zensical results recorded in dedicated pages                                |
| 🗺️  | **Class diagrams** | Diagrams per folder, plus a global one                                               |
| 📄  | **README pages**   | Project README exposed in the site                                                   |
| 🧭  | **Navigation**     | Navigation blocks injected between explicit markers in the Zensical config           |
| 🏷️  | **Source tags**    | Inject and clean generated tags in source files                                      |
| 🚀  | **Build & serve**  | `pydocs zensical build` / `serve` wrappers                                           |

Also: nested packages and example directories, typed and tested code, CI-friendly output, Python 3.12+.

Configuration is read from the consuming project's `pyproject.toml`.

---

## 📦 Requirements

- **Python >= 3.12**

The consuming project should install the tools used by its documentation workflow:

```text
zensical
mkdocstrings
mkdocstrings-python
pytest
pytest-cov
ruff
```

Optional features may require additional Zensical extensions or diagram tools.

> [!NOTE]
> **Configuration file name.** Zensical reads a `mkdocs.yml` file, and the generators write their navigation blocks into that YAML file. The file therefore keeps the name `mkdocs.yml`, even though the tool that builds the site is Zensical. The path is set with the `zensical_config` option.

> [!IMPORTANT]
> **Image previews.** Generated example previews use Markdown attributes. Add `attr_list` to `markdown_extensions` in `mkdocs.yml`, otherwise attributes such as the maximum width are ignored:
>
> ```yaml
> markdown_extensions:
>   - admonition
>   - attr_list
>   - pymdownx.details
>   - pymdownx.superfences
> ```

---

## 🔧 Installation

**From GitLab, with Pixi:**

```toml
[feature.dev.pypi-dependencies]
py-doc-tools = {
    git = "https://gitlab.com/dev-tools-cr/python/py-doc-tools.git",
    branch = "main"
}
```

**Local editable installation:**

```toml
[feature.dev.pypi-dependencies]
py-doc-tools = {
    path = "../py-doc-tools",
    editable = true
}
```

The dependency can also be declared under `[pypi-dependencies]` when Pixi features are not used.

---

## 🚀 Quick start

### 1. Install the documentation tools

Adapt the way `zensical` is installed to your environment:

```toml
[feature.dev.dependencies]
mkdocstrings = ">=1,<2"
mkdocstrings-python = ">=2,<3"
pytest = ">=9,<10"
pytest-cov = ">=7,<8"
ruff = "*"

[feature.dev.pypi-dependencies]
zensical = ">=0.1"
py-doc-tools = {
    git = "https://gitlab.com/dev-tools-cr/python/py-doc-tools.git",
    branch = "main"
}
```

### 2. Configure `mkdocs.yml`

```yaml
site_name: My Project

docs_dir: docs/src
site_dir: docs/build/site

markdown_extensions:
  - attr_list

plugins:
  - search
  - mkdocstrings:
      handlers:
        python:
          paths:
            - src

nav:
  - Home: index.md

  - API:
      # --- AUTOGEN_API_START ---
      # --- AUTOGEN_API_END ---

  - Examples:
      # --- AUTOGEN_EXAMPLES_START ---
      # --- AUTOGEN_EXAMPLES_END ---
```

> [!WARNING]
> The marker lines must remain in the file. Content between them is generated automatically.

### 3. Configure `pyproject.toml`

```toml
[tool.py-doc-tools]
docs_dir = "docs"
docs_src_dir = "docs/src"
zensical_config = "mkdocs.yml"
packages = ["my_package"]

enable_api = true
enable_examples = true
enable_coverage = false
enable_readme = false
enable_todo = true
enable_diagnostics = true
enable_tags = false
enable_diagrams = false

use_emojis = true
console_emojis = false
verbose = false
```

### 4. Generate and serve

```bash
pydocs generate --all
zensical serve
```

Then open <http://localhost:8000/>.

---

## 💻 CLI

```bash
pydocs --help
```

| Command                          | Purpose                       |
| -------------------------------- | ----------------------------- |
| `pydocs generate --all`          | Generate all enabled sections |
| `pydocs generate --api`          | API reference                 |
| `pydocs generate --examples`     | Examples                      |
| `pydocs generate --coverage`     | Coverage report               |
| `pydocs generate --todo`         | TODO/FIXME report             |
| `pydocs generate --diagnostics`  | Ruff and Zensical diagnostics |
| `pydocs generate --diagrams`     | Class diagrams                |
| `pydocs generate --readme`       | README pages                  |
| `pydocs zensical build`          | Build the site                |
| `pydocs zensical build --strict` | Build the site in strict mode |
| `pydocs zensical serve`          | Serve the site locally        |
| `pydocs tags inject` / `clean`   | Manage source tags            |

`--strict` is supported by `build` only: `zensical serve` does not accept it.

Global options:

```bash
pydocs --root path/to/project generate --all   # custom project root
pydocs --verbose generate --all                # verbose mode
pydocs generate --help                         # options depend on the installed version
```

---

## ⚙️ Configuration reference

### API documentation

<details>
<summary>Configuration</summary>

```toml
[tool.py-doc-tools.api]
output_dir = "docs/src/api"

nav_start_marker = "# --- AUTOGEN_API_START ---"
nav_end_marker = "# --- AUTOGEN_API_END ---"

clean_output_dir = true
overview_enabled = true

folder_intro_enabled = true
folder_intro_filename = "__doc__.md"

module_pre_suffix = ".pre.md"
module_post_suffix = ".post.md"

exclude_dirs = [
    "__pycache__",
    ".git",
    ".pixi",
    ".venv",
    "tests",
    "docs",
    "build",
    "dist",
]

exclude_files = [
    "__init__.py",
    "*.pyc",
]
```

</details>

For a module such as `src/my_package/client.py`, the generator creates a page containing a `mkdocstrings` directive:

```markdown
# Client

::: my_package.client
```

**Folder introductions.** When enabled, folders can provide an introduction file:

```text
src/my_package/__doc__.md
src/my_package/subpackage/__doc__.md
```

**Module pre/post content.** Additional content can be placed around the generated directive:

```text
client.pre.md
client.py
client.post.md
```

### Examples documentation

Directory mode generates one page for each detected example directory.

<details>
<summary>Recommended configuration</summary>

```toml
[tool.py-doc-tools.examples]
source_dir = "examples"
output_dir = "docs/src/examples"
assets_dir = "docs/src/examples/assets"

nav_start_marker = "# --- AUTOGEN_EXAMPLES_START ---"
nav_end_marker = "# --- AUTOGEN_EXAMPLES_END ---"

mode = "directory"
overview_enabled = true
clean_output_dir = true

copy_assets = true
show_image_previews = true
preview_max_width_px = 800

skip_dirs = [
    "__pycache__",
    ".git",
    ".pixi",
    ".pytest_cache",
]

skip_files = [
    "*.pyc",
    "*.pyo",
]

asset_extensions = [
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".svg",
    ".webp",
    ".pdf",
]
```

</details>

Example layout:

```text
examples/
└── demo/
    ├── demo.py
    ├── README.md
    ├── demo.inputs/
    │   └── input.csv
    └── demo.outputs/
        ├── result.json
        └── plot.png
```

The generated page includes:

- the example description;
- the main script and execution command;
- downloadable input and output files;
- reduced image previews;
- preserved nested output directories.

Remember to enable `attr_list` in `mkdocs.yml` (see [Requirements](#-requirements)).

### Coverage

```toml
[tool.py-doc-tools]
enable_coverage = true

[tool.py-doc-tools.coverage]
package = "my_package"
output_dir = "docs/build/coverage"
page_file = "docs/src/coverage-report.md"

branch = true
quiet = true

nav_enabled = true
inject_backlinks = true
```

```bash
pydocs generate --coverage
```

The consuming project must provide `pytest` and `pytest-cov`.

### TODO and diagnostics

**TODO/FIXME report**

```toml
[tool.py-doc-tools.todo]
output_file = "docs/src/todo.md"

scan_roots = ["src", "tests", "examples"]
markers = ["TODO", "FIXME", "BUG", "HACK"]

mode = "sections"
```

**Ruff and Zensical diagnostics**

```toml
[tool.py-doc-tools.diagnostics]
output_dir = "docs/src/diagnostics"
ruff_output_file = "docs/src/diagnostics/ruff.md"
zensical_output_file = "docs/src/diagnostics/zensical.md"

enable_ruff = true
enable_zensical = true
zensical_strict = false

fail_on_ruff = false
fail_on_zensical = false
```

The Zensical diagnostics page records the command that was run, its return code, the number of issues and the raw output.

### Class diagrams

```toml
[tool.py-doc-tools]
enable_diagrams = true

[tool.py-doc-tools.diagrams]
output_file = "docs/src/diagrams/classes.md"

scan_roots = ["src/my_package"]

include_private = false
```

Diagram generation may require optional tools depending on the configured output format.

### Source tags

Generated tags can associate TODO or diagnostic entries with source files.

```toml
[tool.py-doc-tools.tags]
scan_roots = ["src", "tests", "examples"]
markers = ["TODO", "FIXME", "BUG", "HACK"]

generated_prefix = "py-doc-tools"
dry_run = false
```

```bash
pydocs tags inject            # preview
pydocs tags inject --write    # apply
pydocs tags inject --dry-run

pydocs tags clean
pydocs tags clean --write
pydocs tags clean --dry-run
```

Tags generated by earlier versions (`MkDocs:*` categories and the legacy `[MKDOC]` format) are still recognised by `pydocs tags clean`, so that they can be removed.

---

## 🧰 Pixi tasks

Example tasks for a consuming project:

```toml
[feature.dev.tasks]
docs = "pydocs generate --all"
docs-build = "zensical build"
docs-build-strict = "zensical build --strict"
docs-serve = "pydocs generate --all && zensical serve"

docs-tags-inject = "pydocs tags inject --write"
docs-tags-clean = "pydocs tags clean --write"
```

```bash
pixi run -e dev docs
pixi run -e dev docs-build
pixi run -e dev docs-serve
```

---

## 🔁 Migrating from MkDocs-based versions

> [!CAUTION]
> This is a breaking change. Before updating, remove the old tags in the consuming project:
>
> ```bash
> pydocs tags clean --write
> ```

Then rename the following items:

| Before                           | After                              |
| -------------------------------- | ---------------------------------- |
| `mkdocs_config`                  | `zensical_config`                  |
| `enable_mkdocs`                  | `enable_zensical`                  |
| `mkdocs_strict`                  | `zensical_strict`                  |
| `fail_on_mkdocs`                 | `fail_on_zensical`                 |
| `mkdocs_output_file`             | `zensical_output_file`             |
| `docs/src/diagnostics/mkdocs.md` | `docs/src/diagnostics/zensical.md` |
| `pydocs mkdocs build` / `serve`  | `pydocs zensical build` / `serve`  |

Update the navigation entry of the diagnostics page in `mkdocs.yml` accordingly. The file itself keeps its name.

---

## 🛠️ Development

```bash
pixi install
```

Run the checks:

```bash
pixi run tests
pixi run lint
pixi run format-check
pixi run typecheck
```

Run the complete validation pipeline:

```bash
pixi run check
```

---

## 🗂️ Repository structure

```text
py-doc-tools/
├── docs/
│   ├── src/
│   └── build/
├── src/
│   └── py_doc_tools/
│       ├── api/
│       ├── config/
│       ├── core/
│       ├── coverage/
│       ├── diagnostics/
│       ├── diagrams/
│       ├── examples/
│       ├── pipeline/
│       ├── readme/
│       ├── tags/
│       ├── todo/
│       └── zensical/
├── tests/
├── mkdocs.yml
├── pixi.toml
├── pyproject.toml
└── README.md
```

Generated documentation under `docs/build/` should normally be excluded from Git.

---

## 🎯 Design principles

- **Configuration over hardcoded paths**
- **Project-independent behavior**
- **Typed and testable implementation**
- **Deterministic generated files**
- **Explicit navigation markers**
- **CI-friendly commands and output**
- **No source modification unless explicitly requested**

---

## 📄 License

Distributed under the X11 License. See [`LICENSE`](LICENSE) for details.
