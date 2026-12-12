"""Everything numeric lives here, in plain code, so every figure is traceable."""
import re, statistics
from collections import Counter

CURRENCY = {"in": "INR", "us": "USD", "gb": "GBP", "au": "AUD", "ca": "CAD",
            "de": "EUR", "fr": "EUR", "sg": "SGD"}

# Confidence thresholds (justified in WRITEUP.md): by number of postings behind a claim.
HIGH_N, MEDIUM_N = 50, 15

ALIASES = {"postgres": "PostgreSQL", "postgresql": "PostgreSQL", "psql": "PostgreSQL",
           "powerbi": "Power BI", "power bi": "Power BI", "ms excel": "Excel",
           "microsoft excel": "Excel", "excel": "Excel", "js": "JavaScript",
           "javascript": "JavaScript", "py": "Python", "python": "Python",
           "tableau": "Tableau", "sql": "SQL", "mysql": "MySQL", "ml": "Machine Learning",
           "machine learning": "Machine Learning", "k8s": "Kubernetes", "kubernetes": "Kubernetes",
           "aws": "AWS", "amazon web services": "AWS", "gcp": "GCP", "google cloud": "GCP"}


def canon_skill(s: str) -> str:
    key = re.sub(r"[^a-z0-9+# ]", "", s.lower()).strip()
    return ALIASES.get(key, s.strip().title() if key == s.strip().lower() else s.strip())


def confidence_for(n: int) -> str:
    return "High" if n >= HIGH_N else "Medium" if n >= MEDIUM_N else "Low"


_STOP = {"senior", "junior", "sr", "jr", "lead", "the", "a", "of", "and", "-", "/"}


def _tokens(t: str) -> set:
    return {w for w in re.findall(r"[a-z0-9+#]+", t.lower()) if w not in _STOP}


def is_relevant_by_title(title: str, variants: list[str]) -> bool:
    """Cheap code-side relevance check, used only for the 'enough postings?' routing."""
    tt = _tokens(title)
    for v in variants:
        vt = _tokens(v)
        if vt and len(vt & tt) / len(vt) >= 0.6:
            return True
    return False


def dedupe(existing: list[dict], new: list[dict]) -> list[dict]:
    seen = {(p["id"]) for p in existing} | {(p["title"].lower(), p["company"].lower(), p["location"].lower()) for p in existing}
    out = list(existing)
    for p in new:
        k = (p["title"].lower(), p["company"].lower(), p["location"].lower())
        if p["id"] in seen or k in seen:
            continue
        seen.add(p["id"]); seen.add(k); out.append(p)
    return out


def annual_salary(p: dict):
    """Return annualised midpoint or None. Predicted salaries are NOT counted as disclosed."""
    if p.get("salary_predicted"):
        return None
    vals = [v for v in (p.get("salary_min"), p.get("salary_max")) if v]
    if not vals:
        return None
    mid = sum(vals) / len(vals)
    if mid < 500:          # looks hourly
        mid *= 2080
    elif mid < 15000 and p.get("_country") != "in":   # looks monthly
        mid *= 12
    return mid


def _q(vals):
    if len(vals) < 4:
        return (min(vals), max(vals))
    q = statistics.quantiles(vals, n=4)
    return (q[0], q[2])


def compute_stats(postings: list[dict], tags: list[dict], country: str, plan: dict) -> dict:
    tagmap = {t["id"]: t for t in tags}
    relevant = [p for p in postings if tagmap.get(p["id"], {}).get("is_relevant")]
    n = len(relevant)
    for p in relevant:
        p["_country"] = country
    ages = [p["age_days"] for p in relevant if p["age_days"] is not None]
    sal = [s for s in (annual_salary(p) for p in relevant) if s]
    if len(sal) >= 5:  # drop absurd outliers (parsing errors) beyond 5x/0.2x the median
        m = statistics.median(sal)
        sal = [s for s in sal if m / 5 <= s <= m * 5]
    skill_counter = Counter()
    for p in relevant:
        skill_counter.update({canon_skill(s) for s in tagmap[p["id"]].get("skills", []) if s.strip()})
    employers = Counter(p["company"] for p in relevant if p["company"] != "Unknown")
    return {
        "currency": CURRENCY.get(country, "local currency"), "period": "annual",
        "n_fetched": len(postings), "n_relevant": n,
        "recency": {"median_age_days": statistics.median(ages) if ages else None,
                    "share_last_14_days": round(sum(a <= 14 for a in ages) / len(ages), 2) if ages else None},
        "top_employers": employers.most_common(5),
        "n_distinct_employers": len(employers),
        "salary": {"n_disclosed": len(sal),
                   "disclosure_rate": round(len(sal) / n, 2) if n else 0,
                   "median": round(statistics.median(sal)) if sal else None,
                   "p25": round(_q(sal)[0]) if sal else None,
                   "p75": round(_q(sal)[1]) if sal else None},
        "top_skills": [(s, c, round(c / n, 2)) for s, c in skill_counter.most_common(12)] if n else [],
        "titles_searched": plan.get("title_variants", []),
    }


def render_markdown(brief: dict, stats: dict, request: dict) -> str:
    b, rn = brief, brief["run_notes"]
    L = [f"# Talent Market Brief: {request.get('role')} - {request.get('location')}", "",
         "## Summary", b["summary"], "", "## Insights"]
    for i in b["insights"]:
        L.append(f"- **[{i['confidence']}]** {i['text']} _(n={i['n_postings']} postings)_")
    r = b["recommendations"]
    L += ["", "## Recommendations", f"- **Suggested title:** {r['job_title']}",
          f"- **Salary band:** {r['salary_band']}", f"- **Lead the JD with:** {', '.join(r['top_skills'])}",
          "", f"## Hiring outlook: {b['outlook']['rating']}", b["outlook"]["reason"], "", "## Run notes",
          f"- Postings fetched: {rn['postings_fetched']}; judged relevant and analysed: {rn['postings_analysed']}"]
    for qa in rn["questions_and_answers"]:
        L.append(f"- Asked: {qa['questions']} -> Answered: {qa['answer']}")
    for a in rn["assumptions"]:
        L.append(f"- Assumption/note: {a}")
    return "\n".join(L)
