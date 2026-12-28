"""Build a manual config-directory install and an independent HACS source tree."""

import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components" / "storage_assistant"
DIST = ROOT / "dist"
SOURCE = (
    ".github/workflows/validate.yml",
    ".gitignore",
    "LICENSE",
    "README.md",
    "docs/aliases.png",
    "docs/compartments.png",
    "docs/consumables.png",
    "docs/dashboard.png",
    "docs/catch-all.png",
    "docs/guide.md",
    "docs/inventory.png",
    "docs/quick-setup.png",
    "docs/labels.png",
    "docs/label-scan.png",
    "docs/household-scan.png",
    "docs/location-filter.png",
    "hacs.json",
    "pyproject.toml",
    "requirements-test.txt",
    "tests/test_labels.mjs",
    "tests/test_panel.mjs",
    "tools/package.py",
)


def build():
    # Marketplace installs only the component directory, so it needs its own copy.
    license_file = COMPONENT / "LICENSE"
    if license_file.read_text(encoding="utf-8") != (ROOT / "LICENSE").read_text(
        encoding="utf-8"
    ):
        raise ValueError("The component LICENSE must match the repository LICENSE.")
    manifest = json.loads((COMPONENT / "manifest.json").read_text())
    version = manifest["version"]
    files = sorted(
        p
        for p in COMPONENT.rglob("*")
        if p.is_file() and p.suffix in {".py", ".json", ".js", ".yaml", ".png"}
    )
    files.append(license_file)
    DIST.mkdir(exist_ok=True)
    for suffix in ("", "-source"):
        archive = DIST / f"storage-assistant-{version}{suffix}.zip"
        entries = files.copy()
        if suffix:
            entries.extend(ROOT / p for p in SOURCE)
            entries.extend(sorted((ROOT / "tests").glob("test_*.py")))
        with ZipFile(archive, "w", compression=ZIP_DEFLATED) as z:
            for path in entries:
                z.write(path, path.relative_to(ROOT).as_posix())
        with ZipFile(archive) as z:
            if z.testzip() is not None or len(z.namelist()) != len(entries):
                raise ValueError(f"Invalid archive {archive}")
            print(f"{archive.name} ({len(entries)} files)")


if __name__ == "__main__":
    build()
