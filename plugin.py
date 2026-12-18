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
from typing_extensions import override
import os
import shutil
import sublime
import subprocess
import sys

WATCHMAN_INSTALL_URL = "https://facebook.github.io/watchman/docs/install"

# relay prints this prefix when the LSP itself fails, here because stdin closes during the handshake. The LSP only
# starts once a config is found and loaded, so any other output is a config error. What follows the prefix is an error
# from relay's LSP library, which relay doesn't control, so only the prefix is matched.
VALID_CONFIG_MARKER = "Relay LSP unexpectedly terminated"

# The native binary inside the relay-compiler npm package for each (sublime.platform(), sublime.arch()), as its
# index.js picks it. Running it directly instead of through cli.js means there is no node process in between, which
# would leave relay running when only node is killed.
RELAY_BINARIES = {
    ("osx", "x64"): Path("macos-x64", "relay"),
    ("osx", "arm64"): Path("macos-arm64", "relay"),
    ("linux", "x64"): Path("linux-x64", "relay"),
    ("linux", "arm64"): Path("linux-arm64", "relay"),
    ("windows", "x64"): Path("win-x64", "relay.exe"),
}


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
        # Node is only needed to install relay-compiler with npm. The server runs relay's native binary.
        NodeManager.on_pre_start_async(
            context,
            cls.plugin_storage_path,
            ResourcePath("Packages", package_name, "language-server"),
            Path("node_modules", "relay-compiler", "cli.js"),
            node_version_requirement=">=18",
        )
        context.variables["relay_bin"] = str(cls._get_relay_binary(Path(context.variables["server_path"]).parent))
        settings = context.configuration.settings
        path = settings.get("pathToConfig")
        if not path and settings.get("useVSCodeRelaySettings") and context.working_directory:
            vscode = cls._get_vscode_relay_settings(context.working_directory)
            if root_directory := vscode.get("rootDirectory"):
                # As in the VS Code extension, the server starts in rootDirectory and pathToConfig is relative to it.
                context.working_directory = os.path.join(context.working_directory, os.path.expanduser(root_directory))
            path = vscode.get("pathToConfig")
        config_args = []
        if path:
            # Passed as a variable so the path is substituted once and a `$` in it isn't expanded.
            context.variables["relay_config_path"] = cls._resolve_config_path(path, context.working_directory)
            config_args.append("${relay_config_path}")
        env = cls._get_server_env(context)
        cls._require_watchman(env)
        # At "quiet" the compiler prints nothing, so the check always uses an output level that reports the error.
        cls._validate_config(
            context, env, context.configuration.command + ["lsp", "--output=quiet-with-errors"] + config_args
        )
        output_level = settings.get("lspOutputLevel") or "quiet-with-errors"
        context.configuration.command.extend(["lsp", f"--output={output_level}"] + config_args)
        command = sublime.expand_variables(context.configuration.command, context.variables)
        log(f"starting server in {context.working_directory} with {command}")

    @classmethod
    def _get_relay_binary(cls, package_dir: Path) -> Path:
        """Return relay's native binary for this platform from the installed relay-compiler package."""
        platform, arch = sublime.platform(), sublime.arch()
        relative = RELAY_BINARIES.get((platform, arch))
        if relative is None:
            raise PluginStartError(f"relay-compiler has no binary for {platform} ({arch})")
        binary = package_dir / relative
        if not binary.is_file():
            raise PluginStartError(f"relay-compiler binary not found at {binary}")
        return binary

    @classmethod
    def _get_server_env(cls, context: OnPreStartContext) -> dict[str, str]:
        """Build the environment the server will get, merged the same way as LSP's launcher does it."""
        env = os.environ.copy()
        for key, value in context.configuration.env.items():
            value = sublime.expand_variables(value, context.variables)
            # The configured PATH goes in front of the system PATH.
            env[key] = value + os.pathsep + env.get("PATH", "") if key == "PATH" else value
        return env

    @classmethod
    def _require_watchman(cls, env: dict[str, str]) -> None:
        """Abort the start if watchman is missing: the Relay language server panics without it."""
        if shutil.which("watchman", path=env.get("PATH")):
            return
        log(
            "watchman was not found, and the Relay language server cannot run without it. Install it "
            f"(see {WATCHMAN_INSTALL_URL}) and make sure it is on Sublime Text's PATH. "
            f"PATH searched: {env.get('PATH', '')}"
        )
        raise PluginStartError("watchman not found. The Relay language server needs it. See the console.")

    @classmethod
    def _validate_config(cls, context: OnPreStartContext, env: dict[str, str], command: list[str]) -> None:
        """Abort the start with the compiler's own error unless it finds a valid Relay config."""
        # Expanded the same way as LSP's launcher does it.
        command = [os.path.expanduser(arg) for arg in sublime.expand_variables(command, context.variables)]
        # LSP's launcher falls back to Sublime's working directory when the configured one doesn't exist.
        cwd = (
            context.working_directory
            if context.working_directory and os.path.isdir(context.working_directory)
            else None
        )
        try:
            result = subprocess.run(
                command,
                cwd=cwd,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                encoding="utf-8",
                errors="replace",
                timeout=60,
                # Keep Windows from flashing a console window, as LSP's own launcher does.
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
            )
        except subprocess.TimeoutExpired as e:
            raise PluginStartError("Relay config check timed out after 60s") from e
        if VALID_CONFIG_MARKER not in result.stdout:
            log(f"Relay config check failed for {command}:\n{result.stdout.strip()}")
            raise PluginStartError("No valid Relay configuration found. See the console for the compiler's error.")

    @classmethod
    def _resolve_config_path(cls, path: str, base: str | None) -> str:
        """Resolve a config path, which is relative to the project folder unless it is absolute."""
        path = os.path.expanduser(path)
        if os.path.isabs(path):
            return path
        if not base:
            log(f"pathToConfig {path!r} is relative to the project folder, but no folder is open.")
            raise PluginStartError("Relative pathToConfig needs an open folder. See the console.")
        return os.path.join(base, path)

    @classmethod
    def _get_vscode_relay_settings(cls, workspace_path: str) -> dict[str, Any]:
        """Load `rootDirectory` and `pathToConfig` of the Relay extension from .vscode/settings.json if it exists."""
        try:
            # sublime.decode_value handles JSON with comments (JSONC)
            settings = sublime.decode_value(
                Path(workspace_path, ".vscode", "settings.json").read_text(encoding="utf-8")
            )
            if not isinstance(settings, dict):
                return {}
            nested = settings.get("relay") or {}
            return {key: settings.get(f"relay.{key}") or nested.get(key) for key in ("rootDirectory", "pathToConfig")}
        except FileNotFoundError:
            return {}
        except Exception as e:
            log(f"Failed to read VS Code settings: {e}")
            return {}
