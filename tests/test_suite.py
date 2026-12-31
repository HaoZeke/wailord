"""wailord uses rgpkgs suite APIs (no local pin/config reimplementation)."""

from __future__ import annotations

import numpy as np

from wailord.suite import energy_to_kcal, load_suite_pins


def test_energy_to_kcal_uses_chemparseplot():
    kcal = float(np.asarray(energy_to_kcal(1.0)).reshape(-1)[0])
    assert 20.0 < kcal < 25.0


def test_load_suite_pins_dict():
    pins = load_suite_pins()
    assert isinstance(pins, dict)


def test_load_suite_pins_environment_wins_over_config(tmp_path, monkeypatch):
    """Environment pins win over project pins on the installed hub."""
    (tmp_path / "rgpkgs.toml").write_text(
        '[pins.packages]\nnumpy = "1.26.4"\nscipy = "1.11.4"\n',
        encoding="utf-8",
    )
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    for name in (
        "RGPKGS_CONFIG",
        "RGPYCRUMBS_CONFIG",
        "RGPYCRUMBS_LOCK_PINS",
        "RGPYCRUMBS_SBOM_PINS",
        "RGPKGS_LOCK",
        "RGPYCRUMBS_LOCK",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("RGPKGS_LOCK_PINS", '{"numpy": "2.0.0"}')
    monkeypatch.chdir(tmp_path)
    assert load_suite_pins() == {
        "numpy": "2.0.0",
        "scipy": "1.11.4",
    }


def test_suite_module_does_not_define_private_config_loader():
    import wailord.suite as s
    # bridge only — loaders come from hub
    assert not hasattr(s, "user_config_path") or "rgpycrumbs" in str(
        getattr(s.load_suite_config, "__module__", "")
    )
    assert s.load_suite_config.__module__.startswith("wailord")
    # implementation imports hub
    import inspect
    src = inspect.getsource(s.load_suite_config)
    assert "rgpycrumbs" in src
