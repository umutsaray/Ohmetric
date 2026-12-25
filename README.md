# Ohmetric

Ohmetric is an open citation index for electrical, electronic and computer engineering. It lists journals and conference proceedings in ten OpenAlex subfields and measures how their work is cited, using only open data and published rules.

- Site: https://striking-darkcyan-llama-38.hostingersite.com (temporary address)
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

The key is optional. Without it the scripts use OpenAlex's shared anonymous pool, which works today but may be throttled. For the weekly workflow, add the key as a repository secret named `OPENALEX_API_KEY`, and optionally a contact address as a repository variable named `OPENALEX_MAILTO`. Never commit the key.

## Licences

The code is released under the MIT licence (see `LICENSE`). The data comes from [OpenAlex](https://openalex.org) under CC0, and the files in `data/` are released under CC0 as well.

Ohmetric is not affiliated with Clarivate, Elsevier, OpenAlex or any publisher.
