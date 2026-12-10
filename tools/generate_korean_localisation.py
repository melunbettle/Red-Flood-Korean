"""Generate the Korean language slot from a packaged mod's English localisation."""

import argparse
from pathlib import Path
import re


ENGLISH_HEADER = re.compile(r"(?m)^(l_english)(?=:[ \t]*\r?$)")
ENGLISH_SUFFIX = re.compile(r"_[lI]_english[ \t]*(?=\.yml$)")
LOCALISATION_KEY = re.compile(r"^[ \t]*([A-Za-z0-9_.-]+)[ \t]*:")
WORLD_NEWS_OVERRIDE_KEYS = Path(__file__).with_name("world_news_override_keys.txt")
ACTIVE_EVENT_OVERRIDE_KEYS = Path(__file__).with_name("active_event_override_keys.txt")
SHARED_RF_OVERRIDE_KEYS = Path(__file__).with_name("shared_rf_override_keys.txt")


def prioritize_keys(
    localisation: Path, files: dict[Path, bytes], manifest: Path, filename: str
) -> None:
    entries = manifest.read_text(encoding="utf-8").splitlines()
    keys = set(entries)
    if not keys or len(keys) != len(entries) or "" in keys:
        raise ValueError(f"Override keys must be nonempty and unique in {manifest.name}")

    target = localisation / "replace" / filename
    if target in files:
        raise ValueError(f"Expected no existing source for {target}")

    korean = localisation / "korean"
    overrides = []
    remaining = keys.copy()
    for source, content in files.items():
        if not source.is_relative_to(korean):
            continue

        retained = []
        moved = False
        for line in content.decode("utf-8-sig").splitlines(keepends=True):
            match = LOCALISATION_KEY.match(line)
            if not match or match[1] not in keys:
                retained.append(line)
                continue

            key = match[1]
            if key not in remaining:
                raise ValueError(f"Duplicate override key in {manifest.name}: {key}")
            remaining.remove(key)
            overrides.append(line.rstrip("\r\n") + "\n")
            moved = True

        if moved:
            files[source] = "".join(retained).encode("utf-8-sig")

    if remaining:
        raise ValueError(f"Missing override keys in {manifest.name}: " + ", ".join(sorted(remaining)))

    files[target] = ("l_korean:\n" + "".join(overrides)).encode("utf-8-sig")


def korean_files(mod_root: Path) -> dict[Path, bytes]:
    localisation = mod_root / "localisation"
    if not (localisation / "english").is_dir():
        raise ValueError(f"Missing English localisation in {mod_root}")

    files = {}
    for folder, destination in (("english", "korean"), ("replace", "replace")):
        source = localisation / folder
        for path in sorted(source.rglob("*.yml")):
            name = ENGLISH_SUFFIX.sub("_l_korean", path.name)
            if name == path.name:
                continue

            canonical_name = name.replace("_l_korean.yml", "_l_english.yml")
            if path.name != canonical_name and path.with_name(canonical_name).is_file():
                # Prefer the current file over an older spelling of its suffix.
                continue

            text = path.read_bytes().decode("utf-8-sig")
            korean, headers = ENGLISH_HEADER.subn("l_korean", text)
            if not headers:
                # Headerless files are inactive in the English slot.
                continue
            if headers != 1:
                raise ValueError(f"Expected one English language header in {path}")

            target = localisation / destination / path.relative_to(source).with_name(name)
            if target in files:
                raise ValueError(f"More than one English file maps to {target}")
            files[target] = korean.encode("utf-8-sig")

    if not files:
        raise ValueError(f"No English localisation files to convert in {mod_root}")
    prioritize_keys(localisation, files, WORLD_NEWS_OVERRIDE_KEYS, "RF_World_News_Override_l_korean.yml")
    prioritize_keys(localisation, files, ACTIVE_EVENT_OVERRIDE_KEYS, "RF_Active_Event_Override_l_korean.yml")
    prioritize_keys(localisation, files, SHARED_RF_OVERRIDE_KEYS, "RF_Shared_Key_Override_l_korean.yml")
    return files


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mod_root", type=Path, help="Packaged mod folder containing localisation/english")
    parser.add_argument("--check", action="store_true", help="Check the existing Korean files without editing")
    args = parser.parse_args()

    files = korean_files(args.mod_root)
    if args.check:
        mismatches = [
            str(path)
            for path, content in files.items()
            if not path.is_file()
            or path.read_bytes().replace(b"\r\n", b"\n") != content.replace(b"\r\n", b"\n")
        ]
        if mismatches:
            parser.exit(1, "Korean localisation differs:\n" + "\n".join(mismatches) + "\n")
        print(f"Verified {len(files)} Korean localisation files.")
        return

    for path, content in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    print(f"Generated {len(files)} Korean localisation files.")


if __name__ == "__main__":
    main()
