# Slide template

`theme/hcmut-theme.sty` holds the styling, `slides.tex` the slides. `docs/elements.tex` (result: `docs/elements.pdf`) shows everything below; rebuild it with XeLaTeX, from the `docs` folder, after a change to the theme.

The design rules are in `AGENTS.md`. To build a slide:

1. Pick the **tier** and the **layout**.
2. Fill it with 2–3 **blocks**.
3. Add **accents and badges** where they carry meaning.

## Rules in practice

### Tiers

The deck mixes two tiers. Slides are Spoken unless the content needs Reference, as for the references slide and formal lemmas.

| | Spoken (default) | Reference |
|---|---|---|
| Purpose | Supports what is said | Can be read on its own |
| How to set it | Nothing to do | `\referencetier` as the first line of the slide |
| Text size | Body size | One size smaller |
| Formal statement | One formula, one sentence | Full statement, with a proof sketch or a table |
| Results | One chart, or up to 3 number cards | Full table |
| Figure | One diagram | Figure with bullet points and a note |
| Limit | 3 bullet points, about 30 words of text | 6 bullet points, or a table of 8 rows |

### Element cap

Use 2–3 element types per slide.

- **Counts:** box, card, table, diagram or figure, chart, code, list, formula.
- **Does not count:** slide title, eyebrow, dividing line, note, source, legend, mark, badge, icon in a line of text.

Two boxes of the same kind count as one type.

### Text sizes

Use only these six. A new size needs a reason.

| Size | Used for |
|---|---|
| `\huge` | Section name, number on a number card |
| `\Large` | Opening and ending titles, section label, one-sentence statement, label on an icon card |
| `\large` | Slide title, headline in a diagram |
| `\normalsize` | Body text on Spoken slides, box titles |
| `\small` | Body text on Reference slides, tables, charts, code, notes |
| `\scriptsize` | Sources, captions, badges |

### Fonts and maths

| Role | Font | Command |
|---|---|---|
| Titles | Source Sans 3 Semibold / Bold | `\titlefont` |
| Body | Source Sans 3 Regular | (default) |
| Maths | Fira Math, scaled to match Source Sans 3 | `$...$` |
| Script letters in maths | Latin Modern Math | `\mathcal{R}` |
| Code | Source Code Pro | `codebox`, `\texttt` |
| Icons | Font Awesome 5 Solid | `\icon`, `\iconcard` |

- Build with XeLaTeX or LuaLaTeX.
- The fonts come from TeX packages, listed in `README.md`, so the project holds no font files.
- Keep maths out of titles and bold text: there is no bold maths font.
- After adding a new symbol, search the log for `Missing character`.

### Colours

| Name | Hex | Used for |
|---|---|---|
| `hcmutblue` | `#032B91` | Ribbon, boxes, numbers, table header, first chart series |
| `hcmutcyan` | `#1488DB` | Ribbon stripe, eyebrow, second casual box, table dividers, second chart series |
| `titledarkblue` | `#04043A` | Large titles, plain box frame |
| `rowtint` | `#F0F6FD` | Every second table row |
| `passgreen` | `#468170` | Pass, legal, feasible |
| `warnamber` | `#A66410` | Warning, at risk |
| `failred` | `#953946` | Fail, violated, infeasible |

Green, amber and red only show an outcome, never decoration or a chart series. Always put a mark or a word with them, because some readers cannot tell the colours apart.

## Layouts

### Opening and ending

`\makecoverframe{content}` adds the logos (top) and university name (bottom). There is no footer. The full opening slide is at the top of `slides.tex`.

```latex
\makecoverframe{%
  {\titlefont\Large\bfseries\color{titledarkblue}
    \MakeUppercase{Thank You for Your Attention}\par
  }
  \vspace{0.35cm}
  {\normalsize\color{hcmutblue}\bfseries Questions \& Discussion\par}
}
```

### Table of contents

Lists the `\section` names automatically.

```latex
\begin{frame}{Table of Contents}
  \tableofcontents
\end{frame}
```

### Section divider

```latex
\section{Introduction}
\makesectionframe
```

### Content slide

The title goes in the ribbon, in uppercase. The footer is automatic: section number and name, short title, date and page number.

```latex
\begin{frame}{Title}
  Content
\end{frame}
```

### Formal statement

Spoken:

```latex
\begin{frame}{Study regulation}
  \begin{formalbox}{Definition}{Extended study regulation}
    \[ \mathcal{R} = (\mathcal{M}, \mathcal{V}, \mathcal{F}, R_g, R_t) \]
  \end{formalbox}

  \vspace{0.3cm}

  Three components describe the program, and two contain its rules.
\end{frame}
```

Reference:

```latex
\begin{frame}{Study regulation}
  \referencetier
  \begin{formalbox}{Definition}{Extended study regulation}
    An extended study regulation consists of five components,
    $\mathcal{R} = (\mathcal{M}, \mathcal{V}, \mathcal{F}, R_g, R_t)$.
  \end{formalbox}

  \begin{datatable}{c|X}
    \headrow \headcell{Component} & \headcell{Meaning} \\
             $R_g$ & Global constraints: the degree as a whole \\
    \tintrow $R_t$ & Temporal constraints: the order and timing of modules \\
  \end{datatable}
\end{frame}
```

### Figure or chart

Spoken, one figure, diagram or chart with an optional source below:

```latex
\makefigureframe[\sourcenote{Report, Figure 28}]{Planner architecture}{%
  \includegraphics[page=101, trim=80 252 52 183, clip, height=0.62\textheight]{reports/project-report.pdf}%
}
```

Reference, bullet points, figure and note:

```latex
\begin{frame}{Planner architecture}
  \referencetier
  \begin{columns}[c, onlytextwidth]
    \begin{column}{0.46\textwidth}
      \begin{itemize}
        \item \textbf{Inputs:} change with every run.
      \end{itemize}
      \hcmutdivider
      \slidenote{Note: every mode uses the same CSP.}
    \end{column}
    \begin{column}{0.50\textwidth}
      \framedfigure[page=101, trim=80 252 52 183, clip]{\linewidth}{reports/project-report.pdf}{Report, Figure 28.}
    \end{column}
  \end{columns}
\end{frame}
```

### References

Always Reference tier. Continues on a new slide when it is full.

```latex
\begin{frame}[allowframebreaks]{References}
  \referencetier
  \begin{thebibliography}{99}
    \bibitem{hahn2024} S. Hahn et al., ``Reasoning about study regulations in answer set
      programming,'' \emph{Theory and Practice of Logic Programming}, vol. 24, no. 4, 2024.
  \end{thebibliography}
\end{frame}
```

## Blocks

### Lists

```latex
\begin{itemize}
  \item Point
    \begin{itemize}
      \item Sub-point
    \end{itemize}
\end{itemize}
\begin{enumerate}
  \item First step
\end{enumerate}
```

### Casual box

A headline row and a content row, for everyday information, statistics and comparisons. There is one box; the option changes its accent.

| Option | Use |
|---|---|
| (none) | Default |
| `second` | The other side of a comparison |
| `plain` | Quiet information |
| `pass`, `warn`, `fail` | An outcome |

The same `equal height group` name makes boxes side by side equally tall.

```latex
\begin{casualbox}{Headline}
  Content
\end{casualbox}
\begin{casualbox}[second, equal height group=compare]{Headline}
  Content
\end{casualbox}
```

### Formal box

One block for every formal statement. Change the kind, not the box: `Definition`, `Lemma`, `Theorem` or `Remark`. Any other kind stops the build; add new kinds with `\formalkind` in the theme.

```latex
\begin{formalbox}{Lemma}{Name}
  Content
\end{formalbox}
```

### Information card

A box with a label on its top edge, for the information to highlight.

```latex
\begin{infocard}{Label}
  Content
\end{infocard}
```

### Number card

One large number with its information below. Cards on the same slide get equal heights and their numbers line up. Put them in columns. For a negative number write `--38\%`, not `$-$38\%`.

```latex
\numbercard{128}{credits required for the degree}
```

### Icons

One style only: Font Awesome 5, solid, in `hcmutblue`. Find the names at fontawesome.com/v5; use free solid icons.

An **icon card** is a large icon on a blue square with a large label, for a slide that introduces up to three people or things. Put the cards in columns with the `[t]` option, and break long labels with `\\`.

```latex
\begin{columns}[t, onlytextwidth]
  \begin{column}{0.32\textwidth}
    \iconcard{user-graduate}{Students}
  \end{column}
  \begin{column}{0.32\textwidth}
    \iconcard{user-cog}{Data\\administrators}
  \end{column}
\end{columns}
```

An **icon in a line of text** takes the size of the text around it.

```latex
\icon{user-graduate} Students
```

- Always put a word with an icon.
- One icon means one thing in the whole deck. Add new ones to the table below.
- For outcomes, use the pass, warn and fail marks instead.

| Icon | Meaning |
|---|---|
| `user-graduate` | Students |
| `user-cog` | Data administrators |
| `university` | Office of Academic Affairs |

### Stage flow

Two labelled boxes joined by an arrow, when one step turns the left side into the right side: Input → Output, Problem → Approach, Before → After. If the content is taller than the box, give a height: `\stageflow[4.5cm]{...}`.

```latex
\stageflow{Input}{Student record and requests}{Output}{A plan, or an explanation}
```

### Diagram boxes

TikZ styles for three or more boxes, arrows, and linking lines (no direction).

```latex
\begin{tikzpicture}
  \node[diagram box outline, text width=3cm] (in) at (0,0) {\diagramhead{Input}Student record};
  \node[diagram box, text width=3cm] (planner) at (5,0) {\diagramhead{Planner}CSP};
  \node[diagram box outline, text width=3cm] (solver) at (5,-2) {\diagramhead{Solvers}clingo};
  \draw[diagram arrow] (in) -- (planner);
  \draw[diagram line] (planner) -- (solver);
\end{tikzpicture}
```

### Tables

**Usual table**: full width; `X` columns take the remaining space. Put `|` between columns for the dividers, and `\tintrow` before every second row.

```latex
\begin{datatable}{X|r}
  \headrow \headcell{Course type} & \headcell{Credits} \\
           Compulsory & 99 \\
  \tintrow Elective   & 29 \\
\end{datatable}
```

**Minimal table**: a line above and below only, as in the student name and ID table.

```latex
\begin{minimaltable}{l @{\hspace{1.4em}} r}
  Student name & Student ID \\
\end{minimaltable}
```

### Charts

`hcmut bars` and `hcmut lines` are styles for a `pgfplots` axis. Use at most two series, always with a legend.

```latex
\begin{tikzpicture}
  \begin{axis}[hcmut bars, ymax=108, symbolic x coords={A, B}]
    \addplot coordinates {(A,70) (B,80)};
    \addplot coordinates {(A,96) (B,93)};
    \legend{ASP planner, CP-SAT}
  \end{axis}
\end{tikzpicture}
```

### Framed figure

An image in a thin frame with a caption. The optional argument takes `\includegraphics` options, so a figure can be cropped straight out of the report.

```latex
\framedfigure[page=101, trim=80 252 52 183, clip]{0.5\linewidth}{reports/project-report.pdf}{Report, Figure 28.}
```

### Code box

The first argument is the language (`ASP`, `Python`, `SQL`, ...). The slide must be `\begin{frame}[fragile]{Title}`.

```latex
\begin{codebox}{ASP}{A rule}
:- viol(F,K,X), gen.   % no violation when a plan is generated
\end{codebox}
```

## Accents and badges

### Eyebrow and dividing line

A small light blue line above a heading, and a two-tone line between two parts of a slide.

```latex
\eyebrow{Evaluation}
\hcmutdivider
```

### Notes

`\slidenote` is for extra remarks, `\sourcenote` for where a number, table or figure comes from.

```latex
\slidenote{Note: every request is optional.}
\sourcenote{Report, Table 56}
```

### Outcomes: pass, warn, fail

Marks go in text and tables, badges hold a short outcome word. For a whole box, use the `pass`, `warn` and `fail` options of the casual box. Put marks and badges in the body of such a box, not in its title bar, where the colours merge.

```latex
\passmark{} satisfied \quad \warnmark{} at risk \quad \failmark{} violated

\passbadge{Legal} \quad \warnbadge{At risk} \quad \failbadge{Not legal}
```
