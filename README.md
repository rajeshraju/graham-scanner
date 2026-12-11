# Graham Value Scanner
Open this folder in VS Code on macOS. Python 3.11 or 3.12 recommended.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m streamlit run app.py
```
Open http://localhost:8501. Enter your real SEC contact email in the sidebar (or set SEC_CONTACT_EMAIL in your shell). No API key is required. Internet access is necessary. Use VS Code Python: Select Interpreter to select .venv/bin/python.

Run offline tests: `python -m unittest -v`.

The eight checks preserve the supplied modified Graham methodology. Missing data is shown as Unknown, does not pass, and may make scores partial. The optional minimum margin gates signals. The first N S&P constituents are in source order. Market mode skips SEC history when the price filter fails. Latest filed annual observations are selected per calendar year of fiscal end, preferring diluted EPS; EPS is restated for stock splits Yahoo Finance reports after each filing date; fiscal year changes and unreported splits still need human review. Financial sector ratios may not be comparable. No trading or order execution is included. Live quotes may be delayed; source limits and outages may interrupt scans.

The application source and offline tests were checked in the creation environment; full live API and browser validation require local dependency installation and network access.
