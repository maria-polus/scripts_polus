<!-- Auto-generated guidance for AI coding agents working in this repo. -->
# Copilot / Agent Instructions for this repo

Purpose: give a concise, actionable summary so an AI agent can be productive immediately.

1) Quick run / dev commands
- Install core deps: `pip install requests pandas` (no requirements file present).
- Run Auvo export: `python auvo/main.py` (from repo root `c:\Users\duds2\polus`).
- Run Kite location export: set `KITE_TOKEN` then run:
  - PowerShell: `$env:KITE_TOKEN='...'; python .\kite\kite_location.py`
  - Or edit `kite/kite_location.py` to set `TOKEN` for quick local tests (avoid committing secrets).

2) High-level architecture / data flows (what to know)
- This repo is a small collection of procedural Python scripts (no packaging, no tests).
- Two main subsystems:
  - `auvo/` — Auvo API client and a small CSV exporter. Entry: `auvo/main.py`.
    - `AuvoAPIClient` (in `auvo/auvo_client.py`) manages authentication, token renewal and paginated requests (`/equipments`, `/equipmentcategories`).
    - Outputs CSV under `auvo/csv/` via `utils.save_to_csv`.
  - `kite/` — Integrates with Kite (Telefonica) APIs to fetch SIM inventory, service packs and per-ICC location.
    - Main logic in `kite/kite_location.py`: fetch pagination (`fetch_sims`), map plans (`fetch_servicepacks`), enrich each SIM with `fetch_location`, normalize into a pandas DataFrame and write CSVs under `kite/csv/`.

3) Project-specific patterns and conventions
- Scripts are written as runnable files (run `python path/to/script.py`) rather than installed packages or CLI tools.
- Pagination patterns:
  - Auvo: uses `page`/`pageSize` and a `paramFilter` JSON payload; `AuvoAPIClient.get_equipments` handles paging in a loop.
  - Kite: uses `startIndex`/`maxBatchSize` for pagination and manual loops in `fetch_sims`/`fetch_servicepacks`.
- Rate-limiting/backoff:
  - Kite enforces `LOCATION_REQUEST_DELAY = 0.3` and `request_with_backoff` which retries on 429/5xx with exponential backoff.
- CSV format: `auvo/utils.save_to_csv` uses `;` as delimiter and `utf-8` encoding; follow the same pattern for consistency.

4) Integration points and important config
- External APIs: Auvo (`https://api.auvo.com.br/v2`) and Kite Platform endpoints in `kite/kite_location.py` constants.
- Secrets and certs:
  - `auvo/main.py` currently contains hard-coded `API_KEY` / `API_TOKEN` — treat as secrets; avoid committing changes that expose real credentials.
  - Kite uses `TOKEN` environment variable `KITE_TOKEN` (falls back to an in-file value) and `CERT` at `kite/certificates/cert_and_key.pem` (absolute path in the repo). Tests or runs must have the certificate and token available.

5) Common edits & examples (where to change things)
- To change which Auvo category is exported, edit `NOME_CATEGORIA_FOCADA` and/or `TERMO_CHAVE_NOME` in `auvo/main.py`.
- To add fields to the Auvo CSV, update how `inventario_final` is built in `auvo/main.py` (it maps keys from Auvo API responses to CSV columns).
- To change Kite location behaviour (throttle, token or cert), edit `kite/kite_location.py` constants: `LOCATION_REQUEST_DELAY`, `TOKEN`, `CERT`, and `VERIFY`.

6) Safety, debugging and tests
- Error handling is primitive (prints and returns). When making changes, preserve the explicit print/debug lines (they are used as observability by maintainers).
- Logging: maintainers use inline `print` for debug output; preserve these for clarity unless adding structured logging.
- Before modifying API call logic, run the minimal script and reproduce the API response locally; many functions include `print`-based debug output to inspect API payloads (e.g., category description debug in `AuvoAPIClient.get_equipment_category_id_by_name`).

7) PR guidance for AI agents
- Avoid committing secrets. If you must change credential placeholders, replace with environment-variable-driven code and document how to set them in the repository README.
- Keep CSV column names and delimiter consistent (`;`, `utf-8`).
- Preserve retry/backoff behavior when modifying network code.

8) Files to inspect first (examples)
- `auvo/main.py` — primary Auvo workflow and CSV export.
- `auvo/auvo_client.py` — API client, authentication and pagination patterns.
- `auvo/utils.py` — CSV writer used across the project.
- `kite/kite_location.py` — large script with paging, rate limiting, location enrichment and pandas normalization; good example of data-transformation pattern.

If any area is unclear or you'd like me to emphasize specific tests, packaging, or to add a `requirements.txt` / `README` entries, tell me which and I will update this file.
