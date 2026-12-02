"""A failed selector save must preserve a complete previous selection."""

import builtins
import io
import os
import stat
from pathlib import Path

import pytest

from llm.cli import selector
from llm.providers.resolver import _read_saved_llm_config

OLD_CONFIG = "LLM_PROVIDER=ollama\nLLM_MODEL=old-model\n"
NEW_CONFIG = "LLM_PROVIDER=ollama\nLLM_MODEL=new-model\n"


class InterruptedWriter:
    def __init__(self, stream):
        self.stream = stream

    def __getattr__(self, name):
        return getattr(self.stream, name)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.stream.close()

    def write(self, content):
        self.stream.write(content[:10])
        self.stream.flush()
        raise OSError("injected interrupted write")


@pytest.mark.parametrize("existing", [False, True])
def test_failed_write_preserves_config_and_process_environment(tmp_path, monkeypatch, capsys, existing):
    monkeypatch.chdir(tmp_path)
    config = tmp_path / ".llm.env"
    if existing:
        config.write_text(OLD_CONFIG, encoding="utf-8")
    monkeypatch.setenv("LLM_PROVIDER", "previous-provider")
    monkeypatch.setenv("LLM_MODEL", "previous-model")
    original_open = io.open

    def interrupted_open(file, mode="r", *args, **kwargs):
        stream = original_open(file, mode, *args, **kwargs)
        return InterruptedWriter(stream) if "w" in mode else stream

    monkeypatch.setattr(builtins, "open", interrupted_open)
    monkeypatch.setattr(io, "open", interrupted_open)
    with pytest.raises(OSError, match="interrupted write"):
        selector.save_config("ollama", "new-model", persist=True)
    if existing:
        assert config.read_text(encoding="utf-8") == OLD_CONFIG
    else:
        assert not config.exists()
    assert list(tmp_path.iterdir()) == ([config] if existing else [])
    assert os.environ["LLM_PROVIDER"] == "previous-provider"
    assert os.environ["LLM_MODEL"] == "previous-model"
    assert "Config saved" not in capsys.readouterr().out


def test_publication_failure_keeps_previous_config_and_cleans_temporary_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    config = tmp_path / ".llm.env"
    config.write_text(OLD_CONFIG, encoding="utf-8")

    def fail_replace(source, destination):
        assert config.read_text(encoding="utf-8") == OLD_CONFIG
        assert Path(source).read_text(encoding="utf-8") == NEW_CONFIG
        raise PermissionError("injected publication failure")

    monkeypatch.setattr(selector.os, "replace", fail_replace)
    with pytest.raises(PermissionError, match="publication failure"):
        selector.save_config("ollama", "new-model")
    assert config.read_text(encoding="utf-8") == OLD_CONFIG
    assert list(tmp_path.iterdir()) == [config]


def test_success_replaces_complete_config_and_preserves_mode(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    config = tmp_path / ".llm.env"
    config.write_text(OLD_CONFIG, encoding="utf-8")
    config.chmod(0o640)
    selector.save_config("ollama", "new-model")
    assert config.read_text(encoding="utf-8") == NEW_CONFIG
    if os.name != "nt":
        assert stat.S_IMODE(config.stat().st_mode) == 0o640
    assert list(tmp_path.iterdir()) == [config]


def test_symlinked_configuration_keeps_existing_target_semantics(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    target = tmp_path / "shared.env"
    target.write_text(OLD_CONFIG, encoding="utf-8")
    config = tmp_path / ".llm.env"
    config.symlink_to(target)
    selector.save_config("ollama", "new-model")
    assert config.is_symlink()
    assert target.read_text(encoding="utf-8") == NEW_CONFIG
    assert set(tmp_path.iterdir()) == {config, target}


def test_saved_unicode_model_is_read_as_utf8_independent_of_locale(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    selector.save_config("ollama", "模型-中文")
    original_read = Path.read_text

    def legacy_locale_read(path, *args, **kwargs):
        if not args and not kwargs.get("encoding"):
            kwargs["encoding"] = "ascii"
        return original_read(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", legacy_locale_read)
    assert _read_saved_llm_config() == {"LLM_PROVIDER": "ollama", "LLM_MODEL": "模型-中文"}
