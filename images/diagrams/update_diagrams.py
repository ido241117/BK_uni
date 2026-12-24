"""Copy the report's diagrams from BK_uni into this folder, ready for the slides.

Run from anywhere: python images/diagrams/update_diagrams.py [path to BK_uni/Latex]
Needs pdflatex and PyMuPDF. BK_uni is only read: everything is built in a temporary folder.
Diagrams too tall for a slide are split; each later part repeats the header.
"""

import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

import pymupdf

HERE = Path(__file__).resolve().parent
SOURCE = Path(sys.argv[1] if len(sys.argv) > 1 else "D:/U/DACN/Implementation/BK_uni/Latex")

# Used whole: diagrams built from TikZ here, and PDFs already in the report's image folder
BUILT = ["usecase/2-uc-account", "usecase/3-uc-profile", "usecase/4-uc-progress", "usecase/5-uc-roadmap",
         "usecase/6-uc-plans", "usecase/7-uc-admin", "sequence/4-seq-progress"]
READY = ["architecture/arch-overview", "architecture/backend-modules", "erd/erd",
         "implementation/frontend", "implementation/backend", "implementation/solver"]

# Split top to bottom: (header height, cut positions), in points from the top of the page
SPLIT_BUILT = {
    "usecase/1-uc-overview": (28, [328]),
    "activity/1-act-student": (24, [248]), "activity/2-act-admin": (24, [322]),
    "sequence/2-seq-mybk": (50, [268]), "sequence/5-seq-roadmap": (50, [287]),
    "sequence/5a-seq-conflict": (50, [250]), "sequence/6-seq-plans": (50, [343]),
    "sequence/7-seq-import-curriculum": (50, [276]), "sequence/9-seq-import-outlines": (50, [237]),
}
SPLIT_READY = {"domain/class-diagram-reference-data": (0, [577]), "domain/class-diagram-student-data": (0, [622])}

# Close-ups of the ERD: left, top, right, bottom
ERD_PARTS = {"curriculum": (0, 0, 1612, 1060), "student": (1612, 0, 3174, 862),
             "course": (370, 960, 1660, 1853), "scenario": (1330, 780, 3174, 1853)}

WRAPPER = r"""\documentclass[tikz,border=6pt]{standalone}
\usepackage[utf8]{inputenc}
\usepackage{tgheros}
\renewcommand{\familydefault}{\sfdefault}
\begin{document}
%s
\end{document}
"""


def build(tex: Path) -> None:
    result = subprocess.run(["pdflatex", "-halt-on-error", "-interaction=nonstopmode", tex.name],
                            cwd=tex.parent, capture_output=True, text=True, errors="replace")
    if result.returncode:
        raise SystemExit(f"pdflatex failed on {tex.name}:\n{result.stdout[-1500:]}")


def text_lines(page: pymupdf.Page) -> list[tuple[pymupdf.Rect, str]]:
    return [(pymupdf.Rect(line["bbox"]), "".join(s["text"] for s in line["spans"]))
            for block in page.get_text("dict")["blocks"] for line in block.get("lines", [])]


def split(pdf: Path, header: float, cuts: list[float]) -> None:
    with pymupdf.open(pdf) as doc:
        page = doc[0]
        w, h = page.rect.width, page.rect.height
        for y in cuts + ([header] if header else []):
            hit = [t for r, t in text_lines(page) if r.y0 + 1 < y < r.y1 - 1]
            if hit:
                raise SystemExit(f"{pdf.stem}: the cut at {y} goes through {hit}")
        for n, (top, bottom) in enumerate(zip([0, *cuts], [*cuts, h]), 1):
            head = header if n > 1 else 0
            with pymupdf.open() as out:
                new = out.new_page(width=w, height=head + bottom - top)
                if head:
                    new.show_pdf_page(pymupdf.Rect(0, 0, w, head), doc, 0, clip=pymupdf.Rect(0, 0, w, head))
                new.show_pdf_page(pymupdf.Rect(0, head, w, head + bottom - top), doc, 0,
                                  clip=pymupdf.Rect(0, top, w, bottom))
                out.save(HERE / f"{pdf.stem}-part{n}.pdf", garbage=4, deflate=True)


def crop_erd(pdf: Path) -> None:
    with pymupdf.open(pdf) as doc:
        for name, box in ERD_PARTS.items():
            clip = pymupdf.Rect(box)
            with pymupdf.open() as out:
                out.new_page(width=clip.width, height=clip.height).show_pdf_page(
                    pymupdf.Rect(0, 0, clip.width, clip.height), doc, 0, clip=clip)
                out.save(HERE / f"erd-{name}.pdf", garbage=4, deflate=True)


def main() -> None:
    with TemporaryDirectory() as tmp:
        work = Path(tmp) / "diagrams"
        shutil.copytree(SOURCE / "diagrams", work)
        for name in ("ui-flow", "student-layout"):
            (work / "ui" / f"{name}-page.tex").write_text(
                # A forced line break puts "Course Recommendation" off centre, and the name fits on one line
                WRAPPER % (work / "ui" / f"{name}.tex").read_text(encoding="utf-8").replace(r"\newline ", " "),
                encoding="utf-8")
        # The admin lists are drawn inside the text of Section 3
        section = (SOURCE / "contents/3-System-Design.tex").read_text(encoding="utf-8")
        admin = [t for t in re.findall(r"\\begin\{tikzpicture\}.*?\\end\{tikzpicture\}", section, re.S) if "adminbox" in t]
        if len(admin) != 1:
            raise SystemExit("The admin list diagram was not found in 3-System-Design.tex")
        (work / "ui" / "admin-lists-page.tex").write_text(WRAPPER % admin[0], encoding="utf-8")

        pages = ["ui/ui-flow-page", "ui/student-layout-page", "ui/admin-lists-page"]
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(build, [work / f"{n}.tex" for n in [*BUILT, *SPLIT_BUILT, *pages]]))

        for name in [*BUILT, *pages]:
            shutil.copy(work / f"{name}.pdf", HERE / f"{Path(name).name.removesuffix('-page')}.pdf")
        for name in READY:
            shutil.copy(SOURCE / "image" / f"{name}.pdf", HERE)
        for name, (header, cuts) in SPLIT_BUILT.items():
            split(work / f"{name}.pdf", header, cuts)
        for name, (header, cuts) in SPLIT_READY.items():
            split(SOURCE / "image" / f"{name}.pdf", header, cuts)
        crop_erd(SOURCE / "image/erd/erd.pdf")
    print(f"{len(list(HERE.glob('*.pdf')))} diagrams in {HERE}")


if __name__ == "__main__":
    main()
