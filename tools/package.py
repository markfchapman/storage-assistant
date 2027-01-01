"""Build the Marketplace asset, manual config-directory ZIP and source archive."""

import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components" / "storage_assistant"
DIST = ROOT / "dist"
SOURCE = (
    ".github/workflows/demos.yml",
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
    "docs/how-it-works.md",
    "docs/inventory.png",
    "docs/quick-setup.png",
    "docs/labels.png",
    "docs/label-scan.png",
    "docs/household-scan.png",
    "docs/location-filter.png",
    "docs/stock-history.png",
    "hacs.json",
    "pyproject.toml",
    "requirements-test.txt",
    "tests/test_labels.mjs",
    "tests/test_panel.mjs",
    "tools/adoption.py",
    "tools/package.py",
)


def _archive(archive, files, root):
    with ZipFile(archive, "w", compression=ZIP_DEFLATED) as z:
        for path in files:
            z.write(path, path.relative_to(root).as_posix())
    with ZipFile(archive) as z:
        if z.testzip() is not None or len(set(z.namelist())) != len(files):
            raise ValueError(f"Invalid archive {archive}")
    print(f"{archive.name} ({len(files)} files)")


def build(output=DIST):
    # Marketplace installs only the component directory, so it needs its own copy.
    license_file = COMPONENT / "LICENSE"
    if license_file.read_text(encoding="utf-8") != (ROOT / "LICENSE").read_text(
        encoding="utf-8"
    ):
        raise ValueError("The component LICENSE must match the repository LICENSE.")
    manifest = json.loads((COMPONENT / "manifest.json").read_text())
    version = manifest["version"]
    marketplace = json.loads((ROOT / "hacs.json").read_text())
    filename = f"{COMPONENT.name}.zip"
    if (
        marketplace.get("zip_release") is not True
        or marketplace.get("filename") != filename
    ):
        raise ValueError(f"hacs.json must select the release asset {filename}")
    files = sorted(
        p
        for p in COMPONENT.rglob("*")
        if p.is_file()
        and p.suffix in {".py", ".json", ".js", ".yaml", ".png"}
        and "__pycache__" not in p.parts
    )
    files.append(license_file)
    output.mkdir(exist_ok=True, parents=True)
    # Marketplace extracts directly into custom_components/storage_assistant.
    _archive(output / filename, files, COMPONENT)
    _archive(output / f"storage-assistant-{version}.zip", files, ROOT)
    source = files + [ROOT / p for p in SOURCE]
    source.extend(sorted((ROOT / "tests").glob("test_*.py")))
    source.extend(
        sorted(
            p
            for p in (ROOT / "docs/demos").iterdir()
            if p.is_file()
            and p.suffix in {".html", ".css", ".js", ".png", ".jpg", ".gif", ".vtt", ".sha256"}
        )
    )
    _archive(output / f"storage-assistant-{version}-source.zip", source, ROOT)


if __name__ == "__main__":
    build()
