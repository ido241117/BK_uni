"""Build the standalone UML figures used by main.tex."""

from pathlib import Path
from shutil import copyfile
from subprocess import run
from tempfile import TemporaryDirectory


def main():
    root = Path(__file__).resolve().parent
    with TemporaryDirectory() as work:
        for group in ("usecase", "activity", "sequence"):
            target = root.parent / "image" / group
            target.mkdir(parents=True, exist_ok=True)
            for source in sorted((root / group).glob("[0-9]*.tex")):
                run(
                    ["pdflatex", "-halt-on-error", "-interaction=nonstopmode",
                     f"-output-directory={work}", source.name],
                    cwd=source.parent,
                    check=True,
                )
                pdf = source.with_suffix(".pdf").name
                copyfile(Path(work) / pdf, target / pdf)


if __name__ == "__main__":
    main()
