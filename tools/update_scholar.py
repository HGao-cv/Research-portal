#!/usr/bin/env python3
"""Refresh assets/scholar.json from the Google Scholar profile via SerpAPI.

Google Scholar blocks direct requests from CI machines (HTTP 403/503), so the
numbers come through SerpAPI's `google_scholar_author` engine. One request
returns the profile stats (total citations, h-index, i10) plus the article list,
where each entry carries the cluster id in `citation_id`
("U4zbmyIAAAAJ:<cluster>") — the same id used in the `citation_for_view` links
and in the `data-cluster` attributes on the homepage.

If SERPAPI_API_KEY is not configured the script exits 0 without touching the
JSON, so the scheduled workflow stays green until the secret is added.
"""
import datetime
import json
import os
import sys
import urllib.parse
import urllib.request

USER_ID = "U4zbmyIAAAAJ"
API_URL = "https://serpapi.com/search.json"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "scholar.json")

API_KEY = os.environ.get("SERPAPI_API_KEY", "").strip()


def fetch():
    params = {
        "engine": "google_scholar_author",
        "author_id": USER_ID,
        "hl": "en",
        "api_key": API_KEY,
    }
    url = API_URL + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "curl/8"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8", "ignore"))
    if "error" in data:
        raise RuntimeError("SerpAPI error: %s" % data["error"])
    return data


def parse_stats(data):
    """Return (citations, h_index, i10) from the cited_by table."""
    table = data.get("cited_by", {}).get("table", [])

    def row_all(row):
        for cell in row.values():
            if isinstance(cell, dict) and "all" in cell:
                return int(cell["all"])
        raise RuntimeError("could not find 'all' value in cited_by row")

    if len(table) < 2:
        raise RuntimeError("cited_by table missing or too short")
    citations = row_all(table[0])
    hindex = row_all(table[1])
    i10 = row_all(table[2]) if len(table) > 2 else 0
    return citations, hindex, i10


def parse_articles(data):
    """Return {cluster_id: citation_count} for the articles on this page."""
    papers = {}
    for art in data.get("articles", []):
        cid = art.get("citation_id", "")
        if ":" not in cid:
            continue
        cluster = cid.split(":", 1)[1]
        papers[cluster] = int(art.get("cited_by", {}).get("value", 0) or 0)
    return papers


def main():
    if not API_KEY:
        print("SERPAPI_API_KEY is not configured; skipping update.")
        return 0

    try:
        page = fetch()
        citations, hindex, i10 = parse_stats(page)
        fresh = parse_articles(page)
    except Exception as exc:  # noqa: BLE001
        print("fetch failed, keeping existing data: %s" % exc)
        return 1

    old = {}
    if os.path.exists(OUT):
        try:
            with open(OUT, encoding="utf-8") as fh:
                old = json.load(fh)
        except Exception:  # noqa: BLE001
            old = {}

    # Guard against a truncated or mis-parsed response: totals may legitimately
    # dip a little (merged duplicates), but not by more than 2%.
    if citations < int(old.get("citations", 0)) * 0.98:
        print("parsed citations (%d) lower than existing, skipping" % citations)
        return 1

    papers = dict(old.get("papers", {}))
    papers.update(fresh)

    if (citations == old.get("citations")
            and hindex == old.get("hindex")
            and i10 == old.get("i10")
            and papers == old.get("papers", {})):
        print("no change: citations=%d h-index=%d" % (citations, hindex))
        return 0

    data = {
        "citations": citations,
        "hindex": hindex,
        "i10": i10,
        "updated": datetime.date.today().isoformat(),
        "papers": papers,
    }
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    print("updated: citations=%d h-index=%d papers=%d" % (citations, hindex, len(papers)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
