import json
import sys

import pytest

from zakupy import ustawienia
from zakupy.ustawienia import AppConfig, load_config


@pytest.fixture
def config_file(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    monkeypatch.setattr(ustawienia, "CONFIG_FILE", path)
    return path


def write(path, data) -> None:
    path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")


@pytest.mark.parametrize(("platform", "expected_os"), [("darwin", "macos"), ("win32", "windows")])
def test_config_defaults_to_detected_os_and_chrome(config_file, monkeypatch, platform, expected_os):
    monkeypatch.setattr(sys, "platform", platform)
    assert load_config() == AppConfig(os_name=expected_os, browser="chrome")


@pytest.mark.parametrize(("platform", "expected_os"), [("darwin", "macos"), ("win32", "windows")])
def test_config_os_auto_uses_detected_os(config_file, monkeypatch, platform, expected_os):
    monkeypatch.setattr(sys, "platform", platform)
    write(config_file, {"os": "AUTO", "browser": "chrome"})
    assert load_config().os_name == expected_os


@pytest.mark.parametrize(("platform", "os_value"), [("darwin", "macos"), ("win32", "windows")])
def test_config_explicit_os_matching_platform(config_file, monkeypatch, platform, os_value):
    monkeypatch.setattr(sys, "platform", platform)
    write(config_file, {"os": os_value})
    assert load_config().os_name == os_value


def test_config_values_are_case_insensitive(config_file, monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    write(config_file, {"os": "Windows", "browser": "Chromium"})
    assert load_config() == AppConfig(os_name="windows", browser="chromium")


@pytest.mark.parametrize(
    "data",
    [
        {"os": "windows"},              # niezgodny z systemem (darwin)
        {"os": "linux"},
        {"browser": "firefox"},
        "{niepoprawny json",
        "[1, 2]",
    ],
)
def test_invalid_config_exits_with_message(config_file, monkeypatch, data):
    monkeypatch.setattr(sys, "platform", "darwin")
    write(config_file, data)
    with pytest.raises(SystemExit) as exc:
        load_config()
    assert isinstance(exc.value.code, str) and exc.value.code


@pytest.mark.parametrize("data", [{}, {"os": "auto"}, {"os": "macos"}])
def test_unsupported_platform_exits(config_file, monkeypatch, data):
    monkeypatch.setattr(sys, "platform", "linux")
    write(config_file, data)
    with pytest.raises(SystemExit):
        load_config()


def test_each_browser_has_its_own_profile_in_state_dir():
    chrome = AppConfig("macos", "chrome").profile_dir
    chromium = AppConfig("macos", "chromium").profile_dir
    assert chrome == ustawienia.PROFILE_DIR
    assert chromium != chrome
    assert chrome.parent == chromium.parent == ustawienia.STAN_DIR


def test_project_layout():
    base = ustawienia.BASE_DIR
    assert (base / "zamow.py").is_file()
    assert ustawienia.CONFIG_FILE == base / "config.json"
    assert ustawienia.LIST_FILE.parent == ustawienia.MAPPING_FILE.parent == base / "dane"
    assert ustawienia.REPORT_FILE.parent == base / "wyniki"
    assert ustawienia.SCREENSHOT_DIR.parent == base / "wyniki"
    assert ustawienia.CACHE_FILE.parent == base / ".stan"


def test_example_files_exist():
    base = ustawienia.BASE_DIR
    for name in ("config.example.json", ".env.example", "dane/lista.example.txt", "dane/produkty.example.json"):
        assert (base / name).is_file(), name
    json.loads((base / "dane/produkty.example.json").read_text(encoding="utf-8"))
    json.loads((base / "config.example.json").read_text(encoding="utf-8"))


def test_rel_shows_path_relative_to_project():
    assert ustawienia.rel(ustawienia.REPORT_FILE) == "wyniki/raport.txt"
