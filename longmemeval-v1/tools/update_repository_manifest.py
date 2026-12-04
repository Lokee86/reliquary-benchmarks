from __future__ import annotations

import hashlib
import os
import subprocess
from pathlib import Path


def main() -> None:
    repository = Path(__file__).resolve().parents[2]
    manifest = repository / "MANIFEST.sha256"
    tracked = subprocess.run(
        [
            "git",
            "-C",
            str(repository),
            "ls-files",
            "--cached",
            "--others",
            "--exclude-standard",
            "-z",
        ],
        check=True,
        capture_output=True,
    ).stdout
    paths = sorted(
        repository / Path(os.fsdecode(relative))
        for relative in tracked.split(bytes([0]))
        if relative
        and (repository / Path(os.fsdecode(relative))) != manifest
        and (repository / Path(os.fsdecode(relative))).is_file()
    )
    with manifest.open("w", encoding="utf-8", newline=chr(10)) as output:
        for path in paths:
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            relative = path.relative_to(repository).as_posix()
            output.write(f"{digest}  {relative}" + chr(10))
    print(f"{len(paths)} files hashed")


if __name__ == "__main__":
    main()