# Paper scripts

These scripts reproduce every number, table and figure in the Ohmetric paper from the files in this
repository. They read `data/journals.json` and the caches in `pipeline/cache/`; none of them calls the
OpenAlex API except `candidates.py`.

| Script | Paper section | Output |
|---|---|---|
| `stats.py` | 5.1–5.2, 5.5 (coverage, Table 2, citation score, signals) | `out/stats.json` |
| `uncertainty.py` | 5.3 (Table 3, joint bootstrap) | `out/uncertainty.json`, `fig/ci_width.pdf` |
| `selfcite.py` | 5.4 (distribution, partial correlations) | `out/selfcite.json`, `fig/selfcite_vs_h.pdf` |
| `../pipeline/selfcite_validation_stats.py` | 5.4 (Table 4, Bland–Altman, incoming share) | `../pipeline/validation/` |
| `scimago.py` | 6 (SCImago agreement, coverage gap) | `out/scimago.json`, `fig/scimago.pdf` |
| `robustness.py` | 7 (thresholds, stability, document types, reversed rules) | `out/robustness.json` |
| `figures.py` | Figure 2 | `fig/citedness_by_subfield.pdf` |
| `candidates.py` | builds `cache/candidates.json` for `robustness.py` | needs `OPENALEX_API_KEY` |

`scimago.py` needs the SCImago 2024 ranking, which is not redistributed here. Download it from
<https://www.scimagojr.com/journalrank.php> ("Download data", all subject areas) and run
`python3 scimago.py path/to/scimagojr_2024.csv`.

Requirements: Python 3.10 or later with numpy, scipy and matplotlib.
