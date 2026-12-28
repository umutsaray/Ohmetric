# Ohmetric

Ohmetric is an open citation index for electrical, electronic and computer engineering. It lists journals and conference proceedings in thirteen OpenAlex subfields and measures how their work is cited, using only open data and published rules.

- Site: https://ohmetric.org
- Method: see the Method page on the site

## What is in this repository

| Path | What it holds |
| --- | --- |
| `index.html`, `*.svg` | The website: one static page, no build step |
| `data/journals.json` | The full build: every source with its metrics |
| `data/sources.json` | A compact copy of the build that the page loads |
| `pipeline/build_index.py` | Selects sources from OpenAlex and computes the metrics |
| `pipeline/selfcite.py` | Estimates each journal's self-citation share and adds all ISSNs |
| `pipeline/compact.py` | Writes `data/sources.json` from the build and the caches |
| `pipeline/cache/` | Results kept between builds, so runs stay within the daily API budget |
| `.github/workflows/update.yml` | Rebuilds the data every Monday and commits it |

## Rebuilding the data

```
export OPENALEX_API_KEY=...        # free key from openalex.org/settings/api
python3 pipeline/build_index.py
python3 pipeline/selfcite.py
python3 pipeline/compact.py
```

A full build uses about 1,200 of the 10,000 daily credits that a free OpenAlex key gives. The self-citation step stops on its own when the budget runs low and picks up where it left off on the next run.

A key is required: OpenAlex refuses to page past the first page of results without one. For the weekly workflow, add the key as a repository secret named `OPENALEX_API_KEY`, and optionally a contact address as a repository variable named `OPENALEX_MAILTO`. Never commit the key.

## How to cite

If you use Ohmetric data in a paper, report or thesis, please cite it and give the build you used:

> Saray, U. (2026). *Ohmetric: An open citation index for electrical, electronic and computer engineering* (build 2026-12-28, method 0.5). https://ohmetric.org

GitHub's "Cite this repository" button gives the same reference from `CITATION.cff`, and [ohmetric.org/#/cite](https://ohmetric.org/#/cite) has BibTeX. Please also cite OpenAlex (Priem, Piwowar and Orr, 2022, arXiv:2205.01833). A methods paper is in preparation; its reference will be added here once it is public.

## Licences

The code is released under the MIT licence (see `LICENSE`). The source data comes from [OpenAlex](https://openalex.org) under CC0. From build 2026-12-28 onward, the values Ohmetric computes and the files in `data/` are released under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) (see `data/LICENSE.md`): you may reuse them for any purpose, provided you cite Ohmetric as shown above.

Ohmetric is not affiliated with Clarivate, Elsevier, OpenAlex or any publisher.
