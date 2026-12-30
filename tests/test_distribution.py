"""Test release layouts and the public reporting data, without live network calls."""

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from xml.etree import ElementTree
from zipfile import ZipFile

import pytest
from awesomeversion import AwesomeVersion
from homeassistant.components.marketplace.repositories.base import RepositoryManifest
from homeassistant.components.marketplace.repositories.integration import (
    IntegrationRepository,
)
from homeassistant.const import __version__ as ha_version
from homeassistant.core import HomeAssistant

from custom_components.storage_assistant.const import DOMAIN, VERSION
from tools import adoption, package


def test_install_archives(tmp_path):
    package.build(tmp_path)
    with (
        ZipFile(tmp_path / f"{DOMAIN}.zip") as marketplace,
        ZipFile(tmp_path / f"storage-assistant-{VERSION}.zip") as manual,
    ):
        prefix = f"custom_components/{DOMAIN}/"
        assert {prefix + path for path in marketplace.namelist()} == set(
            manual.namelist()
        )
        assert {
            "__init__.py",
            "LICENSE",
            "manifest.json",
            "translations/en.json",
            "brand/icon.png",
            "panel.js",
        } <= set(marketplace.namelist())
        assert json.loads(marketplace.read("manifest.json"))["version"] == VERSION
        for path in marketplace.namelist():
            assert marketplace.read(path) == manual.read(prefix + path)
            assert marketplace.read(path) == (package.COMPONENT / path).read_bytes()


@pytest.fixture
def previous_install(tmp_path):
    package.build(tmp_path / "dist")
    settings = json.loads((package.ROOT / "hacs.json").read_bytes())
    manifest = json.loads((package.COMPONENT / "manifest.json").read_bytes())
    folder = tmp_path / "custom_components" / DOMAIN
    folder.mkdir(parents=True)
    (folder / "manifest.json").write_text(json.dumps({**manifest, "version": "0.21.0"}))
    (folder / "obsolete.py").touch()
    inventory = tmp_path / ".storage" / DOMAIN
    inventory.parent.mkdir()
    inventory.write_bytes(b'{"data":{"items":{"torch":{}}}}')
    return settings, manifest, folder, inventory


@pytest.mark.asyncio
async def test_marketplace_update(tmp_path, previous_install, monkeypatch):
    """Run HA's catalog resolver and ZIP extraction with local release data."""
    settings, manifest, folder, inventory = previous_install
    data = (tmp_path / "dist" / settings["filename"]).read_bytes()
    hass = HomeAssistant(str(tmp_path))
    repo_name = "markfchapman/storage-assistant"

    async def save_file(path, contents):
        return await hass.async_add_executor_job(Path(path).write_bytes, contents)

    manager = SimpleNamespace(
        hass=hass,
        version=AwesomeVersion(ha_version),
        core=SimpleNamespace(config_path=str(tmp_path)),
        repositories=SimpleNamespace(list_installed=[]),
        configuration=SimpleNamespace(plugin_path="www/community", theme_path="themes"),
        async_dispatch=Mock(),
        async_download_file=AsyncMock(return_value=data),
        async_save_file=save_file,
    )
    repo = IntegrationRepository(manager, repo_name)
    repo.data.domain = DOMAIN
    repo.data.installed = True
    repo.data.installed_version = "v0.21.0"
    monkeypatch.setattr(
        repo,
        "get_repository_manifest",
        AsyncMock(return_value=RepositoryManifest.from_dict(settings)),
    )
    monkeypatch.setattr(
        repo, "_async_download_integration_manifest", AsyncMock(return_value=manifest)
    )
    try:
        install = await repo._async_prepare_catalog_install(f"v{VERSION}", commit=False)
        await repo._async_write_catalog_version(f"v{VERSION}", install, commit=False)
        assert repo.validate.success, repo.validate.errors
        assert repo.data.installed_version == f"v{VERSION}"
        assert not (folder / "obsolete.py").exists()
        url = manager.async_download_file.await_args.args[0]
        assert url.path == f"{repo_name}/releases/download/v{VERSION}/{DOMAIN}.zip"
        assert (folder / "manifest.json").read_bytes() == (
            package.COMPONENT / "manifest.json"
        ).read_bytes()
        assert (folder / "translations/en.json").is_file()
        assert not (folder / "custom_components").exists()
        assert "torch" in json.loads(inventory.read_bytes())["data"]["items"]
    finally:
        await hass.async_stop(force=True)


def test_badges_and_version_counts(tmp_path):
    def release(tag, count, **extra):
        return {
            "tag_name": tag,
            "draft": False,
            "prerelease": False,
            "assets": [
                {"name": name, "state": "uploaded", "download_count": count}
                for name in (
                    "storage_assistant.zip",
                    "storage-assistant-1.zip",
                    "demo.mp4",
                )
            ],
            **extra,
        }

    pages = [
        [release("v3", 70, draft=True), release("v2", 8)],
        [release("v1", 10), release("v1-beta", 50, prerelease=True)],
    ]
    adoption.publish(pages, {"unrelated": {"total": 15}}, tmp_path)
    data = json.loads((tmp_path / "stats.json").read_bytes())
    assert data["marketplace_zip_downloads"] == 18
    assert data["downloads_by_release"] == {"v2": 8, "v1": 10}
    assert data["reported_installations"] is None
    assert "awaiting data" in ElementTree.parse(
        tmp_path / "installations.svg"
    ).findtext("{*}title")
    assert "18" in ElementTree.parse(tmp_path / "downloads.svg").findtext("{*}title")
    for total in [0, 4]:
        adoption.publish(
            pages, {DOMAIN: {"total": total, "versions": {"0.21.1": total}}}, tmp_path
        )
        result = json.loads((tmp_path / "stats.json").read_bytes())
        assert result["reported_installations"] == total
        assert result["installations_by_version"] == {"0.21.1": total}
        assert "awaiting data" not in (tmp_path / "installations.svg").read_text(
            encoding="utf-8"
        )
