# CS-2023 Domain Source Conflicts

Last updated: 2026-12-13

## Scope

This note records source differences found while writing the HCMUT regulation and 2023 Computer Science domain chapter. Official institutional documents govern academic claims. Application data are described separately as database-derived views and are not treated as replacements for those documents.

## 1. Curriculum document versus application relations

- The official `research-pipeline:pipeline/docs/pdf/2023_MT_KHMT.pdf` records 32 relations: 11 prerequisites, 2 prior-study relations, 1 corequisite, and 18 recommendations. The same set appears in `pipeline/planner/fixtures/khmt2023.json` under `course_relations`.
- `pipeline/check_baseline.py:407-432` describes a newer application expectation of 37 relations, while `docs/01-boi-canh.md:189` attributes the difference to application-data changes made after the earlier snapshot.
- The supplied `Latex/image/domain/hcmut-cpn.png` is derived from the latter application view and applies display filters.
- **Resolution used in the report:** cite the official PDF for curriculum requirements and identify Figure `fig:cpn` explicitly as a filtered, database-derived CPN. Do not present its edges as a complete official relation list.

## 2. Displayed-edge count in the supplied CPN

- The image header and the supplied draft both state that 31 relations are displayed.
- An edge-by-edge transcription of the visible arrows gives 19 recommendations, 10 prerequisites, 2 prior-study relations, and 2 undirected corequisites: 33 displayed connections in total. The 40 connected nodes still form nine weak components, with ten nodes in the largest component; 56 nodes remain isolated.
- **Resolution used in the report:** retain the supplied image and describe its filter semantics, but omit a disputed total-edge count from the findings. Preserve only independently checked structural counts. A generation script or edge-level export is needed before publishing exact displayed-edge totals.

## 3. Specialization-list overlap

- The supplied draft states that CO3089 appears on four specialization lists and that CO3049 and CO3051 each appear on three.
- The official curriculum lists CO3089 in B2, B3, B4, B5, and B6 (five lists), and lists CO3049 and CO3051 in B3, B4, B5, and B6 (four lists each). It also confirms six shared courses between B5 (Applied Artificial Intelligence) and B6 (Image Processing and Computer Vision).
- **Resolution used in the report:** use five, four, and four respectively, directly from `2023_MT_KHMT.pdf`.

## 4. Planner fixture versus amended regulation

- `pipeline/planner/fixtures/khmt2023.json:9-10` records a curriculum maximum of 24 credits and `:28-32` uses an 85% thesis threshold.
- `research-pipeline:pipeline/docs/pdf/1260 QĐ điều chỉnh_HVu Đại học_2933_2026.signed.pdf`, Decision 1260, Article 1(2), sets the standard full-time main-semester limits to 11--25 credits and the thesis threshold to 82.5%.
- **Resolution used in the report:** use the amended regulation for institutional claims: 25 credits and 82.5% (106 credits after applying the integer ceiling to 128 credits). Reviewing the older fixture is outside this report-only change and requires a separate implementation task.

## 5. English-condition identifier

- The official curriculum uses `ENG_GC` for the zero-credit English graduation condition (`2023_MT_KHMT.pdf`, final page).
- The CPN displays `ENG_GC_600`.
- **Resolution used in the report:** state the alias explicitly rather than treating the two labels as different requirements.
