# Crossref Pipeline

Streamlit application for Crossref Metadata Plus acquisition with cursor pagination and daily GitHub Actions automation.

## Streamlit Cloud

Deploy this repository with Streamlit Community Cloud and set the main file to `streamlit_app.py`.

In Streamlit Cloud, open **Settings → Secrets** and add:

```toml
CROSSREF_PLUS_API_TOKEN = "YOUR_NEW_TOKEN"
CROSSREF_MAILTO = "your-email@example.com"
```

Never commit the token to the repository.

## GitHub Actions daily acquisition

The workflow `.github/workflows/crossref_daily.yml` runs daily at **00:00 IST** (18:30 UTC) and can also be started manually from the Actions tab.

Add these GitHub repository secrets:

- `CROSSREF_PLUS_API_TOKEN`
- `CROSSREF_MAILTO`

The workflow fetches the previous UTC day of `journal-article` records using cursor pagination and commits JSONL data under `data/YYYY/MM/YYYY-MM-DD/`.

## Historical backfill

The Streamlit UI lets you choose a date range, work type, rows per request, and optional maximum record count. It uses the Crossref `/v1/works` endpoint and follows `next-cursor` until the result set is exhausted.

## Security

If an API token has ever been pasted into chat, source control, logs, screenshots, or tickets, rotate/revoke it and use the replacement only through GitHub Secrets and Streamlit Secrets.
