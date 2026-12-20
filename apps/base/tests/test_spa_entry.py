"""The SPA's entry module is named in three places that have to agree."""

import json

from django.conf import settings

import pytest

from apps.base.templatetags.vite import _get_manifest
from apps.base.version import get_app_version

# The entry's path under frontend/, which is also its key in Vite's manifest.
SPA_ENTRY = "js/app.ts"


class TestSpaEntry:
    def test_vite_builds_the_entry(self):
        vite_config = (settings.BASE_DIR / "frontend" / "config" / "vite.config.mjs").read_text()
        assert f"app: resolve(import.meta.dirname, '../{SPA_ENTRY}')" in vite_config
        assert (settings.BASE_DIR / "frontend" / SPA_ENTRY).is_file()

    def test_spa_shell_loads_the_entry(self):
        template = (settings.BASE_DIR / "apps" / "base" / "templates" / "layouts" / "spa_shell.html").read_text()
        assert f"{{% vite_asset '{SPA_ENTRY}' %}}" in template


class TestAppVersion:
    """`/api/version/` reports the entry's hashed filename, which the SPA polls to offer a reload after a deploy."""

    @pytest.fixture(autouse=True)
    def _manifest(self, settings, tmp_path):
        manifest = tmp_path / "manifest.json"
        manifest.write_text(json.dumps({SPA_ENTRY: {"file": "app-abc123.js", "isEntry": True, "src": SPA_ENTRY}}))
        settings.VITE_DEV_MODE = False
        settings.VITE_MANIFEST_FILE = manifest
        _get_manifest.cache_clear()
        yield
        _get_manifest.cache_clear()

    def test_reads_the_entry_from_the_manifest(self):
        assert get_app_version() == "app-abc123.js"

    def test_every_api_response_names_the_build(self, client, subtests):
        # The SPA reads the header from any API call, so a failed one counts too.
        for path, status in (("/api/version/", 200), ("/api/notifications/", 401)):
            with subtests.test(path=path):
                response = client.get(path)
                assert response.status_code == status
                assert response["X-App-Version"] == "app-abc123.js"

    def test_other_responses_leave_it_out(self, client):
        response = client.get("/-/alive/")
        assert response.status_code == 200
        assert "X-App-Version" not in response
