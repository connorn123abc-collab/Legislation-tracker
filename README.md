# NYC Bill Tracker

## Put it online (free)
1. Request an API token at https://council.nyc.gov/legislation/api (it arrives by email).
2. Create a GitHub repository and upload everything here, including the hidden `.github` folder.
3. Settings → Secrets and variables → Actions: add a secret named `LEGISTAR_TOKEN`.
4. Settings → Pages → Source: **GitHub Actions**.
5. Actions tab → "Sync bills and publish" → Run workflow. The first run is slow.

It then syncs daily.

## Run on your computer
    LEGISTAR_TOKEN=yourtoken python3 sync.py
    python3 -m http.server
Open http://localhost:8000
