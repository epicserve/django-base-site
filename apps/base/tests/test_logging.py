"""The production JSON log formatter loads cleanly without deprecation warnings and formats log records as JSON."""

import json
import logging
import runpy
import sys

from django.conf import settings
from django.utils.module_loading import import_string

BASE_SETTINGS = settings.BASE_DIR / "config" / "settings" / "_base.py"


class TestProductionLoggingConfig:
    def test_json_formatter_loads_without_warnings_and_formats_json(self, monkeypatch):
        # Hide the dev-only readable_log_formatter so _base.py keeps its production JSON formatter class.
        monkeypatch.setitem(sys.modules, "readable_log_formatter", None)
        monkeypatch.setenv("READ_DOT_ENV_FILE", "off")
        monkeypatch.setenv("SECRET_KEY", "secret-key-for-testing-only")

        base = runpy.run_path(str(BASE_SETTINGS))
        formatter_config = base["LOGGING"]["formatters"]["default"]

        assert formatter_config["class"] == "pythonjsonlogger.json.JsonFormatter"

        # Pytest runs with filterwarnings = ["error"], so a deprecated import path fails here.
        formatter_class = import_string(formatter_config["class"])
        formatter = formatter_class(formatter_config["format"])

        record = logging.LogRecord(
            name="apps.base.tests",
            level=logging.WARNING,
            pathname=__file__,
            lineno=1,
            msg="hello %s",
            args=("world",),
            exc_info=None,
        )
        payload = json.loads(formatter.format(record))

        assert payload["message"] == "hello world"
        assert payload["levelname"] == "WARNING"
        assert payload["name"] == "apps.base.tests"
