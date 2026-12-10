# Report (LaTeX)

Root document: `main.tex`. Output: **`build/main.pdf`**. The `build/` folder is
git-ignored; delete it whenever you want a clean build.

## Build on any machine

You need a TeX distribution that provides `pdflatex` and `bibtex`
(MiKTeX on Windows, TeX Live on macOS/Linux). No other tooling is required.

### Option 1: script (Windows PowerShell)

```
cd Latex
.\build.ps1          # full build, 3 pdflatex passes + bibtex
.\build.ps1 -Clean   # delete build\ first
```

### Option 2: manual commands (any OS)

Run these from the `Latex/` folder. `build/contents` must exist because
`\include` writes one aux file per chapter into it.

```
mkdir build build/contents        # Windows: mkdir build, build/contents (MiKTeX creates them itself)
pdflatex -interaction=nonstopmode -output-directory=build main.tex
# BibTeX must run inside build/, because main.aux includes contents/*.aux.
# BIBINPUTS makes it find references.bib one level up.
#   macOS/Linux: (cd build && BIBINPUTS=.. bibtex main)
#   PowerShell:  Push-Location build; $env:BIBINPUTS='..'; bibtex main; Pop-Location
pdflatex -interaction=nonstopmode -output-directory=build main.tex
pdflatex -interaction=nonstopmode -output-directory=build main.tex
```

All four steps are needed: the first pass collects cross-references, BibTeX
builds the bibliography, and the last two passes resolve citations and the
table of contents.

If `latexmk` is installed (it needs Perl, which MiKTeX does not ship),
`latexmk -pdf -outdir=build main.tex` does the same job.

### Option 3: VS Code + LaTeX Workshop

The repository ships `.vscode/settings.json` with the matching recipe
(`-output-directory=build`, `bibtex build/main`, output in `build/`).
Open the workspace, run "LaTeX Workshop: Build with recipe", no setup needed.
On TeX Live (macOS/Linux), create `build/contents` once before the first build;
MiKTeX creates it automatically.

## Notes

- MiKTeX may print "So far, you have not checked for MiKTeX updates" and exit
  with code 1 even on success. Judge the build by
  `Output written on ... main.pdf` in `build/main.log`, not by the exit code.
- If the log reports `Extra }, or forgotten \endgroup` in an `.aux` file after
  you changed packages or section structure, delete `build/` and rebuild.
- On success, open `build/main.pdf`.
