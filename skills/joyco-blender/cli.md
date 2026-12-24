# Blender from the terminal

Every JOYCO Blender add-on action has a tested command that runs Blender in the
background. Prefer these over custom Python for saved files, batch work and CI.
Use Blender MCP for the open artist session, unsaved edits and anything interactive.

## Get the commands

They ship in the [scripts repository](https://github.com/joyco-studio/scripts/tree/main/blender),
not in the installed extensions or the npm CLI. The repository is private. Without
access, use the installed add-on's API and report that the commands were unavailable.
Reuse an existing checkout or
clone one into scratch, and keep its `blender/` directory whole. The commands use
the checkout's add-on code, so confirm its versions suit the project and
record its commit with the results.

```sh
export BLENDER="/path/to/the/project's/Blender"
cd "$SCRIPTS_REPO/blender"
```

Set `BLENDER` explicitly. Otherwise the launcher picks one it finds, and saving
with another version can change the file.

## Discover before running

Always read the live help for the checkout in use. Never guess flags or copy
them from memory. Help needs no scene and changes nothing.

```sh
./texture-sets/texture-sets --help        # subcommands
./texture-sets/texture-sets bake --help   # options for one subcommand
```

| Command | Use for |
|---|---|
| `compare-merge/blend-diff` | Differences between two saved files, optionally with a base |
| `compare-merge/blend-merge` | Review, pick and apply changes from another file |
| `compare-merge/blend-sync` | Storage key check, status, pull and push |
| `texture-sets/texture-sets` | Color codes, texture sets, bakes, validation and exports |
| `texel-coverage/texel` | Camera-based texel density, culling, bakes and GLB export |
| `bezier-exporter/bezier-export` | Curve points and handles as JSON |

- The scene is always the first argument, as in `COMMAND scene.blend ...`,
  even where a usage line omits it.
- `blend-merge` and `bezier-export` have no subcommands. `texel` lists all its
  commands and options in one help page and can run several in order.
- `texture-sets scene.blend guide` prints the same guide as `ts.agent_guide()`.
- For workflows and limits, read `CLI.md` in that directory.

## Read results

Results go to stdout and Blender logs to stderr. Output is JSON, but
`blend-diff` and `texel` need `--json`. Always check the exit code. 0 is success
and 1 is a failure. 2 depends on the command.

| Command | Exit 2 means |
|---|---|
| `blend-diff` | The files differ |
| `texture-sets validate` | Setup issues were found |
| `texel` | A check failed, such as `verify` or `status --check` |
| `blend-sync` | A push warning, or no usable bucket for `check-key` |

## Protect the source

- Commands read the saved file. Unsaved edits in an open session are invisible.
  Never use `--save` on a file that is open in Blender.
- Prefer a new output file with `--save-as` or `--out`. Reserve `--save` for an
  authorized in-place change.
- For merges, review first, then pass the `review` hash to `--expect` when
  saving so a changed comparison is rejected.
- `--allow-scripts` runs every selected internal Text with your file and network
  access. Review each one first with `texture-sets scene.blend script NAME`.
- **`blend-sync push --save` publishes.** It needs explicit authorization for the
  target. Take `JOYCO_API_KEY` from the environment and never print it.
- The [managed checks](./release.md#inspect-managed-sources-before-editing-or-publishing)
  still apply. A command that succeeds does not replace them.
