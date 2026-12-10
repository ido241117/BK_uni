# Diagram sources

Every diagram in the report is built from a source in this folder. The PDF used by the report goes to `Latex/image/<type>/`. Edit the source here and rebuild; never edit a generated PDF.

| Folder | Diagrams | Kind of source | Report figure |
|---|---|---|---|
| `usecase/` | 7 use case diagrams | TikZ standalone, style `uc-style.tex` | `image/usecase/` |
| `sequence/` | 9 sequence diagrams | TikZ standalone, style `seq-style.tex` | `image/sequence/` |
| `activity/` | 2 activity diagrams | TikZ standalone, style `act-style.tex` | `image/activity/` |
| `architecture/` | overall architecture | TikZ standalone | `image/architecture/` |
| `domain/` | 2 domain-model class diagrams | Python (`uml.py` + one script per diagram) → SVG | `image/domain/` |
| `erd/` | 2 ERDs, Chen notation | Python (`chen.py` + one script per diagram) → SVG | `image/erd/` |

The styles in this folder differ from `Latex/contents/usecase/style.tex`, which `main.tex` still inputs. Do not `\input` a diagram body into the report; include its PDF instead.

## TikZ diagrams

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
python erd/erd_reference_data.py $T   && python erd/erd_student_data.py $T
for f in class-diagram-reference-data class-diagram-student-data; do
  inkscape $T/$f.svg --export-type=pdf --export-filename=../image/domain/$f.pdf; done
for f in erd-reference-data erd-student-data; do
  inkscape $T/$f.svg --export-type=pdf --export-filename=../image/erd/$f.pdf; done
```

Notation:
- **Class diagrams.** A filled diamond is composition, at the owner's end. A grey class with a dashed border and only a name belongs to the other diagram. Constraints are notes in `{ }`, attached by a dashed line.
- **ERD (Elmasri–Navathe).** A double rectangle is a weak entity and a double diamond an identifying relationship. A solid underline marks a key and a dashed underline a partial key. A double ellipse is multi-valued and a dashed ellipse derived. A double line is total participation. A grey entity with a dashed border belongs to the other ERD.

The database schema these diagrams describe is in `database/01-schema.sql`.
