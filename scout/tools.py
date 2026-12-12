"""Adzuna jobs API exposed as a LangChain tool. Never raises: errors are returned
as data so the model/graph can decide what to do."""
import os, time
from datetime import datetime, timezone
import requests
from langchain_core.tools import tool

BASE = "https://api.adzuna.com/v1/api/jobs"


def _normalise(r: dict) -> dict:
    created = r.get("created")
    age = None
    if created:
        try:
            age = (datetime.now(timezone.utc) - datetime.fromisoformat(created.replace("Z", "+00:00"))).days
        except ValueError:
            pass
    return {
        "id": str(r.get("id")),
        "title": r.get("title", ""),
        "company": (r.get("company") or {}).get("display_name", "Unknown"),
        "location": (r.get("location") or {}).get("display_name", ""),
        "salary_min": r.get("salary_min"),
        "salary_max": r.get("salary_max"),
        "salary_predicted": str(r.get("salary_is_predicted", "0")) == "1",
        "age_days": age,
        "description": (r.get("description") or "")[:1200],
    }


@tool
def search_jobs(what: str, where: str = "", country: str = "us", page: int = 1,
                max_days_old: int = 30, results_per_page: int = 50) -> dict:
    """Search real job postings via the Adzuna API.

    Args:
        what: job title / keywords, e.g. "data analyst"
        where: location text, e.g. "Bangalore" or "Austin, Texas". Empty = country-wide.
        country: Adzuna country code (in, us, gb, au, ca, de, fr, sg).
        page: result page, starting at 1.
        max_days_old: only postings newer than this many days.
        results_per_page: up to 50.
    Returns dict with 'postings' (list) and 'error' (str or None).
    """
    params = {"app_id": os.getenv("ADZUNA_APP_ID"), "app_key": os.getenv("ADZUNA_APP_KEY"),
              "what": what, "results_per_page": min(results_per_page, 50),
              "max_days_old": max_days_old, "content-type": "application/json"}
    if where:
        params["where"] = where
    url = f"{BASE}/{country}/search/{page}"
    last_err = None
    for attempt in range(4):
        try:
            resp = requests.get(url, params=params, timeout=15)
            if resp.status_code == 429 or resp.status_code >= 500:
                last_err = f"HTTP {resp.status_code}"
                time.sleep(2 ** attempt)
                continue
            if resp.status_code != 200:
                return {"postings": [], "error": f"HTTP {resp.status_code}: {resp.text[:150]}"}
            data = resp.json()
            return {"postings": [_normalise(r) for r in data.get("results", [])],
                    "total_available": data.get("count"), "error": None}
        except (requests.Timeout, requests.ConnectionError) as e:
            last_err = type(e).__name__
            time.sleep(2 ** attempt)
    return {"postings": [], "error": f"gave up after retries: {last_err}"}
