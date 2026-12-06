"""Bundle the OpenCode V2 plugin with the repository's real MCP runtime."""

import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "opencode-storyboard-workbench"
PLUGIN = ROOT / "plugins" / "opencode"
PLUGIN_FILES = ("package.json", "index.js", "README.md", "skills/storyboard-workflow/SKILL.md")
TOOLS = ("tools/sbw_mcp.py", "tools/sbw.py")


def build(output):
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        for source, names in ((PLUGIN, PLUGIN_FILES), (ROOT, TOOLS)):
            for name in names:
                archive.write(source / name, f"{PACKAGE}/{name}")
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / ".stride" / "396" / "outputs" / f"{PACKAGE}.zip")
    print(build(parser.parse_args().out))
