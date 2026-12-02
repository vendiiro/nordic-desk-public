import pytest

from nordic_desk.profile import Profile, resolve_profile


def test_default_profile_keeps_current_layout():
    p = resolve_profile(None)
    assert p.config_private("holdings.local.toml").as_posix() == "config/holdings.local.toml"
    assert p.data.as_posix() == "data" and p.out.as_posix() == "out"


def test_named_profile_uses_own_folder():
    p = resolve_profile("my-portfolio")
    assert p.config_private("holdings.local.toml").as_posix() == "profiles/my-portfolio/holdings.local.toml"
    assert p.data.as_posix() == "profiles/my-portfolio/data"
    assert p.out.as_posix() == "profiles/my-portfolio/out"


def test_env_variable_selects_profile(monkeypatch):
    monkeypatch.setenv("NORDIC_DESK_PROFILE", "env-one")
    assert resolve_profile(None).name == "env-one"


@pytest.mark.parametrize("bad", ["../x", "a/b", "", " ", "a\\b", ".hidden", "x" * 65])
def test_unsafe_names_rejected(bad):
    with pytest.raises(ValueError):
        resolve_profile(bad)
