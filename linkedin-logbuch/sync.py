#!/usr/bin/env python3
"""Fetch the LinkedIn DMA snapshot (contacts, messages, invitations) and
write document files for the Kontakt-Logbuch artifact database.

The access token is never read here: the session's network proxy adds it
to requests for api.linkedin.com.

Usage: python3 sync.py OUT_DIR [--token-expires YYYY-MM-DD]

Writes into OUT_DIR:
  chunk-<run>-<n>.json  raw rows, split to stay well under 256 KiB per document
  meta.json             run info and the list of chunk ids
Prints a JSON summary (counts only, no personal data).
"""
import argparse
import datetime as dt
import json
import os
import subprocess
import sys

API = "https://api.linkedin.com/rest/memberSnapshotData"
VERSION = "202312"
CHUNK_BYTES = 180_000

# Only the fields the logbook uses. Email addresses and invitation texts are dropped.
FIELDS = {
    "CONNECTIONS": ("conn", ["FIRST NAME", "LAST NAME", "URL", "COMPANY", "POSITION", "CONNECTED ON"]),
    "INBOX": ("msg", ["CONVERSATION ID", "FROM", "SENDER PROFILE URL", "TO", "RECIPIENT PROFILE URLS", "DATE", "CONTENT", "FOLDER"]),
    "INVITATIONS": ("inv", ["FROM", "TO", "SENT AT", "DIRECTION", "INVITERPROFILEURL", "INVITEEPROFILEURL"]),
    "MEMBER_SHARE_INFO": ("posts", ["DATE", "SHARELINK", "SHARECOMMENTARY", "VISIBILITY"]),
}
CONTENT_CHARS = 300   # enough of a message to tell the A/B/C templates apart
POST_CHARS = 160
OPTIONAL = {"MEMBER_SHARE_INFO"}


def get(url):
    out = subprocess.run(
        ["curl", "-sS", "-w", "\n%{http_code}", url, "-H", f"Linkedin-Version: {VERSION}"],
        capture_output=True, text=True, timeout=120,
    )
    if out.returncode != 0:
        raise RuntimeError(f"curl failed: {out.stderr.strip()}")
    body, _, code = out.stdout.rpartition("\n")
    return int(code), body


# Fields that identify the same record across LinkedIn's snapshot versions.
IDENTITY = {
    "CONNECTIONS": ["URL"],
    "INBOX": ["CONVERSATION ID", "DATE", "SENDER PROFILE URL"],
    "INVITATIONS": ["INVITERPROFILEURL", "INVITEEPROFILEURL", "SENT AT"],
    "MEMBER_SHARE_INFO": ["SHARELINK", "DATE"],
}


def fetch(domain):
    # LinkedIn keeps several snapshot versions of a domain, in no reliable order
    # (the newest is not always first). Read every version and merge the rows,
    # dropping the duplicates that repeat between versions.
    rows, seen, start = [], set(), 0
    while start < 20:
        code, body = get(f"{API}?q=criteria&domain={domain}&start={start}")
        if code == 404:
            break  # "No data found" ends the pages
        if code != 200 and domain in OPTIONAL:
            break  # posts are a nice-to-have; never block the contact sync on them
        if code in (401, 403):
            raise SystemExit(json.dumps({"ok": False, "error": "auth", "status": code,
                                         "hint": "Token abgelaufen oder ungültig: im LinkedIn Token Generator neu erzeugen."}))
        if code != 200:
            raise SystemExit(json.dumps({"ok": False, "error": "http", "status": code, "domain": domain}))
        data = json.loads(body)
        elements = data.get("elements", [])
        for el in elements:
            for r in el.get("snapshotData", []):
                up = {str(k).strip().upper(): v for k, v in r.items()}
                key = tuple(str(up.get(f, "")).strip().lower().rstrip("/") for f in IDENTITY[domain])
                if not any(key):
                    key = tuple(sorted((k, str(v)) for k, v in up.items()))
                if key in seen:
                    continue
                seen.add(key)
                rows.append(r)
        start += max(1, len(elements))
        total = (data.get("paging") or {}).get("total")
        if not elements or (total is not None and start >= total):
            break
    return rows


def slim(domain, rows):
    _, keep = FIELDS[domain]
    out = []
    for r in rows:
        up = {str(k).strip().upper(): v for k, v in r.items()}
        row = {k: up[k] for k in keep if up.get(k) not in (None, "")}
        if "CONTENT" in row:
            row["CONTENT"] = " ".join(str(row["CONTENT"]).split())[:CONTENT_CHARS]
        if "SHARECOMMENTARY" in row:
            row["SHARECOMMENTARY"] = " ".join(str(row["SHARECOMMENTARY"]).split())[:POST_CHARS]
        out.append(row)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out_dir")
    ap.add_argument("--token-expires", help="YYYY-MM-DD, shown as a reminder in the logbook")
    a = ap.parse_args()

    data = {key: slim(domain, fetch(domain)) for domain, (key, _) in FIELDS.items()}
    if not any(data.values()):
        print(json.dumps({"ok": False, "error": "empty", "hint": "LinkedIn liefert noch keine Daten."}))
        sys.exit(2)

    run = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d%H%M%S")
    chunks, cur, size = [], {"conn": [], "msg": [], "inv": [], "posts": []}, 0
    for key in ("conn", "msg", "inv", "posts"):
        for row in data[key]:
            s = len(json.dumps(row, ensure_ascii=False).encode()) + 1
            if size + s > CHUNK_BYTES and size:
                chunks.append(cur)
                cur, size = {"conn": [], "msg": [], "inv": [], "posts": []}, 0
            cur[key].append(row)
            size += s
    chunks.append(cur)

    os.makedirs(a.out_dir, exist_ok=True)
    ids = []
    for i, c in enumerate(chunks):
        doc_id = f"chunk-{run}-{i}"
        ids.append(doc_id)
        with open(os.path.join(a.out_dir, doc_id + ".json"), "w", encoding="utf-8") as f:
            json.dump(c, f, ensure_ascii=False)
    meta = {
        "fetchedAt": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "chunks": ids,
        "counts": {k: len(v) for k, v in data.items()},
        "source": "linkedin-dma",
    }
    if a.token_expires:
        meta["tokenExpires"] = a.token_expires
    with open(os.path.join(a.out_dir, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f)
    print(json.dumps({"ok": True, "run": run, "chunks": ids, "counts": meta["counts"],
                      "bytes": [os.path.getsize(os.path.join(a.out_dir, i + ".json")) for i in ids]}))


if __name__ == "__main__":
    main()
