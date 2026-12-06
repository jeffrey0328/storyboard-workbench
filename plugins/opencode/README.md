# Storyboard Workbench plugin for OpenCode V2

This package contains the local MCP process and the `storyboard-workflow` skill.
It requires OpenCode V2, Python 3.10+, and a Storyboard Workbench backend that
supports the checked save and submit workflow.

1. Extract the ZIP into the OpenCode project, for example into `plugins/`.
   Keep the resulting `plugins/opencode-storyboard-workbench/` directory intact.
2. Add the following entry to that project's `opencode.jsonc` (merge it with any
   existing `plugins` entries):

   ```json
   {
     "plugins": ["./plugins/opencode-storyboard-workbench"]
   }
   ```

3. Set `SBW_SERVER` to the workbench root HTTPS address in the OpenCode server's
   environment (loopback HTTP is suitable for local verification). Set
   `SBW_TOKEN` or set `SBW_TOKEN_FILE` to the path of a private token file.
   The token-file fallback is `tools/sbw-token.txt` inside the extracted package.
   `SBW_PYTHON` optionally selects a Python executable when `python` is not on PATH.
   Do not put the token in the project configuration or the plugin ZIP.
4. Open that project's OpenCode location. Select the `storyboard-workflow` skill
   or ask the agent to create and submit a storyboard. All local media paths are
   relative to that location unless given as absolute paths inside it.

To uninstall, remove just this project's plugin entry and its extracted directory.
There are no global changes to undo.
