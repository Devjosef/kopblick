import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULES_DIR = ROOT / "rules"
SOURCES_DIR = RULES_DIR / "sources"
MANIFEST_PATH = RULES_DIR / "sources.manifest.json"
TRACKED_FILES = [RULES_DIR / "se-2026.json"]


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def _collect_hashes() -> dict[str, str]:
    files: list[Path] = [p for p in TRACKED_FILES if p.exists()]
    if SOURCES_DIR.exists():
        for p in sorted(SOURCES_DIR.rglob("*")):
            if p.is_file():
                files.append(p)
    return {str(p.relative_to(ROOT)): _sha256(p) for p in files}


def main() -> int:
    parser = argparse.ArgumentParser(description="Bevaka ändringar i regelkällor")
    parser.add_argument("--update", action="store_true", help="Uppdatera manifest med aktuella hashar")
    args = parser.parse_args()

    current = _collect_hashes()

    if args.update or not MANIFEST_PATH.exists():
        MANIFEST_PATH.write_text(json.dumps(current, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"Sparade manifest ({len(current)} filer) till {MANIFEST_PATH.relative_to(ROOT)}")
        return 0

    baseline = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    changed = [k for k, v in current.items() if baseline.get(k) != v]
    removed = [k for k in baseline if k not in current]
    added = [k for k in current if k not in baseline]

    if not changed and not removed and not added:
        print("Inga ändringar i regelkällor sedan senaste manifest.")
        return 0

    print("Ändringar upptäckta i regelkällor:")
    for k in added:
        print(f"  + Ny fil: {k}")
    for k in changed:
        print(f"  ~ Ändrad fil: {k}")
    for k in removed:
        print(f"  - Borttagen fil: {k}")
    print("Granska källorna och uppdatera rules/se-2026.json vid behov; kör sedan med --update.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
