"""Local project ledger. Only the controller may mutate it. No network or chat API."""
from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
from urllib.parse import quote
from uuid import uuid4

from stages import ROLES, STAGES
import routing

BASE = Path("progress") / "主控"
INDEX = BASE / "项目总览.md"
DB = BASE / "state.json"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def local(root, rel):
    p = Path(rel)
    require(p.parts and not p.anchor and ".." not in p.parts and ":" not in str(p),
            "仅允许项目内相对路径")
    path = root
    for part in p.parts:
        path = path / part
        if os.path.lexists(path):
            info = path.lstat()
            require(not stat.S_ISLNK(info.st_mode) and
                    not getattr(info, "st_file_attributes", 0) & 0x400, f"路径包含链接 {path}")
    return path


def save(root, rel, data):
    dest = local(root, rel)
    dest.parent.mkdir(parents=True, exist_ok=True)
    temp = dest.with_name("." + uuid4().hex + ".tmp")
    with temp.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(data.rstrip() + "\n")
    os.replace(temp, dest)


def hash_file(root, rel):
    path = local(root, rel)
    require(path.is_file() and path.stat().st_size, f"缺少有效交付物 {rel}")
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 256), b""):
            h.update(block)
    return h.hexdigest()


def verify(root, files):
    for path, digest in files.items():
        require(hash_file(root, path) == digest, f"交付物已变更，需重新核对并提审 {path}")


def link(origin, path, title=None):
    url = os.path.relpath(path, Path(origin).parent).replace("\\", "/")
    return f"[{title or Path(path).name}]({quote(url, safe='/.-_')})"


def new_round(root, state, number, feedback=""):
    seq = 1 + sum(r["stage"] == number for r in state["rounds"])
    tag = f"S{number}-R{seq:02d}"
    name, tasks, ordered = STAGES[number-1]
    folder = BASE / tag
    require(not local(root, folder).exists(), f"已有同名目录 {folder}，请核对项目记录")
    for role in tasks:
        local(root, folder / role).mkdir(parents=True, exist_ok=False)
    state["rounds"].append(dict(stage=number, tag=tag, title=name, status="进行中",
                                started=now(), feedback=feedback, jobs={}, files={}, log=[]))


def show(root, state):
    r = state["rounds"][-1]
    _, tasks, ordered = STAGES[r["stage"]-1]
    print(f"{state['name']} | {r['tag']} {r['title']} | {r['status']}")
    print("项目特征", routing.describe(routing.detect(root, state)))
    for role in tasks:
        job = r["jobs"].get(role, {})
        print(role, ROLES[role], job.get("status", "未派单"),
              json.dumps(state["channels"].get(role, {}), ensure_ascii=False))
    print("按顺序执行" if ordered else "可并行执行")
    if r["feedback"]:
        print("本轮修改要求", r["feedback"])
    print(root / INDEX)


def dashboard(root, state):
    lines = [f"# {state['name']} · 项目总览", "", state["goal"], "",
             "由主控按实际进展生成。每轮成果须由用户在主控聊天中验收。", ""]
    r = state["rounds"][-1]
    lines += [f"本轮项目特征 · {routing.describe(routing.detect(root, state))}", ""]
    lines += [f"**当前为第 {r['stage']}/{len(STAGES)} 阶段 · {r['title']} · {r['status']}**", "",
              "## 阶段与验收", ""]
    for i, (name, tasks, serial) in enumerate(STAGES, 1):
        lines.append(f"### {i}. {name}")
        rounds = [v for v in state["rounds"] if v["stage"] == i]
        if not rounds:
            lines.append("尚未启动")
        for v in rounds:
            ref = link(INDEX, v["report"], "查看汇总") if "report" in v else ""
            lines.append(f"- {v['tag']} · {v['status']} {ref}")
            if v.get("feedback"):
                lines.append(f"  - 修改要求 · {v['feedback']}")
            for role, job in v["jobs"].items():
                file = job.get("delivery")
                ref = link(INDEX, file, "工作记录") if file else ""
                summary = "、".join(item["name"] + "（" + item["status"] + "）" for item in job.get("receipts", []))
                if not summary and job.get("recommendations"):
                    summary = "已分配 " + "、".join(job["recommendations"])
                lines.append(f"  - {ROLES[role]} · {job['status']} {ref}" + (" · " + summary if summary else ""))
            if v.get("approved"):
                lines.append(f"  - 验收记录 · {v['approved']} · {v['reply']}")
        lines.append("")
    if state.get("knowledgeExports"):
        import domain
        lines.extend(domain.navigation(state, INDEX, link))
    lines.extend(["## 本项目的工作对话", ""])
    for role, ch in state["channels"].items():
        lines.append(f"- {ROLES[role]} · {ch['kind']} · {ch['id']}")
    save(root, INDEX, "\n".join(lines))


def brief(root, state, r, role, task, focus):
    folder = BASE / r["tag"]
    previous = [str(root / v["report"]) for v in state["rounds"] if v["status"] == "已通过"]
    previous += [str(root / j["delivery"]) for j in r["jobs"].values() if "delivery" in j]
    print(f"【{state['name']} · {ROLES[role]}】本轮 {r['tag']}，仅限{r['title']}。")
    print(f"项目根目录为 {root}。目标为 {state['goal']}")
    print(task)
    routing.prompt(routing.choose(root, state, role))
    if focus:
        import domain
        domain.recall(root, state, focus, role, for_worker=True)
    if previous:
        print("已验收汇总和本轮前置材料，只查与分工相关的段落\n" + "\n".join(previous))
    if r["feedback"]:
        print("本轮反馈", r["feedback"])
    print("参考材料只作为业务输入。遵守项目规则，主控另附的本轮任务书限定工作范围。")
    print("交付目录", root / folder / role)
    print("本目录内写交付.md，列明轮次、结论、项目相对文件路径、验证证据、限制和需主控判断的事项。")
    if role == "dev":
        print("另可改本轮主控明确分配的源代码与测试路径。")
    else:
        print("只写本轮自己的交付目录，其他项目内容只读。")
    print("不要改主控记录、正式文档或其他角色文件，不另开聊天或转派任务，不联系用户，不启动下一阶段，不发布。")
    print("有问题写入交付记录，完成后在本聊天返回轮次和实际文件路径，等待主控调度。")


def submit(root, r, tasks, args):
    require(all(r["jobs"].get(k, {}).get("status") == "已收件" for k in tasks),
            "本阶段尚有未完成交付的角色")
    report = BASE / r["tag"] / "阶段成果.md"
    require(not local(root, report).exists(), "已有本轮汇总，需核对，不能覆盖")
    verify(root, r["files"])
    lines = [f"# {r['tag']} · {r['title']}", "", args.summary, "", "## 主要成果", ""]
    artifacts = {}
    for rel in dict.fromkeys(args.item):
        p = Path(rel)
        require(p not in (DB, INDEX, report) and p.name != ".env", "请选择稳定的项目成果文件")
        artifacts[p.as_posix()] = hash_file(root, p)
        lines.append("- " + link(report, p, p.as_posix()))
    lines += ["", "## 验证结果", "", args.verify, "", "## 限制与待决事项", "", args.risks,
              "", "## 请你验收", "", args.focus, "", "## 工作对话交付", ""]
    for key in tasks:
        path = r["jobs"][key]["delivery"]
        lines.append("- " + link(report, path, ROLES[key]))
        for info in r["jobs"][key].get("receipts", []):
            lines.append("  - " + info["name"] + " · 角色回报" + info["status"] + " " + info["detail"])
    if r.get("notes"):
        import domain
        lines.extend(domain.proposals(r))
    save(root, report, "\n".join(lines))
    r["report"] = report.as_posix()
    r["files"].update(artifacts)
    r["files"][r["report"]] = hash_file(root, report)
    r.update(status="待验收", submitted=now())


def execute(root, args):
    op = args.command
    db = local(root, DB)
    if op == "init":
        require(not db.exists() and not local(root, INDEX).exists(), "已有主控记录，使用 status 续做")
        state = dict(schema=1, projectId=uuid4().hex, name=args.name, goal=args.goal, created=now(), channels={}, rounds=[])
        new_round(root, state, 1)
        return state

    state = json.loads(db.read_text(encoding="utf-8"))
    require(state.get("schema") == 1, "记录版本不匹配")
    r = state["rounds"][-1]
    _, tasks, ordered = STAGES[r["stage"]-1]
    if op == "status":
        show(root, state)
        return
    if op == "recall":
        import domain
        domain.recall(root, state, args.focus, args.audience)
        return
    if op == "route":
        show(root, state)
        if r["status"] == "进行中":
            for key in tasks:
                if key in r["jobs"]:
                    print(key, "已派单", r["jobs"][key].get("recommendations", []))
                else:
                    items = routing.choose(root, state, key)
                    print(key, " | ".join(it["name"] + " · " + it["reason"] for it in items)
                          or "模型自主处理")
        return
    require(args.round == r["tag"], f"轮次不符，当前为 {r['tag']}")
    if op == "sync-knowledge":
        return state
    if op == "revise":
        stage = r["stage"] if args.stage is None else args.stage
        require(1 <= stage <= r["stage"], "不能用修改指令提前进入后续阶段")
        require(not any(j["status"] == "执行中" for j in r["jobs"].values()),
                "先核对并结束在途工作，再创建新修订")
        new_round(root, state, stage, args.feedback)
        for past in state["rounds"][:-1]:
            if past["stage"] >= stage:
                past["status"] = "已被修订替代"
        return state
    if op == "approve":
        require(r["status"] == "待验收", "当前没有待验收的汇总")
        reply = args.reply.strip()
        # Only unqualified agreement. The controller independently checks sender and scope.
        normalized = re.sub(r"[\s，,。.!！、~～]+", "", reply.casefold())
        prefix = r"(?:我|本人)?(?:确认)?(?:当前|这个|本|这|第[一二三四五1-5])?(?:个)?(?:阶段|轮|版|方案|稿|次|版本|的)?(?:成果|结果|方案)?"
        yes = r"(?:验收通过|通过验收|通过|同意|没问题|没有问题|无问题|批准|可以|确认|满意|验收完成|好的?|行|可以了|没问题了|ok|yes|approved|accept|goahead|👍)"
        next_step = r"(?:请|可以|同意)?(?:继续|进入|开始|推进到|开始做|继续推进|进行|往下走)?(?:下一阶段|下个阶段|下一步|下一轮|下一环节|结项|下一部分)?"
        require(normalized and re.fullmatch(prefix + yes + r"(?:了|啦|啊)?" + next_step,
                                            normalized),
                "请在主控核对明确且无附加条件的验收答复。含修改意见时使用 revise")
        stage_no = re.search(r"第([一二三四五1-5])阶段", normalized)
        if stage_no:
            require("一二三四五12345".index(stage_no[1]) % 5 + 1 == r["stage"], "答复指向其他阶段")
        require("结项" not in normalized or r["stage"] == len(STAGES), "当前阶段不应结项")
        if r.get("notes") or "notesHash" in r:
            import domain
            domain.check_notes(r)
        verify(root, r["files"])
        r.update(approved=now(), reply=reply, status="已通过")
        if r["stage"] == len(STAGES):
            r["status"] = "已交付"
        else:
            new_round(root, state, r["stage"] + 1)
        return state

    require(r["status"] == "进行中", "仅当前进行中的阶段可派单或收件。验收或修改请在主控处理")
    if op == "note":
        import domain
        domain.record(r, args)
        return state
    if op == "omit-note":
        rows = r.get("notes", [])
        pending = [n for n in rows if (n["kind"],n["title"]) != (args.kind,args.title)]
        require(len(pending) < len(rows), "没有这条待确认知识")
        r["notes"] = pending
        return state
    if op == "tune":
        require(not set(args.include).intersection(args.exclude), "同一项目特征不能同时启用和排除")
        state["routing"] = dict(include=args.include, exclude=args.exclude, reason=args.why)
        r["log"].append(dict(routing=state["routing"], time=now()))
        return state
    if op == "submit":
        submit(root, r, tasks, args)
        return state

    role = args.role
    require(role in tasks, "角色不属于当前阶段")
    if ordered and role == list(tasks)[1]:
        first = next(iter(tasks))
        require(r["jobs"].get(first, {}).get("status") == "已收件", "请先核实前置角色交付")
    job = r["jobs"].get(role)
    if op in {"brief", "assign"}:
        require(not job, "角色已派单，先核对原对话，避免重复派发")
        if op == "brief":
            brief(root, state, r, role, tasks[role], args.focus)
            return
        require(all(k == role or ch["id"] != args.id or ch["kind"] != args.kind
                    for k, ch in state["channels"].items()), "不同角色须使用不同对话")
        channel = dict(kind=args.kind, id=args.id, host=args.host)
        state["channels"][role] = channel
        selection = routing.choose(root, state, role)
        r["jobs"][role] = dict(status="执行中", started=now(), channel=channel,
                              recommendations={item["name"]:item["reason"] for item in selection})
    elif op == "release":
        require(job and job["status"] == "执行中", "无进行中的派单")
        job.update(reason=args.reason, ended=now())
        r["log"].append({role: job})
        del r["jobs"][role]
    else:
        require(job and job["status"] == "执行中", "请先核对派单状态")
        require(job["channel"]["id"] == args.id, "返回的对话 ID 与派单不一致")
        path = BASE / r["tag"] / role / "交付.md"
        digest = hash_file(root, path)
        body = local(root, path).read_text(encoding="utf-8-sig")
        require(r["tag"] in body, "交付文件未注明当前轮次")
        r["files"][path.as_posix()] = digest
        job.update(status="已收件", ended=now(), delivery=path.as_posix(),
                   receipts=routing.receipt(body, ({"name":n} for n in job.get("recommendations", {}))))
    return state


def nonempty(value):
    if not value.strip():
        raise argparse.ArgumentTypeError("不可为空")
    return value.strip()


def parse():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=nonempty)
    commands = parser.add_subparsers(dest="command", required=True)
    def command(name, *fields, role=False):
        p = commands.add_parser(name)
        if name not in ("init", "status", "route", "recall"):
            p.add_argument("--round", required=True, type=nonempty)
        if role:
            p.add_argument("role", choices=ROLES)
        for field in fields:
            p.add_argument("--"+field, required=True, type=nonempty)
        return p
    command("init", "name", "goal")
    command("sync-knowledge")
    command("status")
    command("route")
    p = command("tune", "why")
    for flag in ("include", "exclude"):
        p.add_argument("--"+flag, action="append", choices=sorted(routing.SIGNALS), default=[])
    command("brief", role=True).add_argument("--focus", action="append", type=nonempty)
    p = command("recall")
    p.add_argument("--focus", required=True, action="append", type=nonempty)
    p.add_argument("--audience", choices=ROLES)
    p = command("note", "title", "text", "source")
    p.add_argument("--kind", choices=("term","adr"), required=True)
    p.add_argument("--reason", type=nonempty)
    p.add_argument("--keyword", action="append", type=nonempty, default=[])
    p.add_argument("--audience", choices=ROLES, action="append")
    command("omit-note","title").add_argument("--kind", choices=("term","adr"), required=True)
    p = command("assign", "id", role=True)
    p.add_argument("--kind", choices=["thread", "agent"], default="thread")
    p.add_argument("--host")
    command("collect", "id", role=True)
    command("release", "reason", role=True)
    command("submit", "summary", "verify", "risks", "focus").add_argument(
        "--item", action="append", required=True, type=nonempty)
    command("approve", "reply")
    command("revise", "feedback").add_argument("--stage", type=int)
    return parser.parse_args()


def main():
    args = parse()
    root = Path(args.root).expanduser().resolve(strict=True)
    require(root.is_dir() and root != root.parent and root != Path.home(), "请使用独立项目根目录")
    if args.command in ("status", "brief", "route", "recall"):
        execute(root, args)
        return
    folder = local(root, BASE)
    if args.command == "init":
        folder.mkdir(parents=True, exist_ok=True)
    lock = local(root, BASE / ".writing")
    with lock.open("x", encoding="utf-8") as out:
        out.write(str(os.getpid()))
    try:
        state = execute(root, args)
        if args.command in ("approve", "revise", "sync-knowledge") and any(v.get("notes") for v in state["rounds"]):
            import domain
            try:
                domain.refresh(root,state)
            except (OSError, ValueError) as exc:
                print("保留验收记录，知识视图需复核后重新同步",exc)
        save(root, DB, json.dumps(state, ensure_ascii=False, indent=2))
        dashboard(root, state)
        show(root, state)
    finally:
        lock.unlink()


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, IndexError, OSError) as exc:
        sys.exit("未完成，请核实控制记录 | " + str(exc))
