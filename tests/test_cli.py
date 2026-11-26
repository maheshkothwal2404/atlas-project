from atlas import __version__
from atlas.cli import main


def test_version():
    assert __version__ == "0.1.0"


def test_cli_runs(monkeypatch):
    monkeypatch.setattr("sys.argv", ["atlas", "--version"])

    try:
        main()
    except SystemExit as exc:
        assert exc.code == 0
