import json
import os
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import streamlit as st

from crossref_client import CrossrefClient

st.set_page_config(page_title="Crossref Data Acquisition", page_icon="🔬", layout="wide")

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)


def get_secret(name: str, default: str = "") -> str:
    try:
        return str(st.secrets.get(name, default))
    except Exception:
        return os.getenv(name, default)


def load_runs():
    manifest = DATA_DIR / "manifest.json"
    if not manifest.exists():
        return []
    try:
        return json.loads(manifest.read_text(encoding="utf-8"))
    except Exception:
        return []


def save_manifest(runs):
    (DATA_DIR / "manifest.json").write_text(json.dumps(runs, indent=2), encoding="utf-8")


def run_acquisition(start_date, end_date, work_type, rows, max_records=None):
    token = get_secret("CROSSREF_PLUS_API_TOKEN")
    mailto = get_secret("CROSSREF_MAILTO")
    if not token:
        st.error("CROSSREF_PLUS_API_TOKEN is not configured. Add it to Streamlit Secrets.")
        return

    run_id = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    out_dir = DATA_DIR / str(start_date.year) / f"{start_date.month:02d}" / str(start_date)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"run_{run_id}.jsonl"

    client = CrossrefClient(token=token, mailto=mailto, rows=rows)
    progress = st.progress(0.0)
    status = st.empty()
    count = 0
    pages = 0
    first_page = True

    try:
        with out_file.open("w", encoding="utf-8") as fh:
            for page, items, total, next_cursor in client.iter_works(start_date, end_date, work_type):
                pages += 1
                for item in items:
                    fh.write(json.dumps(item, ensure_ascii=False) + "\n")
                    count += 1
                    if max_records and count >= max_records:
                        break
                status.info(f"Page {pages} | Records {count:,} | API total-results {total:,}")
                progress.progress(min(1.0, count / max_records) if max_records else min(0.99, pages / 100))
                if max_records and count >= max_records:
                    break
                first_page = False

        runs = load_runs()
        runs.insert(0, {
            "run_id": run_id,
            "started_at_utc": datetime.utcnow().isoformat() + "Z",
            "start_date": str(start_date),
            "end_date": str(end_date),
            "type": work_type,
            "records": count,
            "pages": pages,
            "file": str(out_file).replace("\\", "/"),
            "status": "COMPLETED",
        })
        save_manifest(runs[:500])
        progress.progress(1.0)
        st.success(f"Completed: {count:,} records across {pages} pages. Raw JSONL saved to {out_file}.")
    except Exception as exc:
        st.exception(exc)


st.title("🔬 Crossref Data Acquisition Platform")
st.caption("Metadata Plus • Cursor pagination • Daily GitHub Actions ingestion • Streamlit explorer")

runs = load_runs()

c1, c2, c3, c4 = st.columns(4)
c1.metric("Acquisition runs", len(runs))
c2.metric("Last run records", f"{runs[0]['records']:,}" if runs else "0")
c3.metric("Last run pages", runs[0]["pages"] if runs else "0")
c4.metric("API", "Configured" if get_secret("CROSSREF_PLUS_API_TOKEN") else "Not configured")

with st.sidebar:
    st.header("Acquisition")
    start = st.date_input("Start date", date(2026, 1, 22))
    end = st.date_input("End date", date(2026, 4, 11))
    work_type = st.text_input("Work type", "journal-article")
    rows = st.number_input("Rows per request", 1, 1000, 1000)
    max_records = st.number_input("Max records (0 = all)", 0, 10_000_000, 0, step=1000)
    if st.button("▶ Run Crossref acquisition", type="primary", use_container_width=True):
        if start > end:
            st.error("Start date must be on or before end date.")
        else:
            run_acquisition(start, end, work_type, int(rows), int(max_records) or None)

st.subheader("Configured request")
st.code(
    f"https://api.crossref.org/v1/works?filter=from-created-date:{start},until-created-date:{end},type:{work_type}&rows={rows}&cursor=*",
    language="text",
)

st.subheader("Run history")
if runs:
    st.dataframe(pd.DataFrame(runs), use_container_width=True, hide_index=True)
else:
    st.info("No local runs yet. Use Run Crossref acquisition or wait for the scheduled GitHub Action.")

st.subheader("Data explorer")
jsonl_files = sorted(DATA_DIR.glob("**/*.jsonl"), reverse=True)
if jsonl_files:
    selected = st.selectbox("Select JSONL run", jsonl_files)
    limit = st.slider("Preview rows", 10, 1000, 100)
    records = []
    with selected.open(encoding="utf-8") as fh:
        for i, line in enumerate(fh):
            if i >= limit:
                break
            records.append(json.loads(line))
    st.dataframe(pd.json_normalize(records), use_container_width=True, hide_index=True)
    st.download_button("Download selected JSONL", selected.read_bytes(), file_name=selected.name, mime="application/jsonl")
else:
    st.info("No JSONL files found yet.")

st.divider()
st.caption("Never store API tokens in GitHub source files. Configure CROSSREF_PLUS_API_TOKEN in Streamlit Secrets and/or GitHub Actions Secrets.")
