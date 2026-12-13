import json

from nexus.cli.application import main


def test_system_info_json_and_log(isolated_home, capsys):
    assert main(["system-info", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["home"] == str(isolated_home)
    assert "command=system-info" in (isolated_home / "nexus.log").read_text()


def test_no_command_is_usage_error():
    assert main([]) == 2


def test_bad_config_exit_code(isolated_home, capsys):
    isolated_home.mkdir()
    (isolated_home / "config.json").write_text("{")
    assert main(["system-info"]) == 3
    assert "error" in capsys.readouterr().err


def test_unusable_home(isolated_home):
    isolated_home.write_text("a file, not a directory")
    assert main(["system-info"]) != 0
