"""Render the local Codex project template. Existing files are never replaced."""
from __future__ import annotations

import argparse
import os
import re
import stat
import sys
from datetime import date
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[1] / "assets" / "project"
COMMON = ("AGENTS.md",)
STANDARD = (
    "README.md", "docs/BRIEF.md", "docs/PRD.md", "docs/DESIGN.md",
    "docs/ARCHITECTURE.md", "docs/ROADMAP.md", "docs/ACCEPTANCE.md",
    "progress/STATUS.md", "progress/PENDING.md", "progress/CHANGELOG.md",
)
EXTRA = ("docs/INTEGRATIONS.md", "docs/RELEASE.md")
MODES = {"lite": "轻量", "standard": "标准", "full": "复杂"}
TOKEN = re.compile(r"\{\{([a-z]+)\}\}")


def guard(path: Path, *, directory: bool) -> bool:
    """Inspect each existing path element, including junctions and dangling links."""
    for item in (*reversed(path.parents), path):
        try:
            info = item.lstat()
        except FileNotFoundError:
            return False
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ValueError(f"路径含链接或重解析点，请直接指定可信的真实目录 {item}")
        if directory or item != path:
            if not stat.S_ISDIR(info.st_mode):
                raise ValueError(f"目录位置已有其他文件 {item}")
        elif not stat.S_ISREG(info.st_mode):
            raise ValueError(f"文件位置已有其他类型的对象 {item}")
    return True


def scaffold(args: argparse.Namespace) -> None:
    if not args.target.strip():
        raise ValueError("请提供项目目录")
    root = Path(os.path.abspath(os.path.expanduser(args.target)))
    if root.parent == root or root == Path.home() or root == Path.home() / ".codex":
        raise ValueError("请指定具体项目文件夹")
    guard(root, directory=True)
    name = (args.name or root.name).strip() or root.name
    goal = args.goal.strip() or "尚未指定，先确认目标用户和第一条可验收流程。"
    if any(len(s.splitlines()) > 1 or "\x00" in s for s in (name, goal)):
        raise ValueError("名称和目标均应为单行文本")
    values = {"project": name, "goal": goal, "mode": MODES[args.mode],
              "date": date.today().isoformat()}
    files = COMMON + (("PLAN.md",) if args.mode == "lite" else STANDARD)
    if args.mode == "full":
        files += EXTRA
    dirs = [] if args.mode == "lite" else [
        "docs/specs", "docs/tickets", "docs/references", "docs/decisions"
    ]
    if args.code_dirs:
        dirs.extend(["src", "tests", "scripts"])
    missing_dirs = [root / d for d in dirs if not guard(root / d, directory=True)]
    planned = {}
    skipped = []
    # Render and preflight the entire selection before creating the first path.
    for rel in files:
        dst = root / rel
        if guard(dst, directory=False):
            skipped.append(rel)
            continue
        template = (ASSETS / rel).read_text(encoding="utf-8")
        planned[dst] = TOKEN.sub(lambda m: values[m[1]], template)
    print(f"{'预览' if args.dry_run else '初始化'} | {root} | {values['mode']}")
    for rel in skipped:
        print("保留", rel)
    for folder in missing_dirs:
        if not args.dry_run:
            guard(folder, directory=True)
            folder.mkdir(parents=True, exist_ok=True)
        print("目录", folder.relative_to(root).as_posix())
    for dst, rendered in planned.items():
        if not args.dry_run:
            guard(dst.parent, directory=True)
            dst.parent.mkdir(parents=True, exist_ok=True)
            guard(dst.parent, directory=True)
            with dst.open("x", encoding="utf-8", newline="\n") as out:
                out.write(rendered)
        print("将创建" if args.dry_run else "已创建", dst.relative_to(root).as_posix())
    print(f"新文件 {len(planned)} | 保留 {len(skipped)} | 新增目录项 {len(missing_dirs)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True, help="项目根目录，可为尚未创建的路径")
    parser.add_argument("--name", help="项目显示名，默认取目录名")
    parser.add_argument("--goal", default="", help="一行项目目标")
    parser.add_argument("--mode", choices=MODES, default="standard")
    parser.add_argument("--dry-run", action="store_true", help="仅预览，不写文件")
    parser.add_argument("--code-dirs", action="store_true", help="可选创建 src、tests、scripts")
    try:
        scaffold(parser.parse_args())
    except (ValueError, OSError, KeyError) as exc:
        print(f"初始化未完成 | {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
