from __future__ import annotations

import hashlib
from pathlib import Path


def main() -> None:
    repository = Path(__file__).resolve().parents[2]
    manifest = repository / "MANIFEST.sha256"
    paths = sorted(
        path
        for path in repository.rglob("*")
        if path.is_file()
        and ".git" not in path.parts
        and path != manifest
    )
    with manifest.open("w", encoding="utf-8", newline="\n") as output:
        for path in paths:
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            relative = path.relative_to(repository).as_posix()
            output.write(f"{digest}  {relative}\n")
    print(f"{len(paths)} files hashed")


if __name__ == "__main__":
    main()
