# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

LSP-relay is a Sublime Text plugin that provides an LSP client for the Relay Compiler's built-in language server. It enables IDE features (diagnostics, autocomplete, go-to-definition) for Relay projects in JavaScript/TypeScript files, specifically within `graphql` tagged template literals where Relay fragments, queries, mutations, and subscriptions are defined.

## Architecture

This is a Sublime Text package using the `lsp_utils` framework:

- **plugin.py** - Main plugin implementing `LspPlugin` from LSP (Python 3.8 plugin host, lsp_utils 4.x). Contains the `LspRelayPlugin` class that:
  - Downloads relay-compiler's npm tarball (`RELAY_VERSION`) into an lsp_utils `InstallDirectory` without Node or npm, then fills `${relay_bin}` with the platform's native binary from it (`_install_relay`). relay publishes no GitHub release binaries. Renovate bumps `RELAY_VERSION` through the regex manager in `renovate.json`
  - Resolves config paths including VS Code settings interop (`_resolve_config_path`, `_get_vscode_relay_settings`)
  - Appends `lsp`, `--output=<lspOutputLevel>` and the config path to the command (`on_pre_start_async`)
  - Checks that watchman is on the server's PATH, raising `PluginStartError` otherwise (`_require_watchman`). The Relay LSP panics without it, and the package doesn't install it (see the README's Requirements)
  - Validates that a Relay config exists before starting, raising `PluginStartError` otherwise (`_validate_config`)

- **LSP-relay.sublime-settings** - Default settings (pathToConfig, lspOutputLevel, useVSCodeRelaySettings)

- **sublime-package.json** - JSON schema definitions for settings validation in Sublime Text

## Key Implementation Details

The plugin starts `relay-compiler lsp` as the language server. Before starting, it validates that a valid Relay config exists by running the command in a subprocess with stdin closed: a valid config makes the compiler fail with `ProtocolError`, anything else is a config error and is printed to the console.

The package targets the Python 3.8 plugin host (`.python-version`), because the repository's type check runs every package as 3.8. Sublime Text 4200+ has no 3.8 host and runs the package on 3.14, so the code must work on both: import `override` from `typing_extensions`, not `typing`. lsp_utils 4.x has no `NpmClientHandler`.

Config path resolution order:
1. `pathToConfig` setting (resolved relative to workspace if not absolute)
2. If `useVSCodeRelaySettings` is enabled, reads `relay.pathToConfig` and `relay.rootDirectory` from `.vscode/settings.json` (see the README)
3. Falls back to Relay compiler's default config discovery

## Development

Setup, local testing, formatting and linting are in the Development section of [README.md](README.md#development).
