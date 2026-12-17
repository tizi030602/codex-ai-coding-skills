"""Install or check the portable Codex AI Coding suite using the Python standard library."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import sys
import tempfile

BASE = Path(__file__).resolve().parent
CORE = (
    "project-start", "project-discovery", "prd-builder", "prototype",
    "design-system", "tech-review", "to-spec", "project-init",
    "dev-loop", "project-audit", "acceptance", "retrospective",
)
EXTRAS = ("grill-me", "awesome-design-md", "agent-browser")
ADDONS = ("shadcn", "miniprogram-development", "grill-with-docs", "llm-wiki")


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def linked(path):
    info = path.lstat()
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & 0x400)


def source_files(folder):
    if not folder.is_dir() or linked(folder):
        raise ValueError(f"缺少实体目录或检测到链接 {folder}")
    result = {}
    for path in folder.rglob("*"):
        if linked(path):
            raise ValueError(f"套件中含链接，请核对来源 {path}")
        if "__pycache__" in path.parts or path.name in {".DS_Store", "Thumbs.db", "desktop.ini"}:
            continue
        if path.is_file():
            result[path.relative_to(folder)] = path
    return result


def plan(home, skills):
    manifest = json.loads((BASE / "skills.sha256.json").read_text("utf-8"))
    upstream = json.loads((BASE / "addons" / "sources.json").read_text("utf-8"))
    if set(manifest) != set(CORE + EXTRAS) or set(upstream) != set(ADDONS):
        raise ValueError("技能与专项包目录清单不匹配")
    items = []
    for name in CORE + EXTRAS + ADDONS:
        addon = name in ADDONS
        folder = BASE / ("addons" if addon else "skills") / name
        files = source_files(folder)
        actual = {r.as_posix(): digest(file) for r, file in files.items()}
        expected = upstream[name]["files"] if addon else manifest[name]
        if "SKILL.md" not in actual or actual != expected:
            diff = sorted(k for k in set(actual) | set(expected) if actual.get(k) != expected.get(k))
            raise ValueError(f"源文件与清单不符 {name} {diff[:3]}，请核对下载和 Git 换行设置")
        dest = (home / "project-start-addons" if addon else skills) / name
        items.append((dest, files))
    return items


def compare(dest, files):
    if not os.path.lexists(dest):
        return "缺少"
    if not dest.is_dir():
        return "目标不是目录"
    # Compare the files supplied by this release. Local extras are never removed.
    for rel, source in files.items():
        installed = dest / rel
        if not installed.is_file():
            return f"缺文件 {rel}"
        if digest(installed) != digest(source):
            return f"文件不同 {rel}"
    return ""


def copy_new(dest, files):
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".project-start-") as scratch:
        staged = Path(scratch) / dest.name
        for rel, source in files.items():
            file = staged / rel
            file.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, file)
        issue = compare(staged, files)
        if issue:
            raise OSError(f"写入校验失败 {dest.name} {issue}")
        if os.path.lexists(dest):
            raise FileExistsError(f"安装时目标出现，已保留 {dest}")
        staged.rename(dest)


def main():
    parser = argparse.ArgumentParser(description="Codex AI Coding V3.2 便携版，保留已有目录，不联网")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="预览安装清单，不写文件")
    mode.add_argument("--check", action="store_true", help="检查本机安装内容，不写文件")
    parser.add_argument("--agents", action="store_true", help="将技能位置设为用户主目录下的 .agents/skills")
    args = parser.parse_args()
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser()
    if not home.is_absolute():
        raise ValueError("请将 CODEX_HOME 指向绝对路径")
    skills = Path.home() / ".agents" / "skills" if args.agents else home / "skills"
    items = plan(home, skills)
    print("技能目录", skills)
    print("专项目录", home / "project-start-addons")
    print(f"安装包校验通过 | {len(CORE)} 项核心技能 + {len(EXTRAS)} 项独立技能 + {len(ADDONS)} 份专项资料")
    issues = 0
    for dest, files in items:
        if args.check:
            issue = compare(dest, files)
            if issue:
                print(issue, "|", dest)
                issues += 1
            else:
                print("一致", dest.name)
        elif os.path.lexists(dest):
            print("保留已有目录", dest)
        elif args.dry_run:
            print("可安装", dest.name)
        else:
            copy_new(dest, files)
            print("已安装", dest.name)
    if args.check:
        print(f"安装文件一致 {len(items)-issues}/{len(items)} | 不含 Codex 客户端识别、侧栏权限或实际浏览器运行测试")
        cli = shutil.which("agent-browser")
        if cli:
            print("可选浏览器工具已在 PATH 中，浏览器仍需单独验证", cli)
            print("如需网页实测，请运行 agent-browser skills get core 和 agent-browser doctor --json")
        else:
            print("未检测到可选 agent-browser 命令，网页实测请参阅 README.md。其他技能仍可使用。")
        return 1 if issues else 0
    if not args.dry_run:
        print("安装结束，已有同名目录均保留。请用 --check 核对文件，在 Codex 中查看 $project-start。")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, KeyError, ValueError, TypeError) as exc:
        print(f"安装或检查未完成 | {exc}", file=sys.stderr)
        raise SystemExit(1)
