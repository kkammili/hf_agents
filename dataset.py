import os

import requests
from dotenv import load_dotenv

ROWS_BY_TASK_ID = {}
load_dotenv()

def _load_rows_by_task_id():
    if ROWS_BY_TASK_ID:
        return

    token = os.getenv("HF_TOKEN")
    headers = {
        "User-Agent": "hf-gaia-agent/1.0 (+https://huggingface.co/spaces; contact: local-dev)",
        "Accept": "application/json,text/plain,*/*",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    base_url = "https://datasets-server.huggingface.co/rows"
    params = {
        "dataset": "gaia-benchmark/GAIA",
        "config": "2023_all",
        "split": "validation",
        "offset": 0,
        "length": 100,
    }
    while True:
        resp = requests.get(base_url, headers=headers, params=params, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        rows = data.get("rows", [])
        if not rows:
            break

        for item in rows:
            row = item.get("row", {})
            task_id = row.get("task_id")
            if task_id:
                ROWS_BY_TASK_ID[task_id] = row

        params["offset"] += len(rows)
        if params["offset"] >= data.get("num_rows_total", 0):
            break


def get_row_by_task_id(task_id: str):
    _load_rows_by_task_id()
    return ROWS_BY_TASK_ID.get(task_id)