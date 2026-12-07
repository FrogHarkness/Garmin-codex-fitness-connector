"""Register the desktop connector as a user-local Codex plugin."""

from __future__ import annotations

import json
import os
import sys
import tempfile
from collections.abc import MutableMapping
from pathlib import Path

import tomlkit
from tomlkit.exceptions import TOMLKitError
from tomlkit.items import InlineTable

PLUGIN_NAME = "personal-fitness-connector"
MARKETPLACE_NAME = "personal-fitness-local"
DISPLAY_NAME = "Personal Fitness Connector"
DESCRIPTION = "Read personal Garmin data and imported Strava activities."
VERSION = "0.1.0"
SCHEMA_ROOT = "https://agent-plugins.org/schemas/1.0.0/"


class InstallError(ValueError):
    """An installation error safe to display in the desktop app."""


def _server_command() -> tuple[Path, list[str]]:
    executable = Path(sys.executable).resolve()
    if getattr(sys, "frozen", False):
        if sys.platform == "darwin" and "AppTranslocation" in executable.parts:
            raise InstallError("Move the app to Applications, reopen it, and install the connector again.")
        command = executable.with_name("fitness-mcp.exe" if os.name == "nt" else "fitness-mcp")
        if not command.is_file():
            raise InstallError("Keep the connector executable with the desktop app and try again.")
        return command, []
    server = Path(__file__).resolve().with_name("mcp_server.py")
    if not server.is_file():
        raise InstallError("Keep the connector source files together and try again.")
    return executable, [str(server)]


def _atomic_write(path: Path, content: bytes, *, previous: bytes | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as opened:
        temporary = Path(opened.name)
        try:
            opened.write(content)
            opened.close()
            if previous is not None:
                current = path.read_bytes() if path.exists() else b""
                if current != previous:
                    raise InstallError("Codex settings changed during installation. Try again.")
            os.replace(temporary, path)
        finally:
            # An open NamedTemporaryFile cannot be removed on Windows.
            opened.close()
            temporary.unlink(missing_ok=True)


def _write_json(path: Path, document: dict) -> None:
    _atomic_write(path, (json.dumps(document, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))


def _table(parent: MutableMapping, name: str) -> MutableMapping:
    if name not in parent:
        parent[name] = tomlkit.inline_table() if isinstance(parent, InlineTable) else tomlkit.table()
    child = parent[name]
    if not isinstance(child, MutableMapping):
        raise InstallError("Codex settings have an unexpected format. Review config.toml and try again.")
    return child


def install_codex(*, codex_directory: Path | None = None) -> Path:
    """Install and enable this connector in a local Codex marketplace."""
    command, args = _server_command()
    if codex_directory is None:
        configured = os.getenv("CODEX_HOME")
        codex_directory = Path(configured).expanduser() if configured else Path.home() / ".codex"
    codex_directory = codex_directory.resolve()
    config = (codex_directory / "config.toml").resolve()
    marketplace = codex_directory / "marketplaces" / MARKETPLACE_NAME
    source = marketplace / "plugins" / PLUGIN_NAME
    installed = codex_directory / "plugins" / "cache" / MARKETPLACE_NAME / PLUGIN_NAME / VERSION
    try:
        previous = config.read_bytes() if config.exists() else b""
        document = tomlkit.parse(previous.decode("utf-8"))
        registration = _table(_table(document, "marketplaces"), MARKETPLACE_NAME)
        registration["source_type"] = "local"
        registration["source"] = str(marketplace)
        plugin = _table(_table(document, "plugins"), f"{PLUGIN_NAME}@{MARKETPLACE_NAME}")
        plugin["enabled"] = True
        encoded = tomlkit.dumps(document).encode("utf-8")
    except (TOMLKitError, UnicodeError):
        raise InstallError("Codex config.toml could not be parsed. Review the settings and try again.") from None
    except OSError:
        raise InstallError("Could not read your local Codex settings.") from None

    manifest = {
        "$schema": SCHEMA_ROOT + "plugin.schema.json",
        "name": PLUGIN_NAME,
        "version": VERSION,
        "description": DESCRIPTION,
        "extensions": {"com.openai": {"interface": {"displayName": DISPLAY_NAME}}},
    }
    server = {
        "$schema": SCHEMA_ROOT + "mcp.schema.json",
        "mcpServers": {
            PLUGIN_NAME: {"type": "stdio", "command": str(command), "args": args},
        },
    }
    catalog = {
        "name": MARKETPLACE_NAME,
        "interface": {"displayName": "Personal Fitness"},
        "plugins": [
            {
                "name": PLUGIN_NAME,
                "source": {"source": "local", "path": f"./plugins/{PLUGIN_NAME}"},
                "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
                "category": "Productivity",
            },
        ],
    }
    try:
        # Codex runs the installed copy. Populate it with the generated source
        # so this also installs on systems without a Codex CLI on PATH.
        for plugin_root in (source, installed):
            _write_json(plugin_root / "mcp.json", server)
            _write_json(plugin_root / "plugin.json", manifest)
        _write_json(marketplace / ".agents" / "plugins" / "marketplace.json", catalog)
        if encoded != previous:
            _atomic_write(config, encoded, previous=previous)
    except OSError:
        raise InstallError("Could not write the local Codex plugin. Close Codex and try again.") from None
    return config
