"""python3 -m unittest discover -s <skill-dir>/scripts"""
import copy, json, os, re, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
OLD = "def handle(r):\n    u = load(r)\n    return save(u)\n\ndef load(r):\n    return db.get(r)\n"
NEW = OLD.replace("    return save(u)", "    check(u)\n    return save(u)") + "\ndef check(u):\n    assert u  # </script> __LOGO__\n"
FLOW = {
    "title": "T", "search": "S", "heading": "H", "lead": "L",
    "cases": [{"id": "ok", "label": "Ok", "result": "Done."}],
    "bands": [{"label": "Held", "from": "a", "to": "b"}],
    "map": [{"step": "1", "label": "One"}, {"step": "2", "label": "Two"}, {"step": "3", "label": "Three"}],
    "flow": [
        {"step": "1", "heading": "In"},
        {"depth": 0, "say": "Calls load.", "at": "app.py:2", "show": "1-4", "id": "a"},
        {"step": "2", "heading": "Load"},
        {"depth": 1, "via": "calls load", "say": "Gets the row.", "at": "app.py:7", "show": "6-7", "db": True},
        {"step": "3", "heading": "Check"},
        {"depth": 0, "via": "returns to handle", "say": "Calls check.", "at": "app.py:3", "show": "1-4"},
        {"depth": 1, "via": "calls check", "say": "Refuses no user. See app.py:3.", "at": "app.py:10", "show": "9-10", "id": "b"}]}


class Build(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.git("init", "-q")
        self.base = self.commit(OLD)
        self.head = self.commit(NEW)

    def git(self, *a):
        return subprocess.check_output(["git", "-C", self.dir.name, "-c", "user.name=t", "-c", "user.email=t@t",
                                        "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null"] + list(a)).decode().strip()

    def commit(self, text):
        with open(os.path.join(self.dir.name, "app.py"), "w") as f:
            f.write(text)
        self.git("add", "app.py")
        self.git("commit", "-qm", "x")
        return self.git("rev-parse", "HEAD")

    def run_build(self, change=lambda f: None):
        flow = copy.deepcopy(FLOW)
        flow.update(commit=self.head, base=self.base)
        change(flow)
        src, out = (os.path.join(self.dir.name, n) for n in ("flow.json", "out.html"))
        with open(src, "w") as f:
            json.dump(flow, f)
        r = subprocess.run([sys.executable, "-I", os.path.join(HERE, "build.py"), src, out, "--repo", self.dir.name],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(r.returncode == 0, os.path.exists(out))
        if r.returncode:
            return r.stderr.decode()
        with open(out) as f:
            return f.read()

    def test_lines_and_change_tags_come_from_git(self):
        page = self.run_build()
        data = json.loads(re.search(r"const D=(.*);\n", page).group(1))
        self.assertEqual(data["src"]["app.py"]["10"], "    assert u  # </script> __LOGO__")
        self.assertEqual([r["new"] for r in data["flow"] if "say" in r], [False, False, True, True])
        self.assertEqual(page.count("</script>"), 1)

    def test_a_feature_needs_no_base(self):
        page = self.run_build(lambda f: (f.pop("base"), f.update(commit="HEAD")))
        data = json.loads(re.search(r"const D=(.*);\n", page).group(1))
        self.assertEqual((data["commit"], any(r.get("new") for r in data["flow"])), (self.head[:9], False))

    def test_refuses_what_loses_the_reader(self):
        def row(i, **kw):
            return lambda f: f["flow"][i].update(kw)
        for expected, change in {
            "a bare line number": row(1, say="Line 2 calls load."),
            "em dash": row(1, say="Calls load \u2014 then more."),
            "no such file": row(1, at="nope.py:2"),
            "has no line 99": row(1, say="See app.py:99."),
            "no code on it": row(1, at="app.py:5", show="1-6"),
            "must be inside show": row(1, show="3-4"),
            "no via": row(3, via=""),
            "must name its target": row(3, via="calls"),
            "does not contain store": row(3, via="calls store"),
            "a call between the two rows is missing": row(3, depth=2),
            "unknown case": row(1, cases=["nope"]),
            "must be row ids": lambda f: f["bands"][0].update(to="zz"),
            "base already contains": lambda f: f.update(base=self.head),
            "names an unknown case: gone": lambda f: f["bands"][0].update(cases=["gone"]),
            "stops must be steps": lambda f: f["map"][1].update(step="9"),
        }.items():
            with self.subTest(expected):
                self.assertIn(expected, self.run_build(change))


if __name__ == "__main__":
    unittest.main()
