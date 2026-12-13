#!/usr/bin/env python3
"""Herdr-style Files and Agents panels for iTerm's toolbelt (View > Toolbelt > Files / Agents).

Serves two small pages on 127.0.0.1 that iTerm shows as web view tools.
- Files: a lazy tree of the active tab's folder (inside tmux, the tmux pane's folder), with git
  marks and a read-only preview. It never lists or reads outside that folder.
- Agents: each session's agent status (set by ~/.config/iterm2/agent-status). Click to jump.
"""
import asyncio, json, os, re, sys, time
from urllib.parse import urlsplit, parse_qs
import iterm2

PORT = 47321
BG = "#17191d"  # panel background: Herdr's terminal background, which iTerm's Minimal theme uses for its chrome
IT2 = os.path.expanduser("~/.config/iterm2/it2")
TMUX = next((t for t in ("/opt/homebrew/bin/tmux", "/usr/local/bin/tmux") if os.path.exists(t)), "tmux")
PER_FOLDER, TOTAL, PREVIEW_MAX = 500, 5000, 512 * 1024
SHELLS = {"zsh", "bash", "fish", "sh", "dash", "ksh", "tcsh", "csh", "nu"}  # back at a prompt = agent gone
STATUS = {"working": "working", "waiting": "blocked", "error": "blocked", "done": "done", "idle": "idle"}
changed = {}      # session id -> [herdr status, epoch seconds it took that status]
marks_cache = {}  # root -> (epoch seconds, marks)

# Herdr's clean(): drop the status glyph or spinner an agent puts before its title.
LEAD = re.compile(r"^[^\w\[(\"'“‘]+")


def clean(s):
    return LEAD.sub("", s or "").strip()


def host_ok(headers):
    # Refuse other Host names, so a web page using DNS rebinding cannot read titles or files.
    return headers.get("host") in (f"127.0.0.1:{PORT}", f"localhost:{PORT}")


def inside(root, rel):
    """The real path of rel under root, or None when it leaves root (.., symlinks out)."""
    base = os.path.realpath(root)
    p = os.path.realpath(os.path.join(base, rel))
    return p if p == base or p.startswith(base + os.sep) else None


async def run(*cmd, cwd=None, timeout=3):
    try:
        # The iterm2 library leaves its own one-use ITERM2_COOKIE/KEY in os.environ; it2 would reuse them and fail.
        env = {k: v for k, v in os.environ.items() if k not in ("ITERM2_COOKIE", "ITERM2_KEY")}
        p = await asyncio.create_subprocess_exec(*cmd, cwd=cwd, env=env, stdin=asyncio.subprocess.DEVNULL,
                                                 stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    except OSError:
        return None
    try:
        out, err = await asyncio.wait_for(p.communicate(), timeout)
    except asyncio.TimeoutError:
        p.kill()
        print("timeout:", cmd[:4], file=sys.stderr)
        return None
    if p.returncode and "it2" in cmd[0]:  # tmux/git exiting non-zero is normal (no server, not a repo)
        print("failed:", cmd, p.returncode, err.decode(errors="replace").strip(), file=sys.stderr)
    return out if p.returncode == 0 else None


def current_session(app):
    win = app.current_terminal_window
    tab = win.current_tab if win else None
    return tab.current_session if tab else None


# ---------- Agents ----------

async def detail(sid):
    out = await run(IT2, "session", "get-status", "--session", sid)
    try:
        return json.loads(out or b"{}").get("detail")
    except ValueError:
        return None


async def agents(app):
    cur = current_session(app)
    cur = cur.session_id if cur else None
    now, rows = time.time(), []
    # In plain tmux iTerm's jobName is just "tmux": ask tmux what each tab's pane is running.
    fg = dict(l.split("\t", 1) for l in (await run(TMUX, "list-clients", "-F", "#{client_tty}\t#{pane_current_command}")
                                         or b"").decode(errors="replace").splitlines() if "\t" in l)
    for w in app.terminal_windows:
        for t in w.tabs:
            for s in t.sessions:
                cwd = await s.async_get_variable("user.agentCwd")
                if cwd:
                    job = await s.async_get_variable("jobName") or ""
                    if job == "tmux":
                        job = fg.get(await s.async_get_variable("tty"), job)
                    if job.lstrip("-") in SHELLS:
                        # The agent exited without its SessionEnd hook finishing (Claude can cut it off):
                        # drop it, and clear iTerm's own status too.
                        await run(IT2, "session", "set-status", "--session", s.session_id, "--status", "")
                        await run(IT2, "session", "set-var", "user.agentCwd", "", "--session", s.session_id)
                        continue
                # iTerm drops the status on a terminal reset (/clear, redraws): a marked agent stays, as idle.
                st = STATUS.get(await s.async_get_variable("status")) or ("idle" if cwd else None)
                if not st:
                    continue
                if changed.get(s.session_id, [None])[0] != st:
                    changed[s.session_id] = [st, now]
                title = clean(await s.async_get_variable("terminalWindowName") or await s.async_get_variable("autoName"))
                app_ = await s.async_get_variable("user.agentApp") or "claude"
                folder = os.path.basename(cwd.rstrip("/")) if cwd else ""
                if folder and title.endswith(" | " + folder):  # Codex titles end with "| <folder>"
                    title = title[:-len(" | " + folder)]
                rows.append({"id": s.session_id, "status": st, "since": changed[s.session_id][1], "app": app_,
                             "name": os.path.basename(cwd.rstrip("/")) if cwd else title,
                             "title": title if cwd else "", "focused": s.session_id == cur})
    for gone in set(changed) - {r["id"] for r in rows}:
        del changed[gone]
    for r, d in zip(rows, await asyncio.gather(*(detail(r["id"]) for r in rows))):
        r["detail"] = d or ""
    return {"now": now, "agents": rows}


# ---------- Files ----------

async def active_root(app):
    s = current_session(app)
    if not s:
        return None
    # In plain tmux, iTerm only sees the tmux client: ask tmux for that client's pane folder.
    tty = await s.async_get_variable("tty")
    out = await run(TMUX, "list-clients", "-F", "#{client_tty}\t#{pane_current_path}")
    for line in (out or b"").decode(errors="replace").splitlines():
        client, _, path = line.partition("\t")
        if client == tty and path:
            return path
    return await s.async_get_variable("path")


def listdir(path):
    items = []
    try:
        with os.scandir(path) as it:
            for e in it:
                if e.name == ".git":
                    continue
                try:
                    d = e.is_dir()
                except OSError:
                    d = False
                items.append({"name": e.name, "dir": d})
                if len(items) > PER_FOLDER:
                    break
    except OSError:
        return None
    items.sort(key=lambda x: (not x["dir"], x["name"].casefold()))
    return items[:PER_FOLDER]


async def git_marks(root):
    hit = marks_cache.get(root)
    if hit and time.time() - hit[0] < 3:
        return hit[1]
    marks = {}
    prefix = await run("git", "rev-parse", "--show-prefix", cwd=root)
    if prefix is not None:
        prefix = prefix.decode().strip()
        out = await run("git", "--no-optional-locks", "-c", "core.fsmonitor=false", "status", "--porcelain=v1",
                        "-z", "--no-renames", "--untracked-files=all", "--", ".", cwd=root, timeout=5)
        for entry in (out or b"").decode(errors="replace").split("\0"):
            xy, path = entry[:2], entry[3:]
            if path.startswith(prefix) and len(path) > len(prefix):
                marks[path[len(prefix):]] = ("A" if xy == "??" or "A" in xy else "U" if "U" in xy
                                             else "D" if "D" in xy else "M")
    marks_cache.clear()
    marks_cache[root] = (time.time(), roll_up(marks))
    return marks_cache[root][1]


def roll_up(files):
    """File marks -> (marks for each changed file and folder, the folders). A folder is A or D when
    every change under it is, U when any is a conflict, else M."""
    kids = {}
    for path, m in files.items():
        parts = path.split("/")
        for i in range(1, len(parts)):
            kids.setdefault("/".join(parts[:i]), set()).add(m)
    marks = dict(files)
    for d, ms in kids.items():
        marks[d] = "U" if "U" in ms else next(iter(ms)) if len(ms) == 1 else "M"
    return marks, set(kids)


def deleted_children(marks, dirs):
    """Folder -> entries for its deleted files and folders, which are no longer on disk to list."""
    gone = {}
    for path, m in marks.items():
        if m == "D":
            parent, _, name = path.rpartition("/")
            gone.setdefault(parent, []).append({"name": name, "dir": path in dirs})
    return gone


async def tree(app, opened):
    root = await active_root(app)
    if not root or not os.path.isdir(root):
        return {"root": None}
    marks, dirs = await git_marks(root)
    gone = deleted_children(marks, dirs)
    entries, total = {}, 0
    for rel in [""] + sorted(opened):
        p = inside(root, rel)
        items = await asyncio.to_thread(listdir, p) if p and os.path.isdir(p) else [] if p and rel in gone else None
        if items is None:
            continue
        have = {i["name"] for i in items}
        items += [g for g in gone.get(rel, []) if g["name"] not in have and not os.path.lexists(os.path.join(p, g["name"]))]
        items.sort(key=lambda x: (not x["dir"], x["name"].casefold()))
        entries[rel] = items[:max(0, TOTAL - total)]
        total += len(entries[rel])
    return {"root": root, "name": os.path.basename(root.rstrip("/")) or root, "entries": entries,
            "limited": total >= TOTAL, "marks": marks}


async def preview(app, rel):
    root = await active_root(app)
    p = inside(root, rel) if root else None
    if not p or not os.path.isfile(p):
        return {"error": "Cannot preview this file"}
    try:
        with open(p, "rb") as f:
            data = f.read(PREVIEW_MAX + 1)
    except OSError:
        return {"error": "Cannot preview this file (unreadable)"}
    if b"\0" in data:
        return {"error": "Binary file · no text preview"}
    return {"text": data[:PREVIEW_MAX].decode("utf-8", "replace"), "cut": len(data) > PREVIEW_MAX}


# ---------- HTTP ----------

async def handle(app, reader, writer):
    try:
        head = (await reader.readuntil(b"\r\n\r\n")).decode("latin-1").split("\r\n")
        method, target, _ = head[0].split(" ", 2)
        headers = {k.strip().lower(): v.strip() for k, _, v in (h.partition(":") for h in head[1:] if h)}
        url = urlsplit(target)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        status, ctype, body = "200 OK", "application/json", None
        if not host_ok(headers):
            status, body = "403 Forbidden", {}
        elif method == "GET" and url.path in ("/", "/agents"):
            ctype, body = "text/html; charset=utf-8", AGENTS_PAGE
        elif method == "GET" and url.path == "/workspace":
            ctype, body = "text/html; charset=utf-8", WORKSPACE_PAGE
        elif method == "GET" and url.path == "/files":
            ctype, body = "text/html; charset=utf-8", FILES_PAGE
        elif method == "GET" and url.path == "/agents/state":
            body = await agents(app)
        elif method == "GET" and url.path == "/files/tree":
            opened = json.loads(q.get("open", "[]"))
            body = await tree(app, [o for o in opened if isinstance(o, str)][:200])
        elif method == "GET" and url.path == "/files/preview":
            body = await preview(app, q.get("path", ""))
        elif method == "POST" and url.path.startswith("/focus/") and headers.get("x-agents") == "1":
            # The custom header forces a CORS preflight, so other web pages cannot trigger this.
            s = app.get_session_by_id(url.path[len("/focus/"):])
            if s:
                await s.async_activate(select_tab=True, order_window_front=True)
            body = {}
        else:
            status, body = "404 Not Found", {}
        data = (body if isinstance(body, str) else json.dumps(body)).encode()
        writer.write(f"HTTP/1.1 {status}\r\nContent-Type: {ctype}\r\nContent-Length: {len(data)}\r\n"
                     f"Cache-Control: no-store\r\nConnection: close\r\n\r\n".encode() + data)
        await writer.drain()
    except (ValueError, asyncio.IncompleteReadError, ConnectionError):
        pass
    finally:
        writer.close()


BASE_CSS = """:root{--bg:%s;--fg:#eeeeef;--muted:#98999b;--dim:#696a6d;--hover:#ffffff0e;--selected:#ffffff17;
--working:#e5c07b;--blocked:#f0705f;--done:#76a8ff;--idle:#696a6d;--green:#a6bd91;--red:#dc8c95}
*{box-sizing:border-box}html,body{margin:0;background:var(--bg);color:var(--fg);
font:13px/1.2 Geist,-apple-system,BlinkMacSystemFont,sans-serif;-webkit-font-smoothing:antialiased;user-select:none;cursor:default}
::-webkit-scrollbar{width:8px;height:8px}::-webkit-scrollbar-thumb{background:#ffffff1f;border-radius:4px}
.empty{padding:6px 16px;color:var(--dim);font-size:12px}
""" % BG

AGENTS_PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><style>""" + BASE_CSS + r"""
.head{display:flex;gap:6px;padding:14px 16px 8px;font-size:11.5px;color:var(--dim)}
.group{display:flex;gap:6px;padding:10px 16px 6px;font-size:12px;font-weight:500}.group:first-child{padding-top:12px}
.group .n{color:var(--dim)}
.row{display:flex;align-items:center;gap:8px;height:30px;margin:0 6px;padding:0 10px;border-radius:6px}
.row:hover{background:var(--hover)}.row.on{background:var(--selected)}
.ico{width:16px;height:16px;flex:none}
.txt{flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-weight:500}
.txt span{color:var(--muted);font-weight:400}
.when{flex:none;font-size:11.5px;color:var(--dim)}
.spin{width:12px;height:12px;flex:none;margin:0 1px;color:var(--working);animation:r .9s linear infinite}
@keyframes r{to{transform:rotate(360deg)}}
.dot{width:7px;height:7px;flex:none;margin:0 3px;border-radius:4px;background:var(--done)}
.ring{width:7px;height:7px;flex:none;margin:0 3px;border-radius:4px;border:1.5px solid var(--idle)}
.pill{flex:none;padding:0 6px;height:18px;line-height:18px;border-radius:5px;font-size:10.5px;font-weight:600;
color:var(--blocked);background:#f0705f26}
</style></head><body><div id="app"></div><script>
const H=new URLSearchParams(location.search).has("h");if(H)document.documentElement.classList.add("h");
const CLAUDE='<svg class="ico" viewBox="0 0 24 24"><path fill="#D97757" fill-rule="evenodd" d="M20.998 10.949H24v3.102h-3v3.028h-1.487V20H18v-2.921h-1.487V20H15v-2.921H9V20H7.488v-2.921H6V20H4.487v-2.921H3V14.05H0V10.95h3V5h17.998v5.949zM6 10.949h1.488V8.102H6v2.847zm10.51 0H18V8.102h-1.49v2.847z"/></svg>';
const CODEX='<svg class="ico" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><path d="M19.503 0H4.496A4.496 4.496 0 000 4.496v15.007A4.496 4.496 0 004.496 24h15.007A4.496 4.496 0 0024 19.503V4.496A4.496 4.496 0 0019.503 0z" fill="#fff"></path><path d="M9.064 3.344a4.578 4.578 0 012.285-.312c1 .115 1.891.54 2.673 1.275.01.01.024.017.037.021a.09.09 0 00.043 0 4.55 4.55 0 013.046.275l.047.022.116.057a4.581 4.581 0 012.188 2.399c.209.51.313 1.041.315 1.595a4.24 4.24 0 01-.134 1.223.123.123 0 00.03.115c.594.607.988 1.33 1.183 2.17.289 1.425-.007 2.71-.887 3.854l-.136.166a4.548 4.548 0 01-2.201 1.388.123.123 0 00-.081.076c-.191.551-.383 1.023-.74 1.494-.9 1.187-2.222 1.846-3.711 1.838-1.187-.006-2.239-.44-3.157-1.302a.107.107 0 00-.105-.024c-.388.125-.78.143-1.204.138a4.441 4.441 0 01-1.945-.466 4.544 4.544 0 01-1.61-1.335c-.152-.202-.303-.392-.414-.617a5.81 5.81 0 01-.37-.961 4.582 4.582 0 01-.014-2.298.124.124 0 00.006-.056.085.085 0 00-.027-.048 4.467 4.467 0 01-1.034-1.651 3.896 3.896 0 01-.251-1.192 5.189 5.189 0 01.141-1.6c.337-1.112.982-1.985 1.933-2.618.212-.141.413-.251.601-.33.215-.089.43-.164.646-.227a.098.098 0 00.065-.066 4.51 4.51 0 01.829-1.615 4.535 4.535 0 011.837-1.388zm3.482 10.565a.637.637 0 000 1.272h3.636a.637.637 0 100-1.272h-3.636zM8.462 9.23a.637.637 0 00-1.106.631l1.272 2.224-1.266 2.136a.636.636 0 101.095.649l1.454-2.455a.636.636 0 00.005-.64L8.462 9.23z" fill="url(#lobe-icons-codex-_R_0_)"></path><defs><linearGradient gradientUnits="userSpaceOnUse" id="lobe-icons-codex-_R_0_" x1="12" x2="12" y1="3" y2="21"><stop stop-color="#B1A7FF"></stop><stop offset=".5" stop-color="#7A9DFF"></stop><stop offset="1" stop-color="#3941FF"></stop></linearGradient></defs></svg>';
const ICON={claude:CLAUDE,codex:CODEX};
const SPIN='<svg class="spin" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round"><circle cx="12" cy="12" r="9.4" stroke-opacity=".24"/><path d="M12 2.6a9.4 9.4 0 0 1 9.4 9.4"/></svg>';
const GROUPS=[["blocked","Needs you"],["working","Working"],["done","Done"],["idle","Idle"]];
const esc=s=>String(s).replace(/[&<>"']/g,c=>"&#"+c.charCodeAt(0)+";");
const ago=s=>s<60?"now":s<3600?Math.floor(s/60)+"m":s<86400?Math.floor(s/3600)+"h":Math.floor(s/86400)+"d";
const mark=st=>st==="working"?SPIN:st==="blocked"?'<div class="pill">Needs you</div>':st==="done"?'<div class="dot"></div>':'<div class="ring"></div>';
let last="";
function render(d){
  const a=d.agents;
  let h=(H?'<div class="head">Agents <span>'+a.length+'</span></div>':'')
    +(a.length?'':'<div class="empty" style="padding-top:12px">No agents running</div>');
  for(const [st,label] of GROUPS){
    const g=a.filter(x=>x.status===st).sort((x,y)=>y.since-x.since);
    if(!g.length) continue;
    h+='<div class="group" style="color:var(--'+st+')">'+label+' <span class="n">'+g.length+'</span></div>';
    for(const x of g) h+='<div class="row'+(x.focused?' on':'')+'" data-id="'+esc(x.id)+'" title="'+esc(x.detail||x.title)+'">'
      +(ICON[x.app]||CLAUDE)+'<div class="txt">'+esc(x.name)+(x.title?'<span> · '+esc(x.title)+'</span>':'')+'</div>'
      +'<div class="when">'+ago(d.now-x.since)+'</div>'+mark(st)+'</div>';
  }
  if(h!==last){document.getElementById("app").innerHTML=h;last=h;}  // unchanged: keep hover and scroll
}
document.addEventListener("click",e=>{const r=e.target.closest(".row");
  if(r) fetch("/focus/"+encodeURIComponent(r.dataset.id),{method:"POST",headers:{"X-Agents":"1"}}).then(tick);});
async function tick(){try{render(await (await fetch("/agents/state")).json())}catch(e){}}
tick();setInterval(tick,1000);
</script></body></html>"""

FILES_PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><style>""" + BASE_CSS + r"""
body{display:flex;flex-direction:column;height:100vh}
.head{display:flex;align-items:center;gap:8px;height:32px;flex:none;padding:0 14px;font-size:12.5px}
.head b{font-weight:500}.head .root{flex:1;min-width:0;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.h .head .root{text-align:right;color:var(--dim)}
.back{width:20px;color:var(--muted);cursor:pointer}
#tree{flex:1;min-height:0;overflow-y:auto;padding:6px}
.row{display:flex;align-items:center;gap:7px;height:28px;padding-right:8px;border-radius:7px;cursor:pointer}
.row:hover{background:var(--hover)}
.row svg{flex:none}.chev{width:12px;height:12px;color:var(--dim)}.ico{width:14px;height:14px;color:var(--muted)}
.name{flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mark{font-size:11px}.M{color:var(--working)}.A{color:var(--green)}.D,.U{color:var(--red)}.name.D{text-decoration:line-through}
#preview{flex:1;min-height:0;overflow:auto;margin:0;padding:6px 14px 14px;font:12px/1.5 "JetBrains Mono",monospace;
color:#d2d4d9;user-select:text;cursor:text;counter-reset:l}
#preview span{display:block;white-space:pre}#preview span::before{counter-increment:l;content:counter(l);
display:inline-block;width:3.5em;margin-right:1em;text-align:right;color:var(--dim)}
[hidden]{display:none!important}
</style></head><body><div class="head" id="head"></div><div id="tree"></div><pre id="preview" hidden></pre><script>
const H=new URLSearchParams(location.search).has("h");if(H)document.documentElement.classList.add("h");
const I=(d,c)=>'<svg class="'+c+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'+d+'</svg>';
const RIGHT=I('<path d="m9 18 6-6-6-6"/>','chev'), DOWN=I('<path d="m6 9 6 6 6-6"/>','chev');
const FOLDER=I('<path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"/>','ico');
const FILE=I('<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/>','ico');
const esc=s=>String(s).replace(/[&<>"']/g,c=>"&#"+c.charCodeAt(0)+";");
let root=null, open=new Set(), data=null, file=null, last="";
function rows(prefix,depth,out){
  for(const e of data.entries[prefix]||[]){
    const p=prefix?prefix+"/"+e.name:e.name, on=open.has(p), m=data.marks[p];
    out.push('<div class="row" data-p="'+esc(p)+'" data-dir="'+(e.dir?1:0)+'" style="padding-left:'+(8+depth*18)+'px">'
      +(e.dir?(on?DOWN:RIGHT):'<div style="width:12px;flex:none"></div>')+(e.dir?FOLDER:FILE)
      +'<div class="name '+(m||'')+'">'+esc(e.name)+'</div>'+(m?'<div class="mark '+m+'">'+(e.dir?'●':m)+'</div>':'')+'</div>');
    if(e.dir&&on) rows(p,depth+1,out);
  }
  return out;
}
function render(){
  if(file) return;
  const h=!data||!data.root?'<div class="empty">No folder</div>'
    :rows("",0,[]).join("")+(data.entries[""]&&data.entries[""].length?"":'<div class="empty">No files</div>')
    +(data.limited?'<div class="empty">File list limited to 500 entries per folder and 5,000 total</div>':"");
  const hd=(H?'<b>Files</b>':'')+'<div class="root" title="'+esc(data&&data.root||"")+'">'+esc(data&&data.name||"")+'</div>';
  if(hd+h!==last){document.getElementById("head").innerHTML=hd;document.getElementById("tree").innerHTML=h;last=hd+h;}
}
async function tick(){
  if(file) return;
  try{
    const d=await (await fetch("/files/tree?open="+encodeURIComponent(JSON.stringify([...open])))).json();
    if(d.root!==root){root=d.root;open=new Set();}  // new tab or cd: start collapsed
    data=d;render();
  }catch(e){}
}
const $=id=>document.getElementById(id);
async function show(p){
  file=p;last="";
  const d=await (await fetch("/files/preview?path="+encodeURIComponent(p))).json();
  $("head").innerHTML='<div class="back" id="back">←</div><div class="root">'+esc(p.split("/").pop())+'</div>';
  $("preview").innerHTML=d.error?'<div class="empty">'+esc(d.error)+'</div>'
    :d.text.split("\n").map(l=>"<span>"+esc(l)+"</span>").join("")+(d.cut?'<div class="empty">Preview limited to 512 KB</div>':"");
  $("tree").hidden=true;$("preview").hidden=false;$("preview").scrollTop=0;
}
function back(){file=null;last="";$("preview").hidden=true;$("preview").innerHTML="";$("tree").hidden=false;tick();}
document.addEventListener("click",e=>{
  if(e.target.closest("#back")) return back();
  const r=e.target.closest(".row"); if(!r) return;
  const p=r.dataset.p;
  if(r.dataset.dir==="1"){open.has(p)?open.delete(p):open.add(p);tick();} else show(p);
});
document.addEventListener("keydown",e=>{if(e.key==="Escape"&&file) back();});
tick();setInterval(tick,1500);
</script></body></html>"""

WORKSPACE_PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><style>""" + BASE_CSS + r"""
body{display:flex;flex-direction:column;height:100vh;overflow:hidden}
iframe{border:0;width:100%;height:100%;display:block;background:var(--bg)}
#top{flex:none;min-height:80px}#bottom{flex:1;min-height:80px}
#split{flex:none;height:9px;margin:-4px 0;position:relative;z-index:1;cursor:row-resize}
#split::after{content:"";position:absolute;left:0;right:0;top:4px;height:1px;background:#ffffff18}
body.drag iframe{pointer-events:none}
</style></head><body><div id="top"><iframe src="/files?h=1"></iframe></div><div id="split"></div>
<div id="bottom"><iframe src="/agents?h=1"></iframe></div><script>
// Herdr-style flat split: one thin divider, dragged to resize, remembered between launches.
const top_=document.getElementById("top");
const set=f=>{top_.style.height=Math.round(Math.min(.85,Math.max(.15,f))*100)+"%";};
set(+localStorage.getItem("split")||.6);
document.getElementById("split").addEventListener("mousedown",e=>{e.preventDefault();document.body.classList.add("drag");});
addEventListener("mousemove",e=>{if(document.body.classList.contains("drag")) set(e.clientY/innerHeight);});
addEventListener("mouseup",()=>{if(!document.body.classList.contains("drag")) return;document.body.classList.remove("drag");
  localStorage.setItem("split",parseFloat(top_.style.height)/100);});
</script></body></html>"""


async def main(connection):
    app = await iterm2.async_get_app(connection)
    server = await asyncio.start_server(lambda r, w: handle(app, r, w), "127.0.0.1", PORT)
    # Workspace = Files above Agents in one tool: one iTerm title bar instead of two.
    await iterm2.tool.async_register_web_view_tool(connection, "Workspace", "com.local.herdr-workspace", False,
                                                   f"http://127.0.0.1:{PORT}/workspace")
    await iterm2.tool.async_register_web_view_tool(connection, "Files", "com.local.herdr-files", False,
                                                   f"http://127.0.0.1:{PORT}/files")
    await iterm2.tool.async_register_web_view_tool(connection, "Agents", "com.local.herdr-agents", False,
                                                   f"http://127.0.0.1:{PORT}/agents")
    async with server:
        # Exit when iTerm quits or restarts, so the next AutoLaunch copy can take the port.
        await connection.websocket.wait_closed()


# Self-checks: title cleaning, the Host guard and the folder fence.
assert clean("✳ Query, search") == "Query, search" and clean("⠋ - Thinking") == "Thinking"
assert clean("[web] login") == "[web] login" and clean(None) == ""
assert host_ok({"host": f"127.0.0.1:{PORT}"}) and not host_ok({"host": "evil.example:47321"})
assert inside("/tmp", "..") is None and inside("/tmp", "../etc/passwd") is None
assert inside("/tmp", "") == os.path.realpath("/tmp")

if __name__ == "__main__":
    iterm2.run_forever(main)
