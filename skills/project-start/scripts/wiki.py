"""Project-private and explicitly named shared wikis. Only the controller writes; queries never generate files."""
from __future__ import annotations
import argparse
from contextlib import contextmanager
from datetime import date
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
from uuid import uuid4
from urllib.parse import quote

HOME = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "project-start-knowledge"
ROLES = ("pm", "ux", "tech", "dev", "qa")
ABC = re.compile(r"[\w-]{1,48}\Z", re.UNICODE)


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def plain(value, limit=200):
    check(isinstance(value, str) and value.strip() and len(value) <= limit and
          not any(ord(c) < 32 for c in value), f"需 1–{limit} 个字符的单行文本")
    return value.strip()


def key(value):
    check(isinstance(value, str) and ABC.fullmatch(value)
          and not value.isdigit() and value.casefold() not in
          {"index","query","lint","raw","wiki","com1","lpt1","aux","prn","nul","con"},
          "主题名限中文、字母、数字、短横线或下划线")
    return value


def local(base, rel):
    part = Path(rel)
    check(part.parts and not part.anchor and ".." not in part.parts and ":" not in str(part),
          "只允许库内相对路径")
    result = base
    for name in part.parts:
        result /= name
        if os.path.lexists(result):
            info = result.lstat()
            check(not stat.S_ISLNK(info.st_mode) and not getattr(info,"st_file_attributes",0) & 0x400,
                  "知识库路径不允许目录联接或符号链接")
    return result


def digest(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda:f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def read(p):
    return json.loads(p.read_text("utf-8-sig"))


def put(p, obj, *, new=False):
    p.parent.mkdir(parents=True, exist_ok=True)
    text = obj if isinstance(obj,str) else json.dumps(obj,ensure_ascii=False,indent=2)
    dest = p if new else p.with_name(uuid4().hex + ".tmp")
    with dest.open("x", encoding="utf8", newline="\n") as out:
        out.write(text.rstrip()+"\n")
    if not new:
        os.replace(dest,p)


@contextmanager
def writer(base):
    lock = local(base,".wiki-writing")
    put(lock,str(os.getpid()),new=True)
    try:
        yield
    finally:
        lock.unlink()


def named(name):
    name=plain(name,80)
    check(not any(c in name for c in r'\/:*?"<>|[]#') and name not in (".",".."),"请输入明确的共享库名称")
    return name


def token(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def identity(root, data):
    # Binding requires both the actual directory and this project instance.
    instance=data.get("projectId") or data["created"]
    return token(os.path.normcase(str(root.resolve())) + "\0" + instance)


def shared(name):
    return local(HOME, "libraries/" + token(named(name).casefold()) + ".json")


def private(root,data):
    return local(HOME, "private/" + identity(root,data) + ".json")


def vault(config):
    check(config.is_file(),"指定的库尚未创建，请先核对目标库")
    cfg=read(config)
    base=Path(cfg["location"])
    check(base.is_absolute() and base.resolve()==base and base.is_dir()
          and local(base,".wiki-id").read_text("utf8").strip()==cfg["id"],
          "知识库位置或身份已改变，暂停读取")
    return base,cfg


def init(config,label,location=None):
    if config.exists():
        base,cfg=vault(config)
        check(not location or base==Path(location).expanduser().resolve(),"已有同名知识库，不覆盖配置")
        return base
    uid=uuid4().hex
    base=Path(location).expanduser().resolve() if location else local(HOME,"data/"+uid)
    check(base.parent!=base and base!=Path.home() and (not base.exists() or
          (base.is_dir() and not any(base.iterdir()))),"请选择空的独立知识库目录")
    for folder in ("RAW","Wiki"):
        (base/folder).mkdir(parents=True,exist_ok=True)
    put(base/".wiki-id",uid,new=True)
    put(base/"Wiki/index.md", f"# {label}\n\n尚未收录资料。按需归档指定来源，保留出处与有效范围。\n",new=True)
    put(config,dict(location=str(base),id=uid,name=label),new=True)
    return base


def catalog(base,topic):
    p=local(base,f"Wiki/{key(topic)}/.index.json")
    return read(p) if p.exists() else []


def topics(base):
    return sorted(p.name for p in local(base,"Wiki").iterdir()
                  if ABC.fullmatch(p.name) and p.is_dir() and (p/".index.json").is_file())


def life(base,row):
    today=date.today().isoformat()
    if row["status"]!="active":
        return row["status"]
    if row["from"] and today<row["from"]:return "future"
    if row["until"] and today>row["until"]:return "expired"
    for field in ("page","raw"):
        f=local(base,row[field])
        if not f.is_file() or digest(f)!=row[field+"Hash"]:return "changed"
    return "active"


def regenerate(base, topic, rows, label):
    # User edits belong in topic pages. Overview and index are generated navigation files.
    overview = [f"# {topic} · 知识目录","","按最新收录版本列示。只有已确认、在有效期内且资料未变更的条目可供项目检索。",""]
    for row in rows:
        href=quote(Path(row["page"]).relative_to(Path("Wiki") / topic).as_posix())
        overview.append(f"- [{row['title']}]({href}) · {row['id']} · {row['status']} · {row['date']}")
    put(local(base,f"Wiki/{topic}/overview.md"),"\n".join(overview))
    entries=[f"# {label}","","按主题维护，项目验收不会自动改变资料的适用范围。",""]
    for t in topics(base):
        entries.append(f"- [{t}]({quote(t)}/overview.md)")
    put(local(base,"Wiki/index.md"),"\n".join(entries))


def ingest(base, data, confirmed, label):
    topic=key(data["topic"])
    title=plain(data["title"],80)
    summary=plain(data["summary"],140)
    source=plain(data["source"],400)
    raw=data["raw"]
    body=data["body"]
    check(all(isinstance(v,str) and v.strip() for v in (raw,body)),"需提供已获准归档的原文及知识正文")
    terms=data.get("keywords",[])
    roles=data.get("roles",[])
    check(isinstance(terms,list) and len(terms)<=12 and isinstance(roles,list)
          and set(roles)<=set(ROLES),"关键词或角色不合法")
    terms=[plain(t,48) for t in terms]
    status=data.get("status","draft")
    check(status in {"draft","conflict","active","retired"} and
          (status!="active" or confirmed),"仅经明确确认后才能启用知识条目")
    start,end=data.get("from",""),data.get("until","")
    for value in (start,end):
        if value:check(date.fromisoformat(value).isoformat()==value,"日期使用 YYYY-MM-DD")
    check(not(start and end and end<start),"有效期结束日早于开始日")
    now=date.today().isoformat()
    with writer(base):
        check(not any(t.casefold()==topic.casefold() and t!=topic for t in topics(base)), "主题大小写冲突")
        rows=catalog(base,topic)
        old=next((r for r in rows if r["title"].casefold()==title.casefold()),None)
        check((old["id"] if old else None)==data.get("replaces"),"同名更新须提供上一版本的准确编号")
        if old:
            check(confirmed,"替代既有条目需要用户确认，未确认的冲突请另存草稿")
        ident=uuid4().hex[:12]
        raw_path=f"RAW/{topic}/{now}-{ident}.md"
        page=f"Wiki/{topic}/contents/{ident}.md"
        purpose=local(base,f"Wiki/{topic}/purpose.md")
        if not purpose.exists():
            purpose_text=plain(data.get("purpose",f"维护{topic}的已确认业务口径及适用边界。"),300)
            put(purpose,f"# {topic}\n\n{purpose_text}",new=True)
        raw_file=local(base,raw_path)
        put(raw_file,f"# {title}\n\n> 来源 {source}\n> 收录 {now}\n\n{raw}",new=True)
        page_file=local(base,page)
        link=quote("../../../"+raw_path)
        supersedes=f"\n> 取代 [{old['id']}]({old['id']}.md)" if old else ""
        put(page_file,f"# {title}\n\n> [原始资料]({link}) · {source}\n> {now} · {status} · {ident}"
            f"\n> 有效期 {start or '未指定'} 至 {end or '未指定'}{supersedes}\n\n{summary}\n\n{body}",new=True)
        row=dict(id=ident,title=title,summary=summary,keywords=terms,roles=roles,status=status,
                 date=now,page=page,raw=raw_path,pageHash=digest(page_file),rawHash=digest(raw_file))
        row.update({"from":start,"until":end})
        if old:rows.remove(old)
        rows.append(row)
        put(local(base,f"Wiki/{topic}/ingest/{ident}.md"),
            f"# {title}\n\n{now} · {status} · [{ident}](../contents/{ident}.md)\n\n来源 {source}",new=True)
        put(local(base,f"Wiki/{topic}/.index.json"),rows)
        regenerate(base,topic,rows,label)
    return row


def matches(words, row):
    keys=[row["title"]]+row.get("keywords",[])
    # No fuzzy cross-domain matches. Require a whole topic-specific term, not one shared character.
    return max((len(k) for k in keys if len(k.strip())>=2 and
                any(k.casefold()==w.casefold() or
                    (len(k)>=3 and not k.isascii() and k.casefold() in w.casefold())
                    for w in words)), default=0)


def binding(root,data):
    return local(HOME,"bindings/"+identity(root,data)+".json")


def linked(root,data):
    p=binding(root,data)
    return read(p) if p.is_file() else {}


def bind(root,data,name,selected):
    p=binding(root,data)
    links=linked(root,data)
    k=named(name).casefold()
    if selected:
        base,cfg=vault(shared(name))
        available=set(topics(base))
        check(len(selected)<=16 and all(t in available for t in selected),"只能关联已存在的具体主题")
        links[k]=dict(vault=cfg["id"],name=cfg["name"],topics=sorted(set(selected)))
    elif k in links:
        del links[k]
    else:
        return
    put(p,links)


def find(base, selected, words, role=None, label="知识库"):
    hits=[]
    for topic in selected:
        for r in catalog(base,topic):
            if role and role not in r["roles"]:continue
            rank=matches(words,r)
            if rank:
                hits.append((rank,topic,r))
    for rank,topic,r in sorted(hits,key=lambda x:-x[0]):
        if life(base,r)=="active":
            yield {"title":r["title"],"text":r["summary"],"ref":f"{label} · {topic}/{r['id']}",
                   "file":str(local(base,r["page"]))}


def scoped_lookup(root,data,words,role=None):
    """Never enumerate all libraries to answer a project request."""
    from itertools import islice
    refs=[]
    own=private(root,data)
    if own.is_file():
        refs.append((own,None))
    for link in linked(root,data).values():
        refs.append((shared(link["name"]),link))
    buckets=[]
    for config,link in refs:
        try:
            base,cfg=vault(config)
            if link:
                check(link["vault"]==cfg["id"],"关联身份不符")
            allowed=link["topics"] if link else topics(base)
            label="共享库 "+cfg["name"] if link else "本项目"
            buckets.append(list(islice(find(base,allowed,words,role,label),3)))
        except (OSError,ValueError,KeyError):
            print("有已关联知识源失效，已跳过，请主控复核。",file=sys.stderr)
    # Prefer one hit per relevant source before using additional hits.
    return [batch[i] for i in range(3) for batch in buckets if len(batch)>i][:3]


def project(path):
    root=Path(path).expanduser().resolve(strict=True)
    f=local(root,"progress/主控/state.json")
    check(f.is_file(),"请指定已初始化的项目根目录")
    return root,read(f)


def main():
    a=argparse.ArgumentParser(description=__doc__)
    subs=a.add_subparsers(dest="op",required=True)
    subs.add_parser("vaults",help="仅列出已命名的共享库，不设默认库")
    for cmd in ("bind","unbind","links"):
        p=subs.add_parser(cmd)
        p.add_argument("--root",required=True)
        if cmd!="links":p.add_argument("--vault",type=named,required=True)
        if cmd=="bind":p.add_argument("--topic",action="append",required=True)
    for cmd in ("init","ingest","query","lint","list"):
        p=subs.add_parser(cmd)
        scope=p.add_mutually_exclusive_group(required=True)
        scope.add_argument("--vault",type=named,help="明确指定的共享库名")
        scope.add_argument("--project",help="当前项目根目录，只使用项目私有库")
        if cmd=="init":p.add_argument("--location")
        if cmd=="ingest":
            p.add_argument("--entry",required=True)
            p.add_argument("--confirmed",action="store_true")
        if cmd in ("query","lint"):p.add_argument("--topic",action="append",required=cmd=="query")
        if cmd=="query":p.add_argument("--focus",action="append",required=True)
    args=a.parse_args()
    if args.op=="vaults":
        print("共享库",sorted(read(f)["name"] for f in (HOME/"libraries").glob("*.json")))
        return
    if args.op in ("bind","unbind","links"):
        root,data=project(args.root)
        if args.op!="links":
            bind(root,data,args.vault,getattr(args,"topic",[]))
        print("项目关联主题",{i["name"]:i["topics"] for i in linked(root,data).values()})
        return
    if args.project:
        root,data=project(args.project)
        config=private(root,data)
        label="项目知识库"
    else:
        config=shared(args.vault)
        label=args.vault
    if args.op=="init":
        print(init(config,label,args.location)/"Wiki/index.md")
        return
    base,cfg=vault(config)
    if args.op=="ingest":
        payload=json.load(sys.stdin) if args.entry=="-" else read(Path(args.entry))
        result=ingest(base,payload,args.confirmed,cfg["name"])
        print(result["id"],result["status"],base/result["page"])
    elif args.op=="list":
        print("主题",topics(base))
    elif args.op=="query":
        from itertools import islice
        hits=list(islice(find(base,args.topic,args.focus,label=cfg["name"]),3))
        print(json.dumps(hits,ensure_ascii=False,indent=2))
    elif args.op=="lint":
        count=0
        issues=0
        for topic in args.topic or topics(base):
            rows=catalog(base,topic)
            for row in rows:
                count+=1
                status=life(base,row)
                if status not in {"active","retired"}:
                    print(topic,row["id"],status)
                    issues+=1
            for path in ("purpose.md","overview.md"):
                if not local(base,f"Wiki/{key(topic)}/{path}").is_file():
                    print(topic,path,"missing")
                    issues+=1
        print("条目",count,"需复核",issues)


if __name__=="__main__":
    try:
        main()
    except (KeyError,OSError,ValueError,TypeError) as e:
        sys.exit("未完成 | "+str(e))
