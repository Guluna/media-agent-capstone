"""Fetch the capstone's input records from the arXiv API with a pinned, reproducible query.

Usage: python scripts/fetch_arxiv.py [--out data/records.jsonl]
"""

import argparse
import json
import time
import xml.etree.ElementTree as ET

import requests

API = "https://export.arxiv.org/api/query"
CATEGORIES = ["cs.CL", "cs.LG", "cs.CV", "stat.ML"]
PER_CATEGORY = 25
DATE_RANGE = "[202611010000 TO 202611302359]"
NS = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}


def fetch(category: str, n: int) -> list[dict]:
    params = {
        "search_query": f"cat:{category} AND submittedDate:{DATE_RANGE}",
        "sortBy": "submittedDate",
        "sortOrder": "ascending",
        "max_results": n * 3,  # extra so cross-listed papers can be dropped
    }
    r = requests.get(API, params=params, headers={"User-Agent": "capstone-fetch/0.1"}, timeout=60)
    r.raise_for_status()
    root = ET.fromstring(r.content)
    out = []
    for e in root.findall("a:entry", NS):
        primary = e.find("arxiv:primary_category", NS).get("term")
        if primary != category:
            continue
        out.append(
            {
                "id": e.find("a:id", NS).text.rsplit("/", 1)[-1].split("v")[0],
                "title": " ".join(e.find("a:title", NS).text.split()),
                "abstract": " ".join(e.find("a:summary", NS).text.split()),
                "primary_category": primary,
                "authors": [a.find("a:name", NS).text for a in e.findall("a:author", NS)],
                "published": e.find("a:published", NS).text,
                "url": e.find("a:id", NS).text,
            }
        )
        if len(out) == n:
            break
    return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", default="data/records.jsonl")
    args = p.parse_args()
    records = []
    for i, cat in enumerate(CATEGORIES):
        if i:
            time.sleep(3)  # arXiv asks for 3 s between calls
        got = fetch(cat, PER_CATEGORY)
        print(f"{cat}: {len(got)}")
        records += got
    with open(args.out, "w") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in records)
    print(f"wrote {len(records)} records to {args.out}")


if __name__ == "__main__":
    main()
