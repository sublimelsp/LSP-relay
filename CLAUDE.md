# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

LSP-relay is a Sublime Text plugin that provides an LSP client for the Relay Compiler's built-in language server. It enables IDE features (diagnostics, autocomplete, go-to-definition) for Relay projects in JavaScript/TypeScript files, specifically within `graphql` tagged template literals where Relay fragments, queries, mutations, and subscriptions are defined.

## Architecture

This is a Sublime Text package using the `lsp_utils` framework:

- **plugin.py** - Main plugin implementing `LspPlugin` from LSP (Python 3.14 plugin host, lsp_utils 4.x). Contains the `LspRelayPlugin` class that:
  - Installs the server and fills `${node_bin}`/`${server_path}` via `NodeManager.on_pre_start_async`
  - Resolves config paths including VS Code settings interop (`_get_config_path`, `_get_vscode_relay_path_to_config`)
  - Appends `lsp`, `--output=<lspOutputLevel>` and the config path to the command (`on_pre_start_async`)
  - Validates that a Relay config exists before starting, raising `PluginStartError` otherwise (`_validate_config`)

- **language-server/** - Contains `package.json` that declares `relay-compiler` as a dependency. The actual server binary comes from `node_modules/relay-compiler/cli.js`

- **LSP-relay.sublime-settings** - Default settings (pathToConfig, lspOutputLevel, useVSCodeRelaySettings)

- **sublime-package.json** - JSON schema definitions for settings validation in Sublime Text

## Key Implementation Details

The plugin starts `relay-compiler lsp` as the language server. Before starting, it validates that a valid Relay config exists by running the command in a subprocess with stdin closed: a valid config makes the compiler fail with `ProtocolError`, anything else is a config error and is printed to the console.

Sublime Text 4200+ has no Python 3.8 plugin host, so the package targets 3.14 (`.python-version`). The 3.14 `lsp_utils` has no `NpmClientHandler`.

Config path resolution order:
1. `pathToConfig` setting (resolved relative to workspace if not absolute)
2. If `useVSCodeRelaySettings` is enabled, reads from `.vscode/settings.json`
3. Falls back to Relay compiler's default config discovery

## Testing Locally

Install the package in Sublime Text's Packages folder (symlink or copy), then open a project with Relay configuration.

## Development Setup

This project uses [pixi](https://pixi.sh/) for Python environment management:

```bash
pixi install
```

If using [direnv](https://direnv.net/), the environment activates automatically via `.envrc`.

## Code Style

**Python formatting and linting (using pixi):**
```bash
pixi run format  # Auto-format with ruff
pixi run lint    # Check with flake8/pycodestyle
```
