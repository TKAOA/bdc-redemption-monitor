# BDC Redemption Radar - GitHub Pages edition

GitHub Actions runs a Python SEC EDGAR scanner and commits JSON files; GitHub Pages serves a static sticker-brutalism dashboard. No Cloudflare or Vercel required.

## Setup
1. Create a public GitHub repository called `bdc-redemption-monitor` with main as the default branch.
2. Upload **the contents of this ZIP**, preserving `.github/workflows/monitor.yml`, `scripts/`, `data/`, `index.html` and `.nojekyll` at repository root.
3. Repository > Settings > Secrets and variables > Actions > New repository secret. Name: `SEC_USER_AGENT`; value: `BDC-Redemption-Radar research guest@xyz.com` (use a genuine identifying email).
4. Settings > Actions > General > Workflow permissions: choose **Read and write permissions** if your organization requires it for workflow commits.
5. Settings > Pages > Build and deployment > Source: **GitHub Actions**.
6. Actions > `scan SEC and publish` > Run workflow. Inspect the log for HTTP errors and confirm `data/filings.json` has real records.
7. Check Settings > Pages for the site URL. Scheduled runs occur at minutes 7 and 37 of each hour, UTC, subject to GitHub scheduling delays.

## Limitations
- **Not live-tested from GitHub-hosted runners.** SEC may block cloud traffic. A green Actions run is not proof of successful scraping: check JSON and original filing links.
- The data directory starts empty. No synthetic filings are included.
- The parser is conservative and rule-based, not equivalent to validated fund-quarter redemption metrics or the original Windows monitor's entire feature set. It spots explicit zero tender results, selected qualitative events, 8-K tender outcomes, and dated repurchase table rows in 10-K/10-Q.
- 30-day rolling filing window, >=1.15 seconds between SEC request starts, max 100 document reads per run, persistent accession deduplication. Error documents retry on subsequent runs.
- GitHub Pages is publicly accessible. Do not publish private research or credentials in JSON.
- If the scanner hits HTTP 403/429, do not bypass SEC restrictions; check user-agent, request frequency and SEC fair-access guidance.

## Local tests
Run `python -m unittest discover -s tests -v` from repository root. To run a real scan, set `SEC_USER_AGENT` in your environment and run `python scripts/sec_scanner.py && python scripts/export_json.py`.
