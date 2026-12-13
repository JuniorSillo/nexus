import pytest

from nexus.core.configuration import load_configuration
from nexus.core.exceptions import ConfigurationError


def test_defaults_without_file(isolated_home):
    config = load_configuration()
    assert (config.home, config.log_level) == (isolated_home, "INFO")
    assert not isolated_home.exists()


def test_reads_log_level(isolated_home):
    isolated_home.mkdir()
    (isolated_home / "config.json").write_text('{"log_level": "DEBUG"}')
    assert load_configuration().log_level == "DEBUG"


@pytest.mark.parametrize("text", ["{", "[]", '{"x": 1}', '{"log_level": "LOUD"}'])
def test_rejects_bad_file(isolated_home, text):
    isolated_home.mkdir()
    (isolated_home / "config.json").write_text(text)
    with pytest.raises(ConfigurationError):
        load_configuration()
