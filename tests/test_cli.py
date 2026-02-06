"""Tests for CLI argument parsing (__main__)."""

import argparse
import sys
from io import StringIO
from pathlib import Path
from unittest.mock import patch

import pytest

from zirdeli.__main__ import VALID_STRESS_MODES, main
from zirdeli.constants import APP_NAME, VERSION


def test_valid_stress_modes() -> None:
    """Valid stress modes are defined."""
    assert "resource_aware" in VALID_STRESS_MODES
    assert "max_traffic" in VALID_STRESS_MODES
    assert "until_failure" in VALID_STRESS_MODES
    assert "ramp_up" in VALID_STRESS_MODES


def test_cli_version(capsys: pytest.CaptureFixture) -> None:
    """--version prints app name and version then exits."""
    with pytest.raises(SystemExit) as exc_info:
        with patch.object(sys, "argv", ["zirdeli", "--version"]):
            main()
    assert exc_info.value.code == 0
    out, _ = capsys.readouterr()
    assert APP_NAME in out
    assert VERSION in out


def test_cli_requires_url() -> None:
    """Missing URL raises (usage or SystemExit)."""
    with patch.object(sys, "argv", ["zirdeli"]):
        # Parser shows usage and exits with 2 when required url missing
        with pytest.raises(SystemExit):
            main()


def test_cli_accepts_url_and_flags() -> None:
    """Parser accepts url, --config, --skip-stress, --fresh, --stress-mode, --aggressive, --accept-responsibility."""
    from zirdeli.__main__ import main
    with patch.object(sys, "argv", [
        "zirdeli",
        "https://example.com",
        "--skip-stress",
        "--fresh",
        "--stress-mode", "max_traffic",
        "--config", "/tmp/cfg.yaml",
        "--accept-responsibility",
    ]):
        with patch("zirdeli.__main__.main_sync") as mock_sync:
            main()
            mock_sync.assert_called_once()
            call_kw = mock_sync.call_args[1]
            assert call_kw["skip_stress"] is True
            assert call_kw["fresh_crawl"] is True
            assert call_kw["stress_mode"] == "max_traffic"
            assert call_kw["config_path"] == Path("/tmp/cfg.yaml")
            assert call_kw["force"] is False


def test_cli_force_and_accept_responsibility() -> None:
    """--force and --accept-responsibility pass through to main_sync."""
    from zirdeli.__main__ import main
    with patch.object(sys, "argv", [
        "zirdeli",
        "https://example.com",
        "--force",
        "--accept-responsibility",
    ]):
        with patch("zirdeli.__main__.main_sync") as mock_sync:
            main()
            mock_sync.assert_called_once()
            call_kw = mock_sync.call_args[1]
            assert call_kw["force"] is True
