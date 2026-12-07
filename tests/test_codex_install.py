import json
import tempfile
import tomllib
import unittest
from pathlib import Path, PureWindowsPath
from unittest.mock import patch

import codex_install


class CodexInstallTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.codex_directory = Path(temporary.name) / "Codex 检验 Directory"
        self.codex_directory.mkdir()
        self.config = self.codex_directory / "config.toml"
        self.marketplace = self.codex_directory / "marketplaces" / codex_install.MARKETPLACE_NAME
        self.plugin_path = self.marketplace / "plugins" / codex_install.PLUGIN_NAME

    def install(self):
        return codex_install.install_codex(codex_directory=self.codex_directory)

    def test_installs_portable_stdio_plugin_and_preserves_existing_config(self):
        self.config.write_text(
            '# Settings comment\nmodel = "sample"\n\n'
            '[plugins."other@marketplace"]\nenabled = false\n\n'
            '[mcp_servers.other]\ncommand = "other"\n',
            encoding="utf-8",
        )
        command = PureWindowsPath(r"C:\Users\Example User\Fitness 下载\fitness-mcp.exe")
        with patch("codex_install._server_command", return_value=(command, [])):
            self.assertEqual(self.install(), self.config.resolve())
            original = self.config.read_text(encoding="utf-8")
            self.install()
        self.assertEqual(self.config.read_text(encoding="utf-8"), original)
        self.assertIn("# Settings comment", original)
        config = tomllib.loads(original)
        self.assertEqual(config["model"], "sample")
        self.assertFalse(config["plugins"]["other@marketplace"]["enabled"])
        self.assertEqual(config["mcp_servers"]["other"]["command"], "other")
        plugin_id = f"{codex_install.PLUGIN_NAME}@{codex_install.MARKETPLACE_NAME}"
        self.assertTrue(config["plugins"][plugin_id]["enabled"])
        self.assertEqual(
            config["marketplaces"][codex_install.MARKETPLACE_NAME],
            {"source_type": "local", "source": str(self.marketplace.resolve())},
        )
        catalog = json.loads((self.marketplace / ".agents/plugins/marketplace.json").read_text("utf-8"))
        self.assertEqual(catalog["name"], codex_install.MARKETPLACE_NAME)
        self.assertEqual((self.marketplace / catalog["plugins"][0]["source"]["path"]).resolve(), self.plugin_path.resolve())
        manifest = json.loads((self.plugin_path / "plugin.json").read_text("utf-8"))
        self.assertEqual(manifest["name"], codex_install.PLUGIN_NAME)
        server = json.loads((self.plugin_path / "mcp.json").read_text("utf-8"))
        self.assertEqual(
            server["mcpServers"][codex_install.PLUGIN_NAME],
            {"type": "stdio", "command": str(command), "args": []},
        )
        installed = (
            self.codex_directory / "plugins/cache" / codex_install.MARKETPLACE_NAME
            / codex_install.PLUGIN_NAME / codex_install.VERSION
        )
        for filename in ("plugin.json", "mcp.json"):
            self.assertEqual((installed / filename).read_bytes(), (self.plugin_path / filename).read_bytes())

    def test_invalid_config_leaves_plugin_unwritten(self):
        self.config.write_text("[broken", encoding="utf-8")
        with self.assertRaisesRegex(codex_install.InstallError, "config.toml could not be parsed"):
            self.install()
        self.assertEqual(self.config.read_text(encoding="utf-8"), "[broken")
        self.assertFalse(self.marketplace.exists())

    def test_atomic_config_write_detects_concurrent_edit(self):
        self.config.write_bytes(b"# Other edit\n")
        with self.assertRaisesRegex(codex_install.InstallError, "changed during installation"):
            codex_install._atomic_write(self.config, b"# Our edit\n", previous=b"")
        self.assertEqual(self.config.read_bytes(), b"# Other edit\n")
        self.assertEqual(list(self.codex_directory.iterdir()), [self.config])

    def test_uses_frozen_companion_and_requires_it_to_exist(self):
        executable = self.codex_directory / "Personal Fitness Connector"
        with patch.object(codex_install.sys, "executable", str(executable)), patch.object(
            codex_install.sys, "frozen", True, create=True
        ):
            with self.assertRaisesRegex(codex_install.InstallError, "connector executable with the desktop app"):
                codex_install._server_command()
            companion = executable.with_name("fitness-mcp.exe" if codex_install.os.name == "nt" else "fitness-mcp")
            companion.touch()
            self.assertEqual(codex_install._server_command(), (companion.resolve(), []))

    def test_macos_translocation_requires_stable_app_location(self):
        executable = self.codex_directory / "AppTranslocation" / "Personal Fitness Connector"
        with patch.object(codex_install.sys, "executable", str(executable)), patch.object(
            codex_install.sys, "frozen", True, create=True
        ), patch.object(codex_install.sys, "platform", "darwin"):
            with self.assertRaisesRegex(codex_install.InstallError, "Move the app to Applications"):
                codex_install._server_command()


if __name__ == "__main__":
    unittest.main()
