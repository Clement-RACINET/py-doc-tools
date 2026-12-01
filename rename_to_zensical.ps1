<#
.SYNOPSIS
  Renomme mkdocs -> zensical dans py-doc-tools.
.EXAMPLE
  .\rename_to_zensical.ps1                  # dry-run, ne modifie rien
  .\rename_to_zensical.ps1 -Apply           # applique
  .\rename_to_zensical.ps1 -Apply -Verify   # applique puis lance les controles
#>
[CmdletBinding()]
param(
    [switch]$Apply,
    [switch]$Verify,
    [switch]$Force
)

$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $root

$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
$out = New-Object System.Collections.Generic.List[string]
function Log([string]$m) { $out.Add($m); Write-Host $m }

$mode = if ($Apply) { 'APPLY' } else { 'DRY-RUN' }
Log "== rename mkdocs -> zensical ($mode) $(Get-Date -Format s)"

# ---------------------------------------------------------------- garde-fou
$dirty = git status --porcelain
if ($Apply -and $dirty -and -not $Force) {
    Log "Le depot contient des modifications non commitees :"
    $dirty | ForEach-Object { Log "  $_" }
    Log "Faites un commit d'abord (point de retour), ou relancez avec -Force."
    exit 1
}

# ------------------------------------------------------------ 1. deplacements
# L'ordre compte : le helper core/zensical.py doit liberer son nom
# avant que diagnostics/mkdocs.py devienne diagnostics/zensical.py.
$moves = @(
    @('src/py_doc_tools/core/zensical.py',                 'src/py_doc_tools/core/zensical_cli.py'),
    @('src/py_doc_tools/mkdocs',                           'src/py_doc_tools/zensical'),
    @('src/py_doc_tools/diagnostics/mkdocs.py',            'src/py_doc_tools/diagnostics/zensical.py'),
    @('tests/mkdocs',                                      'tests/zensical'),
    @('tests/zensical/test_mkdocs_runner.py',              'tests/zensical/test_zensical_runner.py'),
    @('tests/diagnostics/test_diagnostics_mkdocs.py',      'tests/diagnostics/test_diagnostics_zensical.py'),
    @('docs/src/diagnostics/mkdocs.md',                    'docs/src/diagnostics/zensical.md')
)

Log ""
Log "-- 1. Deplacements --"
foreach ($m in $moves) {
    $src = $m[0]; $dst = $m[1]
    if (-not (Test-Path -LiteralPath $src)) {
        Log "SKIP (absent)  $src"
        continue
    }
    if (Test-Path -LiteralPath $dst) {
        Log "SKIP (existe)  $dst"
        continue
    }
    Log "MOVE  $src -> $dst"
    if ($Apply) {
        $tracked = git ls-files -- $src
        if ($tracked) {
            git mv -- $src $dst
        } else {
            Move-Item -LiteralPath $src -Destination $dst
        }
        if ($LASTEXITCODE -ne 0) { Log "ERREUR sur $src"; }
    }
}
if (-not $Apply) {
    Log "(dry-run : le deplacement de tests/zensical/test_mkdocs_runner.py apparait SKIP car le dossier n'est pas encore deplace)"
}

# -------------------------------------------------------- 2. remplacements
# Ordre important : on protege d'abord ce qui ne doit pas changer.
$rules = @(
    @('py_doc_tools\.core\.zensical\b', 'py_doc_tools.core.zensical_cli'),
    @('mkdocs\.yml',                    '@@YML@@'),
    @('mkdocstrings',                   '@@STR@@'),
    @('MkDocs Material',                '@@MK@@ Material'),
    @('legacy MkDocs',                  'legacy @@MK@@'),
    @('MKDOCS',                         'ZENSICAL'),
    @('MkDocs',                         'Zensical'),
    @('mkdocs',                         'zensical'),
    @('"MKDOC"',                        '"ZENSIC"'),
    @('@@YML@@',                        'mkdocs.yml'),
    @('@@STR@@',                        'mkdocstrings'),
    @('@@MK@@',                         'MkDocs')
)

# Assertion de test devenue fausse apres renommage.
$assertPattern = '(?m)^([ \t]*)assert "zensical" in calls\[0\](\r?)$'
$assertEval = {
    param($m)
    $i = $m.Groups[1].Value
    $cr = $m.Groups[2].Value
    $i + 'assert "build" in calls[0]' + $cr + "`n" +
    $i + 'assert "-f" in calls[0]' + $cr + "`n" +
    $i + 'assert str(tmp_path / "mkdocs.yml") in calls[0]' + $cr
}

$skipDirs = '\\(__pycache__|\.pixi|\.git|\.venv)\\'
$files = @()
foreach ($d in 'src', 'tests') {
    if (Test-Path -LiteralPath $d) {
        $files += Get-ChildItem -Path $d -Recurse -File -Include *.py, *.toml, *.yml, *.md
    }
}
foreach ($f in 'pyproject.toml', 'mkdocs.yml', 'docs/src/index.md') {
    if (Test-Path -LiteralPath $f) { $files += Get-Item -LiteralPath $f }
}
$files = @($files | Where-Object { $_.FullName -notmatch $skipDirs })

Log ""
Log "-- 2. Remplacements de contenu ($($files.Count) fichiers examines) --"
$changed = 0
foreach ($f in $files) {
    $text = [IO.File]::ReadAllText($f.FullName, [Text.Encoding]::UTF8)
    $new = $text
    foreach ($r in $rules) { $new = [regex]::Replace($new, $r[0], $r[1]) }
    $new = [regex]::Replace($new, $assertPattern, $assertEval)

    if ($new -cne $text) {
        $changed++
        $rel = $f.FullName.Substring($root.Length + 1)
        Log "CHANGE  $rel"
        if ($Apply) { [IO.File]::WriteAllText($f.FullName, $new, $utf8NoBom) }
    }
}
Log "$changed fichier(s) concerne(s)."

# ---------------------------------------------------------- 3. restes
if ($Apply) {
    Log ""
    Log "-- 3. Occurrences restantes de 'mkdoc' (hors mkdocs.yml et mkdocstrings) --"
    $left = $files | Where-Object { Test-Path -LiteralPath $_.FullName } |
        Select-String -Pattern 'mkdoc(?!s\.yml|strings)' -Encoding utf8
    if ($left) {
        foreach ($l in $left) {
            $rel = $l.Path.Substring($root.Length + 1)
            Log ("{0}:{1}: {2}" -f $rel, $l.LineNumber, $l.Line.Trim())
        }
    } else {
        Log "(aucune)"
    }
}

# ---------------------------------------------------------- 4. controles
function Run([string]$title, [string[]]$cmd) {
    Log ""
    Log "-- $title --"
    $o = & pixi run @cmd 2>&1 | Out-String
    Log $o.TrimEnd()
    Log "exit: $LASTEXITCODE"
}

if ($Apply -and $Verify) {
    Log ""
    Log "-- 4. Controles --"
    Run 'ruff isort (fix)'   @('ruff', 'check', '--fix', '--select', 'I', 'src', 'tests')
    Run 'ruff format'        @('ruff', 'format', '.')
    Run 'ruff check'         @('ruff', 'check', '.')
    Run 'mypy'               @('mypy', 'src', 'tests')
    Run 'pytest'             @('pytest', '-q', '--no-cov', '--tb=short')
    Run 'zensical build'     @('zensical', 'build')
    Run 'pydocs diagnostics' @('pydocs', 'generate', '--diagnostics')
    Run 'pydocs todo'        @('pydocs', 'generate', '--todo')
}

# ---------------------------------------------------------- rapport
$report = Join-Path $env:TEMP 'zensical_rename_report.txt'
[IO.File]::WriteAllLines($report, $out, $utf8NoBom)
Write-Host ""
Write-Host "Rapport : $report ($($out.Count) lignes)"
if (-not $Apply) { Write-Host "Dry-run termine. Relancez avec -Apply pour appliquer." }