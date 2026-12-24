# Course Registration Recommendation System: slides

Beamer slides for the Specialized Project *Explainable Rule-based Course Registration Recommendation System* (HCMUT).

## Requirements

- **MiKTeX** or **TeX Live**, up to date. Tested with MiKTeX 25.12 on Windows 10.
- **XeLaTeX**, which comes with both. pdfLaTeX does not work: the slides contain Vietnamese text.
- Optional: **VS Code** with the **LaTeX Workshop** extension.

The fonts come from TeX packages, so there are no font files to download:

| Font | Package |
|---|---|
| Source Sans 3 | `sourcesans` (tested with 3.2) |
| Source Code Pro | `sourcecodepro` |
| Fira Math | `firamath` |
| Latin Modern Math | `lm-math` |
| Font Awesome 5 (icons) | `fontawesome5` |

MiKTeX can install missing packages during the first build. To install them yourself, use MiKTeX Console, or `tlmgr install <package>` on TeX Live.

## Build

### VS Code

Open the project folder and save `slides.tex`. LaTeX Workshop builds `slides.pdf` on every save, with the settings in `.vscode/settings.json`. These settings are for MiKTeX.

For the first build, or after deleting `build/`, run the recipe **XeLaTeX x3 (clean build)** once.

### Command line, MiKTeX

From the project folder:

```
xelatex -interaction=nonstopmode -aux-directory=build slides.tex
```

Run it **three times** for the first build and **twice** after an edit. The extra runs update the table of contents, page numbers and section slides. The result is `slides.pdf`; all other files go to `build/`.

### Command line, TeX Live

TeX Live has no `-aux-directory` option, so leave it out. The extra files then appear next to `slides.tex`, and git ignores them.

```
xelatex -interaction=nonstopmode slides.tex
```

### Slide guide

`docs/elements.pdf` shows every layout and block of the template. Build it the same way, but from the `docs` folder:

```
cd docs
xelatex -interaction=nonstopmode -aux-directory=build elements.tex
```

## Present

Open `slides.pdf` in any PDF reader and switch to full screen.

## Project structure

| Path | Content |
|---|---|
| `slides.tex` | The slides |
| `theme/hcmut-theme.sty` | Colours, fonts and slide elements |
| `docs/slide-template.md` | How to write a slide with the theme |
| `docs/elements.tex` | Example of every element |
| `images/` | Backgrounds and logos |
| `charts/` | Values of the evaluation curves, and `extract_charts.py` to read them again from the report's figures (needs Python, PyMuPDF and the report's repository) |
| `images/ui/` | Screenshots of PODS, copied from the report |
| `images/diagrams/` | Diagrams from the report, and `update_diagrams.py` to refresh them (needs Python, PyMuPDF and the report's repository) |
| `reports/project-report.pdf` | Main project report |
| `reports/research-report.pdf` | Report on the research direction |

The PDFs built from `slides.tex` and `docs/elements.tex` are not in git, so build them after cloning.

## Problems

| Problem | Fix |
|---|---|
| `SourceSans3-Regular` cannot be found | Install or update the `sourcesans` package |
| Cannot write `slides.pdf` | Close the PDF in the reader that has it open, such as Foxit or Acrobat |
| Section slides or page numbers look wrong | Run XeLaTeX once more |
