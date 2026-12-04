"""Local lexical Archive index and matched snippets for the benchmark."""

import hashlib
import json
import os
import re
import sqlite3
import sys
from pathlib import Path

from archive_evidence import turns

ROOT = Path(__file__).resolve().parent
REL = Path(os.environ.get("SPACE_ROCKS_REL",
    "C:/!bin/workspace/reliquary-fixtures/local/authoritative/chatgpt-import-2026-11-23/rels/Space Rocks.rel"))
FROZEN_SHA = "b208a58f5929a96a4c9e6ceee2d806ebf3aa20c5002fa4738de10bc023324e78"
DB = ROOT / "archive-local.sqlite"
STOP = set(("a an the on of in to it what which did does was is who why how and or after before "
            "later for find search does should would has have had are be when since with as by "
            "from one current latest earlier final project space rocks decision").split())
KEY = re.compile(r"[^\W_]+", re.UNICODE)
SECRET = re.compile(
    r"(?:-----BEGIN [A-Z ]*PRIVATE KEY-----|(?:(?:bearer|api[_ -]?key|password|access[_ -]?token)"
    r"\s*[:=]?\s*[\"']?)[A-Za-z0-9_./+=-]{14,}|(?:sk-(?:proj-)?|gh[pousr]_|github_pat_)[A-Za-z0-9_-]{14,})",
    re.I,
)

def check_frozen():
    with REL.open("rb") as f:
        actual = hashlib.file_digest(f, "sha256").hexdigest()
    if actual != FROZEN_SHA:
        raise RuntimeError("Unexpected Space Rocks fixture digest")
    return actual

def build():
    check_frozen()
    if DB.exists():
        raise RuntimeError("Local Archive index already exists")
    c = sqlite3.connect(DB)
    c.execute("create virtual table archive using fts5(body, conversation UNINDEXED, node UNINDEXED, date UNINDEXED, role UNINDEXED, tokenize='unicode61')")
    seen = set()
    def rows():
        for row in turns(REL):
            key = (row["conversation"], row["node"])
            if key in seen:
                continue
            seen.add(key)
            yield row["text"], *key, row["date"], row["role"]
    with c:
        c.executemany("insert into archive(body,conversation,node,date,role) values(?,?,?,?,?)", rows())
    result = {"unique_user_assistant_turns": len(seen), "rel_sha256": FROZEN_SHA}
    (ROOT / "archive-index.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result))

def connection():
    return sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True)

def tokens(text):
    return list(dict.fromkeys(w.lower() for w in KEY.findall(text) if w.lower() not in STOP and len(w) >= 2))

def hits(c, query, limit=12):
    words = tokens(query)[:18]
    if not words:
        return []
    match = " OR ".join('"' + term + '"' for term in words)
    rows = c.execute(
        "select conversation,node,date,role,snippet(archive,0,'','',' … ',48) "
        "from archive where archive match ? order by bm25(archive), rowid limit ?", (match,limit),
    )
    return [dict(zip(("conversation","node","date","role","snippet"), row)) for row in rows]

def focus(text, query, limit=1000):
    text = text.strip()
    if len(text) <= limit:
        return text
    words = set(tokens(query))
    starts = [0] + [max(0, m.start() - limit//5) for m in KEY.finditer(text) if m.group().lower() in words]
    # Distinct matching terms let a tightly related paragraph beat repeated keywords.
    p = max(starts, key=lambda x: len(words.intersection(tokens(text[x:x+limit]))))
    cut = text[p:p+limit].strip()
    return ("…" if p else "") + cut + ("…" if p + limit < len(text) else "")

if __name__ == "__main__":
    if sys.argv[1:] == ["--build"]:
        build()
    else:
        with connection() as db:
            for q in sys.argv[1:]:
                print(q)
                for row in hits(db,q,7):
                    if not SECRET.search(row["snippet"]):
                        print(row["date"], row["role"], row["node"][:8], row["snippet"].replace("\n"," ")[:390])
