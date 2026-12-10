# Manuscript build

The manuscript uses the official CEURART class. `ceurart.cls` is included here for a local build and remains unmodified; its header identifies LPPL 1.3c-or-later licensing. Provenance: [CEURART source repository](https://github.com/yamadharma/ceurart). The corresponding official Overleaf template currently identifies version 0.62 (updated 2026-07-19): [CEURART template](https://www.overleaf.com/latex/templates/template-for-submissions-to-ceur-workshop-proceedings-ceur-ws-dot-org/wqyfdgftmcfw).

MiKTeX's current package catalog does not list the `sttools` package required by this class, so `vendor/sttools/stfloats.sty` and its unmodified source are included under their LPPL terms. Source: [CTAN sttools bundle](https://ctan.org/pkg/stfloats).

On Windows with MiKTeX, install MiKTeX and ensure its `miktex/bin/x64` directory is on `PATH`. From the repository root, build the paper with:

```powershell
.\paper\build.ps1
```

The first build may install missing standard MiKTeX packages. Inspect the resulting PDF visually and verify there are no unresolved citations before submission. Build artifacts are ignored by Git.
