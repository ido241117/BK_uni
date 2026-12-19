# Diagram sources

Every diagram in the report is built from a source in this folder. The PDF used by the report goes to `Latex/image/<type>/`. Edit the source here and rebuild; never edit a generated PDF.

| Folder | Diagrams | Kind of source | Report figure |
|---|---|---|---|
| `implementation/` | 3 source trees | TikZ standalone, shared tree-style.tex | image/implementation/ |
| `usecase/` | 7 use case diagrams | TikZ standalone, style `uc-style.tex` | `image/usecase/` |
| `sequence/` | 7 sequence diagrams (SD01--SD07) | TikZ standalone, style `seq-style.tex` | `image/sequence/` |
| `activity/` | 2 activity diagrams | TikZ standalone, style `act-style.tex` | `image/activity/` |
| `architecture/` | logical architecture and Backend modules | TikZ standalone | `image/architecture/` |
| `domain/` | 2 domain-model class diagrams | Python (`uml.py` + one script per diagram) → SVG | `image/domain/` |
| `erd/` | 1 ERD, Chen notation | Python (`chen.py` + `erd.py`) → SVG and `erd.drawio` | `image/erd/` |
| `ui/` | UI flow and shared layout (`wf-layout.tex`) | TikZ; the layout is standalone with `wf-preamble.tex` and `wf-style.tex`; `ui-flow.tex` is `\input` by the report | `image/ui/` (application screenshots in `current/`) |

The styles in this folder differ from `Latex/contents/usecase/style.tex`, which `main.tex` still inputs. Do not `\input` a diagram body into the report; include its PDF instead.

## TikZ diagrams

After cloning, run `python diagrams/build_uml.py` from `Latex/` before compiling
`main.tex`. Run it again after editing the use case, activity or sequence
diagrams. It requires Python 3 and pdflatex on PATH. Git ignores the generated
UML figures and tracks the complete report in `main.pdf`.

To rebuild a single figure manually, use the following example.

```sh
cd Latex/diagrams/sequence          # or usecase, activity, architecture
pdflatex -interaction=nonstopmode 5-seq-roadmap.tex
cp 5-seq-roadmap.pdf ../../image/sequence/
rm -f *.aux *.log
```

## Domain model and ERD (Python + Inkscape)

```sh
cd Latex/diagrams
T=$(mktemp -d)
python domain/uml_reference_data.py $T && python domain/uml_student_data.py $T
python erd/erd.py $T
for f in class-diagram-reference-data class-diagram-student-data; do
  inkscape $T/$f.svg --export-type=pdf --export-filename=../image/domain/$f.pdf; done
inkscape $T/erd.svg --export-type=pdf --export-filename=../image/erd/erd.pdf
```

`erd.py` also writes `erd.drawio` with the same layout, black and white. To lay the ERD out by hand, open `erd/erd.drawio` in diagrams.net and export it to `image/erd/erd.pdf` (File → Export as → PDF, crop on). After that the `.drawio` file is the source: running `erd.py` into `erd/` would overwrite it.

Notation:
- **Class diagrams.** A filled diamond is composition, at the owner's end. A grey class with a dashed border and only a name belongs to the other diagram. Constraints are notes in `{ }`, attached by a dashed line.
- **ERD (Elmasri–Navathe).** A double rectangle is a weak entity and a double diamond an identifying relationship. A solid underline marks a key and a dashed underline a partial key. A double ellipse is multi-valued and a dashed ellipse derived. A double line is total participation. COURSE sits in the middle; the curriculum is above it on the left, the course catalogue below it, and the student data on the right. Constraints the notation cannot draw are notes at the bottom right.

The database schema these diagrams describe is in `database/01-schema.sql`.
