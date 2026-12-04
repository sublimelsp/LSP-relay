"""LSP client for the Relay compiler's built-in language server."""

from __future__ import annotations
from LSP.plugin import LspPlugin
from LSP.plugin import OnPreStartContext
from LSP.plugin import PluginStartError
from lsp_utils import NodeManager
from pathlib import Path
from sublime_lib import ResourcePath
from typing import Any
from typing import final
from typing import override
import os
import subprocess
import sublime

# The relay-compiler LSP exits with this error when stdin closes during the handshake, which only happens once it has
# found and loaded a valid config. Any other output means the config could not be found or loaded.
VALID_CONFIG_MARKER = "Relay LSP unexpectedly terminated: ProtocolError"


def log(message: str) -> None:
    print(f"[{__package__}] {message}")


def plugin_loaded() -> None:
    LspRelayPlugin.register()


def plugin_unloaded() -> None:
    LspRelayPlugin.unregister()


@final
class LspRelayPlugin(LspPlugin):
    """Sublime Text LSP client for Relay language server."""

    @classmethod
    @override
    def on_pre_start_async(cls, context: OnPreStartContext) -> None:
        """Install the server, then append the output level and config path to the command."""
        package_name = cls.plugin_storage_path.name
        NodeManager.on_pre_start_async(
            context,
            cls.plugin_storage_path,
            ResourcePath("Packages", package_name, "language-server"),
            Path("node_modules", "relay-compiler", "cli.js"),
            node_version_requirement=">=18",
        )
        settings = context.configuration.settings
        args = ["lsp"]
        output_level = settings.get("lspOutputLevel") or "quiet-with-errors"
        args.append(f"--output={output_level}")
        workspace_path = context.working_directory or ""
        config_path = cls._get_config_path(workspace_path, settings)
        if config_path is not None:
            args.append(config_path)
        context.configuration.command.extend(args)
        cls._validate_config(context, args)
        log(f"starting server in {context.working_directory} with {context.configuration.command}")

    @classmethod
    def _validate_config(cls, context: OnPreStartContext, args: list[str]) -> None:
        """Abort the start with the compiler's own error unless it finds a valid Relay config."""
        command = [context.variables["node_bin"], context.variables["server_path"]] + args
        env = os.environ.copy()
        env.update(context.configuration.env)
        try:
            result = subprocess.run(
                command,
                cwd=context.working_directory,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                timeout=60,
            )
        except subprocess.TimeoutExpired as e:
            raise PluginStartError("Relay config check timed out after 60s") from e
        output = result.stdout.decode("utf-8", "replace").strip()
        if VALID_CONFIG_MARKER not in output:
            log(f"Relay config check failed for {command}:\n{output}")
            raise PluginStartError("No valid Relay configuration found. See the console for the compiler's error.")

    @classmethod
    def _get_config_path(cls, workspace_path: str, settings: Any) -> str | None:
        """Resolve the config path from `pathToConfig`, falling back to the VS Code Relay setting if enabled."""
        path_to_config = settings.get("pathToConfig") or ""
        if path_to_config:
            if not os.path.isabs(path_to_config) and workspace_path:
                path_to_config = os.path.join(workspace_path, path_to_config)
            log(f"using config path {path_to_config}")
            return path_to_config
        if settings.get("useVSCodeRelaySettings") and workspace_path:
            vscode_path = cls._get_vscode_relay_path_to_config(workspace_path)
            if vscode_path:
                if not os.path.isabs(vscode_path):
                    vscode_path = os.path.join(workspace_path, vscode_path)
                log(f"using VS Code config path {vscode_path}")
                return vscode_path
        return None

    @classmethod
    def _get_vscode_relay_path_to_config(cls, workspace_path: str) -> str | None:
        """Load pathToConfig from .vscode/settings.json if it exists."""
        vscode_settings_path = os.path.join(workspace_path, ".vscode", "settings.json")
        if not os.path.isfile(vscode_settings_path):
            return None
        try:
            with open(vscode_settings_path, "r", encoding="utf-8") as f:
                content = f.read()
            # sublime.decode_value handles JSON with comments (JSONC)
            settings = sublime.decode_value(content)
            if not isinstance(settings, dict):
                return None
            if "relay.pathToConfig" in settings:
                return settings["relay.pathToConfig"]
            relay_settings = settings.get("relay")
            if isinstance(relay_settings, dict):
                return relay_settings.get("pathToConfig")
        except Exception as e:
            log(f"Failed to read VS Code settings: {e}")
        return None
