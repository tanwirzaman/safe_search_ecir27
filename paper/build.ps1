$ErrorActionPreference = "Stop"

$texBin = Join-Path $env:LOCALAPPDATA "Programs\MiKTeX\miktex\bin\x64"
$pdfLatex = Join-Path $texBin "pdflatex.exe"
$bibtex = Join-Path $texBin "bibtex.exe"
if (-not (Test-Path -LiteralPath $pdfLatex)) {
    throw "MiKTeX pdfLaTeX not found at $pdfLatex. Install MiKTeX or adjust paper/build.ps1."
}
if (-not (Test-Path -LiteralPath $bibtex)) {
    throw "MiKTeX BibTeX not found at $bibtex."
}

$vendor = Join-Path $PSScriptRoot "vendor\sttools"
$env:TEXINPUTS = "$vendor;$env:TEXINPUTS"
Push-Location $PSScriptRoot
try {
    & $pdfLatex -interaction=nonstopmode -halt-on-error main.tex
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & $bibtex main
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & $pdfLatex -interaction=nonstopmode -halt-on-error main.tex
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & $pdfLatex -interaction=nonstopmode -halt-on-error main.tex
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
finally {
    Pop-Location
}
