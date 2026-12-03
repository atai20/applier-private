#!/usr/bin/env python3
"""Pick today's postings from the SimplifyJobs internship feed.

Keeps active, undergrad-eligible software / AI-ML / data internships on an ATS the
engine supports (Greenhouse, Lever, Ashby, Workday). New York and remote roles
rank first, then everything else, newest first. Postings already tried (see
internship-apps/seen-postings.json) or submitted are skipped.

Usage (from apply-engine/):
  python scripts/daily_targets.py --max 15          # prints one JSON object per line
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import httpx

ENGINE = Path(__file__).resolve().parent.parent
DATA = ENGINE.parent / "internship-apps"
SEEN = DATA / "seen-postings.json"
LEDGER = DATA / "submitted-ledger.json"
QUEUE = DATA / "apply-queue.json"

FEED = "https://raw.githubusercontent.com/SimplifyJobs/Summer2027-Internships/dev/.github/scripts/listings.json"
CATEGORIES = {"software", "software engineering", "ai/ml/data", "data science, ai & machine learning"}
TERMS = {"summer 2027", "fall 2027", "winter 2027", "spring 2027", "winter 2028", "spring 2028", "n/a"}
ATS = (
    ("greenhouse", re.compile(r"greenhouse\.io", re.I)),
    ("lever", re.compile(r"jobs\.lever\.co", re.I)),
    ("ashby", re.compile(r"ashbyhq\.com", re.I)),
    ("workday", re.compile(r"myworkdayjobs\.com", re.I)),
)
SKIP_TITLE = re.compile(
    r"\b(ph\.?d|doctoral|mba|master'?s|graduate student|postdoc|freshman|sophomore|sales|tax|hr|human resources|"
    r"marketing|finance|accounting|audit|recruit\w*|legal|insights)\b", re.I)
TECH_TITLE = re.compile(
    r"\b(software|engineer\w*|developer|swe|data|machine learning|ml|ai|artificial intelligence|computer|web|"
    r"full[- ]?stack|back[- ]?end|front[- ]?end|platform|infrastructure|cloud|devops|research|technology|"
    r"applications?|mobile|security|analytics)\b", re.I)
US_STATE = re.compile(r",\s*(A[LKZR]|C[AOT]|D[EC]|FL|GA|HI|I[DLNA]|K[SY]|LA|M[EDAINSOT]|N[EVHJMYCD]|O[HKR]|PA|RI|S[CD]|"
                      r"T[NX]|UT|V[TA]|W[AVIY])\b")
US_PLACE = re.compile(r"\b(usa|united states|u\.s\.|nyc|sf|la|remote in us|remote$)", re.I)
PRIORITY_PLACE = re.compile(r"\b(new york|nyc|brooklyn|manhattan)\b|remote in usa|remote in us\b|^remote$", re.I)


def _us_locations(locations: list[str]) -> list[str]:
    return [loc for loc in locations if US_STATE.search(loc) or US_PLACE.search(loc.strip())]


def _load(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _url_key(url: str) -> str:
    return re.sub(r"[?#].*$", "", (url or "").strip().lower()).rstrip("/")


def already_handled() -> tuple[set[str], set[str]]:
    seen = _load(SEEN, {})
    ids = set(seen.keys()) if isinstance(seen, dict) else set()
    urls: set[str] = set()
    ledger = _load(LEDGER, {})
    rows = ledger.get("submitted", []) if isinstance(ledger, dict) else ledger if isinstance(ledger, list) else []
    urls |= {_url_key(r.get("url", "")) for r in rows if isinstance(r, dict)}
    queue = _load(QUEUE, {})
    items = queue.get("items", []) if isinstance(queue, dict) else queue if isinstance(queue, list) else []
    urls |= {_url_key(i.get("url", "")) for i in items if isinstance(i, dict)}
    return ids, urls


def ats_of(url: str) -> str | None:
    for name, pat in ATS:
        if pat.search(url or ""):
            return name
    return None


def pick(listings: list[dict], limit: int) -> list[dict]:
    seen_ids, seen_urls = already_handled()
    out = []
    for row in listings:
        if not (row.get("active") and row.get("is_visible", True)):
            continue
        if str(row.get("category", "")).lower() not in CATEGORIES:
            continue
        terms = {str(t).lower() for t in row.get("terms") or ["n/a"]}
        if not terms & TERMS:
            continue
        degrees = {str(d).lower() for d in row.get("degrees") or []}
        if degrees and "bachelor's" not in degrees:
            continue
        title = str(row.get("title", ""))
        if SKIP_TITLE.search(title) or not TECH_TITLE.search(title):
            continue
        if "n/a" in terms and not re.search(r"\bintern|co-?op\b", title, re.I):
            continue
        url = str(row.get("url", ""))
        ats = ats_of(url)
        if not ats or row.get("id") in seen_ids or _url_key(url) in seen_urls:
            continue
        us = _us_locations([str(x) for x in row.get("locations") or []])
        if not us:
            continue
        out.append({
            "id": row.get("id"),
            "company": row.get("company_name"),
            "title": title,
            "url": url,
            "ats": ats,
            "locations": row.get("locations") or [],
            "priority": any(PRIORITY_PLACE.search(loc.strip()) for loc in us),
            "date_posted": row.get("date_posted") or 0,
        })
    out.sort(key=lambda r: (not r["priority"], -int(r["date_posted"])))
    companies: set[str] = set()
    chosen = []
    for row in out:
        key = str(row["company"]).strip().lower()
        if key in companies:
            continue
        companies.add(key)
        chosen.append(row)
        if len(chosen) >= limit:
            break
    return chosen


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=15)
    args = ap.parse_args()
    resp = httpx.get(FEED, timeout=120, follow_redirects=True)
    resp.raise_for_status()
    for row in pick(resp.json(), args.max):
        print(json.dumps(row))
    return 0


if __name__ == "__main__":
    sys.exit(main())
