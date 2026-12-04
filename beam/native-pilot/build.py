"""Build a native BEAM binary using the local Reliquary dependency cache."""

import argparse
from pathlib import Path
import subprocess


SOURCE = Path(__file__).resolve().parent
BINARIES = {"beam-context-pilot": "src/main.rs",
            "beam-judge-transport": "src/bin/beam-judge-transport.rs"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core", type=Path, default=SOURCE.parents[2] / "Reliquary")
    parser.add_argument("--bin", choices=BINARIES, default="beam-context-pilot")
    args = parser.parse_args()
    core = args.core.resolve(strict=True)
    build = core / ".test-tmp" / "beam-native-pilot-build"
    build.mkdir(parents=True, exist_ok=True)

    manifest = (SOURCE / "Cargo.toml").read_text(encoding="utf-8")
    manifest = manifest.replace("../../../Reliquary", core.as_posix())
    for name, source in BINARIES.items():
        manifest += f'\n[[bin]]\nname = "{name}"\npath = "{(SOURCE / source).as_posix()}"\n'
    path = build / "Cargo.toml"
    if not path.exists() or path.read_text(encoding="utf-8") != manifest:
        path.write_text(manifest, encoding="utf-8")

    core_lock = (core / "Cargo.lock").read_bytes()
    seed = build / "source-lock.toml"
    lock = build / "Cargo.lock"
    if not lock.is_file() or not seed.is_file() or seed.read_bytes() != core_lock:
        lock.write_bytes(core_lock)
        seed.write_bytes(core_lock)

    target = core / "cli" / "target"
    subprocess.run(
        ["cargo", "build", "--offline", "--manifest-path", str(path),
         "--target-dir", str(target), "--bin", args.bin, "-j", "1"],
        cwd=core, check=True,
    )


if __name__ == "__main__":
    main()
