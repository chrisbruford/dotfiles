#!/usr/bin/env python3
"""Build a code-flow page: flow.json + the source at one commit -> one HTML file.

Usage: python3 -I build.py flow.json out.html --repo <repo>

Every code line on the page is read from git here, never typed by hand. The checks refuse
the mistakes that make a reader lose the thread. Exit 1 lists all of them.
"""
import argparse, html, json, os, re, subprocess, sys

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOOKS = {"", "band1", "band2", "key", "refused"}
REF = re.compile(r"([\w./-]+\.[A-Za-z]\w*):(\d+)(?:-(\d+))?")


class Source:
    """The files of one commit."""

    def __init__(self, repo, commit, base):
        self.repo = repo
        self.commit = self.git("rev-parse", "--verify", commit + "^{commit}").strip()
        self.base = self.git("merge-base", base, self.commit).strip() if base else None
        if self.base == self.commit:
            raise ValueError("base already contains the commit, so nothing would be marked as new. "
                             "Give the SHA that the PR started from (git merge-base <merge commit>^1 <head>)")
        self.paths = self.git("ls-tree", "-r", "--full-tree", "--name-only", "-z", self.commit).split("\0")
        self.files, self.changes = {}, {}

    def git(self, *args):
        r = subprocess.run(["git", "-C", self.repo] + list(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if r.returncode:
            raise ValueError("git %s: %s" % (args[0], r.stderr.decode("utf-8", "replace").strip()))
        return r.stdout.decode("utf-8", "replace")

    def find(self, name, page=()):
        """The one path that ends with name. In prose, a file that is on the page wins."""
        hits = [p for p in page if p == name or p.endswith("/" + name)]
        if len(hits) == 1:
            return hits[0]
        hits = [p for p in self.paths if p == name] or [p for p in self.paths if p.endswith("/" + name)]
        if len(hits) != 1:
            raise ValueError("%s: %s" % (name, "no such file in the commit" if not hits
                                         else "more than one file, so give more of the path: " + ", ".join(hits[:4])))
        return hits[0]

    def lines(self, path):
        if path not in self.files:
            text = self.git("show", "%s:%s" % (self.commit, path)).lstrip("\ufeff")
            self.files[path] = [l.rstrip() for l in text.split("\n")]
        return self.files[path]

    def changed(self, path):
        """Line numbers that the change added or edited."""
        if not self.base:
            return set()
        if path not in self.changes:
            out = self.git("diff", "-U0", "--no-color", "--no-ext-diff", self.base, self.commit, "--", ":(top)" + path)
            self.changes[path] = {n for a, c in re.findall(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@", out, re.M)
                                  for n in range(int(a), int(a) + int(c or 1))}
        return self.changes[path]


def build(flow, source):
    problems, used = [], {}

    def bad(where, text):
        problems.append("%s: %s" % (where, text))

    page = set()
    for x in flow.get("flow", []) + flow.get("others", []):
        for b in [x] + x.get("more", []):
            try:
                page.add(source.find(str(b.get("at", "")).rsplit(":", 1)[0]))
            except ValueError:
                pass  # block() reports it

    def block(where, x):
        """One code block: the featured line, the lines around it, the highlighted lines."""
        try:
            name, line = str(x["at"]).rsplit(":", 1)
            path, line = source.find(name), int(line)
            first, last = (int(n) for n in str(x["show"]).split("-"))
        except KeyError as e:
            return bad(where, "needs %s" % e)
        except ValueError as e:
            return bad(where, str(e))
        text = source.lines(path)
        marks = sorted(set(x.get("mark", [])) | {line})
        if not 1 <= first <= last <= len(text):
            return bad(where, "show %s is outside the file, which has %d lines" % (x["show"], len(text)))
        if marks[0] < first or marks[-1] > last:
            return bad(where, "the featured and marked lines must be inside show %s" % x["show"])
        if first == last:
            bad(where, "show has one line only, so there is no context to open")
        if last - first > 60:
            bad(where, "show has more than 60 lines: cut it to what explains the featured line")
        if not re.search(r"\w", text[line - 1]):
            bad(where, "line %d of %s has no code on it" % (line, name))
        used.setdefault(path, {}).update({n: text[n - 1] for n in range(first, last + 1)})
        return {"path": path, "n": line, "a": first, "b": last, "hl": marks, "label": x.get("label", "")}

    def prose(where, text):
        """Rules for every sentence on the page."""
        if not text or not str(text).strip():
            return bad(where, "text is missing")
        if "\u2014" in text:
            bad(where, "em dash")
        if re.search(r"\blines? \d", text, re.I):
            bad(where, "a bare line number: write File.ext:123")
        for name, a, b in REF.findall(text):
            try:
                if int(b or a) > len(source.lines(source.find(name, page))):
                    bad(where, "%s has no line %s" % (name, b or a))
            except ValueError as e:
                bad(where, str(e))

    for field in ("title", "heading", "lead", "search"):
        prose(field, flow.get(field))
    cases = [c.get("id") for c in flow.get("cases", [])]
    if not cases or None in cases or len(set(cases)) != len(cases):
        bad("cases", "needs at least one case, each with its own id")
    for c in flow.get("cases", []):
        prose("case %s label" % c.get("id"), c.get("label"))
        prose("case %s result" % c.get("id"), c.get("result"))

    def in_cases(where, x):
        for field in ("cases", "absent"):
            for c in set(x.get(field, [])) - set(cases):
                bad(where, "%s names an unknown case: %s" % (field, c))

    rows, steps, ids, callers, previous = [], [], {}, {}, None
    for i, x in enumerate(flow.get("flow", [])):
        where = "flow[%d] %s" % (i, x.get("at") or "step " + str(x.get("step", "")))
        in_cases(where, x)
        row = {k: x[k] for k in ("cases", "absent", "id") if k in x}
        if x.get("id"):
            if x["id"] in ids:
                bad(where, "id is used twice")
            ids[x["id"]] = i
        if "step" in x:
            prose(where, x.get("heading"))
            if str(x["step"]) in steps:
                bad(where, "step number is used twice")
            steps.append(str(x["step"]))
            row.update(step=str(x["step"]), heading=x.get("heading", ""))
        elif "meanwhile" in x or "note" in x:
            kind = "meanwhile" if "meanwhile" in x else "note"
            prose(where + kind, x[kind])
            row.update({kind: x[kind], "map": x.get("map", "")})
        else:
            depth, via, say = x.get("depth"), x.get("via", ""), x.get("say", "")
            prose(where, say)
            if via:
                prose(where, via)
            if not isinstance(depth, int) or depth < 0:
                bad(where, "depth must be 0 or more")
                depth = 0
            if x.get("look", "") not in LOOKS:
                bad(where, "look must be one of: " + ", ".join(sorted(LOOKS - {""})))
            main = block(where, x)
            more = []
            for m in x.get("more", []):
                prose(where + " more", m.get("label"))
                more.append(block(where + " more", m))
            if previous and depth > previous["depth"] + 1:
                bad(where, "depth goes up by more than 1: a call between the two rows is missing")
            if depth and not via:
                bad(where, "no via: say what gets the reader here")
            if re.fullmatch(r"(calls|returns|then|runs)", via.strip()):
                bad(where, "via must name its target, for example 'calls FindAsync'")
            if x.get("jump") and not via:
                bad(where, "a framework jump needs a via that says what the framework does")
            if main:
                # A named call must be visible in the code that the reader sees for the caller.
                callers = {d: b for d, b in callers.items() if d < depth}
                call = re.match(r"calls ([\w.:>#$-]*\w)", via)
                if call and not x.get("jump") and depth - 1 in callers:
                    name = re.split(r"\W+", call.group(1))[-1]
                    seen = "\n".join(source.lines(b["path"])[n - 1] for b in callers[depth - 1]
                                     for n in range(b["a"], b["b"] + 1))
                    if not re.search(r"(?<!\w)%s(?!\w)" % re.escape(name), seen):
                        bad(where, "'%s': the code shown for the caller does not contain %s" % (via, name))
                callers[depth] = [main] + [m for m in more if m]
                row["new"] = main["n"] in source.changed(main["path"])
            row.update(depth=depth, via=via, say=say, look=x.get("look", ""), jump=bool(x.get("jump")),
                       db=bool(x.get("db")), code=[b for b in [main] + more if b])
            previous = row
        rows.append(row)
    if not rows or "step" not in rows[0]:
        bad("flow", "must start with a step")

    for c in cases:
        n = sum("say" in r and c in r.get("cases", cases) and c not in r.get("absent", []) for r in rows)
        if n > 45:
            bad("flow", "case %s runs %d cards: cut it to 40 or fewer, or split the flow" % (c, n))

    bands = flow.get("bands", [])
    if len(bands) > 2:
        bad("bands", "at most 2")
    for b in bands:
        where = "band %s" % b.get("label")
        prose(where, b.get("label"))
        in_cases(where, b)
        end = b.get("to") or b.get("until")
        if b.get("from") not in ids or end not in ids:
            bad(where, "from, and to or until, must be row ids")
        elif ids[b["from"]] >= ids[end] + ("to" in b):
            bad(where, "ends before it starts")
    for c in cases:
        seen = [str(m.get("step")) for m in flow.get("map", []) if c in m.get("cases", cases)]
        if not 3 <= len(seen) <= 8:
            bad("map", "case %s shows %d stops; use 3 to 8" % (c, len(seen)))
        if [s for s in steps if s in seen] != seen:
            bad("map", "case %s: stops must be steps, in the order of the flow" % c)
    for m in flow.get("map", []):
        prose("map %s" % m.get("step"), m.get("label"))
        in_cases("map %s" % m.get("step"), m)
        if m.get("look", "") not in LOOKS | {"gone"}:
            bad("map %s" % m.get("step"), "unknown look")

    others = []
    for x in flow.get("others", []):
        prose("others", x.get("say"))
        b = block("others %s" % x.get("at"), x)
        others.append({"say": x.get("say"), "code": [b] if b else []})
    if others:
        prose("othersHeading", flow.get("othersHeading"))

    # A file is shown by its name, or with its folder when two files on the page share a name.
    names = {}
    for p in used:
        parts, k = p.split("/"), 1
        while any(q != p and q.split("/")[-k:] == parts[-k:] for q in used):
            k += 1
        names[p] = "/".join(parts[-k:])
    return problems, dict(
        heading=flow.get("heading"), lead=flow.get("lead"), framework=flow.get("framework", "the framework"),
        commit=source.commit[:9], cases=flow.get("cases", []), map=flow.get("map", []), bands=bands, flow=rows,
        others=others, othersHeading=flow.get("othersHeading", ""), names=names, src=used)


def page(flow, data):
    with open(os.path.join(SKILL, "assets", "template.html"), encoding="utf-8") as f:
        out = f.read()
    logo = ""
    if flow.get("logo"):
        with open(os.path.join(SKILL, "assets", flow["logo"] + "-logo.svg"), encoding="utf-8") as f:
            logo = f.read().strip()
    # "<" is escaped so that no source line can close the script element.
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    values = {"TITLE": html.escape(flow["title"]), "SEARCH": html.escape(flow["search"]), "LOGO": logo, "DATA": blob}
    return re.sub(r"__(TITLE|SEARCH|LOGO|DATA)__", lambda m: values[m.group(1)], out)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("flow")
    p.add_argument("out")
    p.add_argument("--repo", default=".")
    a = p.parse_args()
    with open(a.flow, encoding="utf-8") as f:
        flow = json.load(f)
    try:
        source = Source(a.repo, flow["commit"], flow.get("base"))
        problems, data = build(flow, source)
    except (KeyError, ValueError) as e:
        sys.exit("cannot start: %s" % e)
    if problems:
        sys.exit("%d problems\n- %s" % (len(problems), "\n- ".join(problems)))
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(page(flow, data))
    cards = [r for r in data["flow"] if "say" in r]
    print("ok: %d cards, %d new or changed, %d source lines from %s" % (
        len(cards), sum(r.get("new", False) for r in cards), sum(map(len, data["src"].values())), data["commit"]))


if __name__ == "__main__":
    main()
