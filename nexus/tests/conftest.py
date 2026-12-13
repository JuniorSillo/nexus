import logging

import pytest


@pytest.fixture(autouse=True)
def isolated_home(tmp_path, monkeypatch):
    home = tmp_path / "home"
    monkeypatch.setenv("NEXUS_HOME", str(home))
    yield home
    for handler in list(logging.getLogger("nexus").handlers):
        logging.getLogger("nexus").removeHandler(handler)
        handler.close()
