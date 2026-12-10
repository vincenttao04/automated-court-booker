# Third-Party Libraries
import pytest

# Local Application Imports
from app.config_loader import load_config


@pytest.fixture
def in_tmp_dir(tmp_path, monkeypatch):
    # load_config reads config.json from the current directory
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_load_config_reads_local_file(in_tmp_dir):
    (in_tmp_dir / "config.json").write_text('{"schedule": {"monday": null}}')
    assert load_config() == {"schedule": {"monday": None}}


def test_load_config_missing_file(in_tmp_dir):
    with pytest.raises(RuntimeError, match="config.json not found"):
        load_config()


def test_load_config_invalid_json(in_tmp_dir):
    (in_tmp_dir / "config.json").write_text('{"schedule": ')
    with pytest.raises(RuntimeError, match="invalid JSON"):
        load_config()
