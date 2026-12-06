import { Plugin, Skill } from "@opencode/plugin"
import { readFile } from "node:fs/promises"
import { fileURLToPath } from "node:url"

const skillFile = new URL("./skills/storyboard-workflow/SKILL.md", import.meta.url)
const runtime = fileURLToPath(new URL("./tools/sbw_mcp.py", import.meta.url))

export default Plugin.define({
  id: "storyboard-workbench",
  async setup(ctx) {
    const markdown = await readFile(skillFile, "utf8")
    const [, description, content] = markdown.match(
      /^---\r?\nname: storyboard-workflow\r?\ndescription: ([^\r\n]+)\r?\n---\r?\n([\s\S]*)$/,
    )
    await ctx.skill.transform((editor) => {
      editor.add({
        id: Skill.ID.make("storyboard-workflow"),
        name: Skill.Name.make("storyboard-workflow"),
        description,
        path: Skill.Info.fields.path.make(fileURLToPath(skillFile)),
        content,
      })
    })
    await ctx.mcp.transform((editor) => {
      editor.set("storyboard", {
        type: "local",
        protocol: "legacy",
        command: [process.env.SBW_PYTHON || "python", runtime],
        cwd: ctx.location.directory,
      })
    })
  },
})
