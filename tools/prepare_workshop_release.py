"""Build a local Workshop candidate using the repository assets and a previous release."""

import argparse
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path, help="Published mod folder with descriptor.mod and thumbnail.png")
    parser.add_argument("output", type=Path, help="New candidate directory")
    parser.add_argument("--version", required=True, help="Release label, for example 2026.12.11-rc7")
    args = parser.parse_args()

    repo = Path(__file__).resolve().parents[1]
    output = args.output.resolve()
    folders = ("localisation", "interface", "gfx")
    if output.exists() or any(output.is_relative_to(repo / folder) for folder in folders):
        parser.error("Choose a new output directory outside the source asset folders.")
    if not re.fullmatch(r"[\w.-]+", args.version):
        parser.error("Use letters, digits, dots, underscores or hyphens in the version.")
    descriptor = (args.previous / "descriptor.mod").read_bytes()
    if not re.search(rb'(?m)^\s*remote_file_id\s*=\s*"2780353801"\s*$', descriptor):
        parser.error("The previous descriptor must belong to Workshop item 2780353801.")
    descriptor, count = re.subn(
        rb'(?m)^(version\s*=\s*")[^"]*"',
        lambda m: m[1] + args.version.encode("utf-8") + b'"',
        descriptor,
    )
    if count != 1:
        parser.error("Expected one version in the previous descriptor.")

    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temp:
        package = Path(temp) / "package"
        for folder in folders:
            shutil.copytree(repo / folder, package / folder)
        shutil.copy2(args.previous / "thumbnail.png", package / "thumbnail.png")
        (package / "descriptor.mod").write_bytes(descriptor)
        subprocess.run([sys.executable, str(repo / "tools/generate_korean_localisation.py"),
                        str(package), "--check"], check=True)
        package.rename(output)
    print(f"Prepared {output}")


if __name__ == "__main__":
    main()
