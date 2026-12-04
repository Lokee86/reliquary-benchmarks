import argparse
import datetime
import hashlib
import json
import mmap
import os
import re
import struct
from pathlib import Path

UUID = re.compile(r"^[0-9a-f-]{36}$")

def field(data, at, cap):
    size = struct.unpack_from("<I", data, at)[0]
    if size > cap or at+4+size > len(data):
        raise ValueError("invalid field")
    return data[at+4:at+4+size].decode("utf-8"), at+4+size

def opt_field(data, at):
    if data[at] == 1:
        return field(data, at+1, 256)
    if data[at] != 0:
        raise ValueError("invalid option")
    return None, at+1

def turns(path):
    with open(path, "rb") as file, mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as data:
        for hit in re.finditer(b"RELTURN2", data):
            record_at = hit.start()
            try:
                stamp = struct.unpack_from("<q", data, record_at+8)[0]
                node, end = field(data, record_at+48, 128)
                conv, end = field(data, end, 128)
                if not UUID.fullmatch(node) or not UUID.fullmatch(conv):
                    continue
                parent, end = opt_field(data, end)
                role, end = field(data, end, 64)
                _, end = opt_field(data, end)
                if role not in ("user", "assistant"):
                    continue
                contents, _ = field(data, end, 2**24)
                date = datetime.datetime.fromtimestamp(stamp/1e9, datetime.timezone.utc).date().isoformat()
            except (ValueError, IndexError, OverflowError, OSError, struct.error):
                continue
            yield {"node": node, "conversation": conv, "parent": parent, "role": role,
                   "date": date, "text": contents, "record_at": record_at}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("rel", type=Path)
    parser.add_argument("--pattern")
    parser.add_argument("--role")
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--conversation", action="append")
    parser.add_argument("--node", action="append")
    args = parser.parse_args()
    pattern = re.compile(args.pattern, re.I) if args.pattern else None
    shown = 0
    for row in turns(args.rel):
        if args.role and row["role"] != args.role:
            continue
        if args.conversation and row["conversation"] not in args.conversation:
            continue
        if args.node and row["node"] not in args.node:
            continue
        if pattern:
            m = pattern.search(row["text"])
            if not m:
                continue
            row["text"] = row["text"][max(0,m.start()-95):m.end()+260]
        elif not args.node:
            row["text"] = row["text"][:900]
        if re.search(r"(?:bearer |api[_ -]?key\s*[:=]\s*)[A-Za-z0-9_-]{15,}", row["text"], re.I):
            continue
        print(json.dumps(row, ensure_ascii=True))
        shown += 1
        if shown >= args.limit:
            break

if __name__ == "__main__":
    main()
