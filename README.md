# LSP-relay

[Relay](https://relay.dev/) language server support for Sublime Text's LSP plugin.

Provides an LSP client for the [Relay Compiler](https://relay.dev/docs/guides/compiler/)'s built-in language server, enabling diagnostics, autocomplete, go-to-definition, and other IDE features for Relay projects in JavaScript and TypeScript files.

## Installation

* Install [watchman](https://facebook.github.io/watchman/docs/install) (see [Requirements](#requirements)).
* Install [LSP](https://packagecontrol.io/packages/LSP) and `LSP-relay` from Package Control.
* Restart Sublime.

## Requirements

LSP-relay downloads the Relay compiler itself, so it doesn't need Node.js. The exception is a JavaScript config such as `relay.config.js`: Relay runs `node` to read it, so `node` must be on the `PATH` Sublime Text sees.

The Relay language server needs [watchman](https://facebook.github.io/watchman/) to find and track your project's files, and crashes on startup without it. LSP-relay doesn't install it, so install it yourself, for example:

* macOS: `brew install watchman`
* Linux and Windows: see the [watchman installation docs](https://facebook.github.io/watchman/docs/install)

watchman must be on the `PATH` Sublime Text sees. If it isn't, LSP-relay doesn't start and the console (`View > Show Console`) prints the `PATH` it searched. When Sublime is started from the Dock or a desktop launcher, that `PATH` can differ from your shell's. In that case, add watchman's folder in the server's `env` setting:

```json
{
  "env": {
    "PATH": "/path/to/watchman/bin"
  }
}
```

LSP prepends this to the system `PATH`.

## Applicable Selectors

This language server operates on JavaScript and TypeScript files (`source.js`, `source.jsx`, `source.ts`, `source.tsx`). It provides IDE features within `graphql` tagged template literals where Relay fragments, queries, mutations, and subscriptions are defined.

Go-to-definition, references and rename are sent to only one server per request. The `priority_selector` is `source.graphql`, so Relay handles them inside `graphql` templates and LSP-typescript everywhere else. This needs a syntax that scopes the template body as `source.graphql` (for example a JS Custom syntax with a `graphql` custom template tag). With a syntax that doesn't, LSP-typescript answers those requests inside the templates too.

## Configuration

### Relay configuration

The Relay language server requires a Relay configuration in your project. 

Refer to the [Relay Compiler Configuration](https://relay.dev/docs/guides/compiler/) documentation for details.

### Plugin settings

Open the settings file using the command palette with `Preferences: LSP-relay Settings` or from the Sublime menu (`Preferences > Package Settings > LSP > Servers > LSP-relay`).

Available settings (inside the `settings` object):

| Setting | Description | Default |
|---------|-------------|---------|
| `settings.pathToConfig` | Path to a relay config file, absolute or relative to project root. If not specified, the compiler searches for config in `package.json` or `relay.config.*` files. | `""` |
| `settings.lspOutputLevel` | LSP output verbosity level. Options: `debug`, `quiet`, `quiet-with-errors`, `verbose` | `"quiet-with-errors"` |
| `settings.useVSCodeRelaySettings` | When enabled and `pathToConfig` is not set, reads `relay.pathToConfig` and `relay.rootDirectory` from `.vscode/settings.json`, as the VS Code Relay extension does. | `false` |

### Project-specific settings

You can override settings per-project in your `.sublime-project` file:

```json
{
  "folders": [
    { "path": "." }
  ],
  "settings": {
    "LSP": {
      "LSP-relay": {
        "settings": {
          "pathToConfig": "/path/to/your/relay.config.js",
          "lspOutputLevel": "debug"
        }
      }
    }
  }
}
```

Project settings take precedence over global settings.

### VS Code settings interoperability

For teams where some developers use VS Code with the [Relay extension](https://marketplace.visualstudio.com/items?itemName=meta.relay), you can enable `useVSCodeRelaySettings` to automatically read the relay config path from `.vscode/settings.json`:

```json
{
  "settings": {
    "useVSCodeRelaySettings": true
  }
}
```

When enabled and `pathToConfig` is not set, LSP-relay reads `relay.pathToConfig` and `relay.rootDirectory` from your project's `.vscode/settings.json`. As in the VS Code extension, the server starts in `rootDirectory` and `pathToConfig` is relative to it:

```json
{
  "relay.pathToConfig": "./relay.config.js"
}
```

This allows sharing relay configuration across both editors without duplicating settings.

## Development

### Setup

This project uses [pixi](https://pixi.sh/) for Python environment management. To set up the development environment:

```bash
pixi install
```

If you use [direnv](https://direnv.net/), the environment will be activated automatically when you enter the project directory.

### Testing locally

Symlink or copy the package into Sublime Text's `Packages` folder, then open a project with a Relay configuration.

### Formatting and Linting

```bash
pixi run format  # Auto-format with ruff
pixi run lint    # Check with ruff
```
