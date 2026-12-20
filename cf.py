#!/usr/bin/env python3
"""cf - a small Codeforces workflow tool for C++.

  cf config handle <you>     set your Codeforces handle (needed for verdicts)
  cf listen                  receive problems from the Competitive Companion extension
  cf fetch 1980A             create a problem folder from the API (no samples)
  cf test [prob]             compile and run the sample tests
  cf submit [prob]           test, open the submit page, then wait for the verdict
  cf status [prob]           wait for / show the verdict of your latest submission
  cf stress [prob] [-n N]    compare solution.cpp with brute.cpp on random tests from gen.cpp

[prob] is a folder name like 1980A; if left out, the current folder or the last used problem is used.
"""
import argparse
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROBLEMS = ROOT / "problems"
CONFIG_FILE = ROOT / "cf_config.json"
TEMPLATE = ROOT / "template.cpp"
DEFAULT_CONFIG = {
    "handle": "",
    "port": 10045,
    "compiler": "g++",
    "flags": ["-std=c++17", "-O2", "-Wall", "-Wextra", "-DLOCAL"],
    "current": "",
}

GREEN, RED, YELLOW, CYAN, BOLD, RESET = (
    ("\033[32m", "\033[31m", "\033[33m", "\033[36m", "\033[1m", "\033[0m")
    if sys.stdout.isatty() else ("",) * 6
)


# ---------------------------------------------------------------- config / paths
def load_config():
    cfg = dict(DEFAULT_CONFIG)
    if CONFIG_FILE.exists():
        cfg.update(json.loads(CONFIG_FILE.read_text()))
    return cfg


def save_config(cfg):
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2) + "\n")


def die(msg):
    print(f"{RED}error:{RESET} {msg}", file=sys.stderr)
    sys.exit(1)


def problem_dir(name=None):
    """Resolve a problem folder from an argument, the cwd, or the last used problem."""
    cfg = load_config()
    if name:
        p = Path(name)
        if not (p / "meta.json").exists():
            p = PROBLEMS / name.upper()
    elif (Path.cwd() / "meta.json").exists():
        p = Path.cwd()
    elif cfg["current"]:
        p = PROBLEMS / cfg["current"]
    else:
        die("no problem given and no current problem; try `cf listen` or `cf fetch 1980A`")
    if not (p / "meta.json").exists():
        die(f"no problem folder at {p}")
    if cfg["current"] != p.name:
        cfg["current"] = p.name
        save_config(cfg)
    return p.resolve()


def read_meta(pdir):
    return json.loads((pdir / "meta.json").read_text())


def parse_problem_id(text):
    """'1980A', '1980/A', '1980 a', '2000B1' -> (1980, 'A')"""
    m = re.fullmatch(r"\s*(\d+)\s*[/ ]?\s*([A-Za-z]\d?)\s*", text)
    if not m:
        die(f"can't read problem id {text!r}; use something like 1980A")
    return int(m.group(1)), m.group(2).upper()


def parse_url(url):
    """Get (contestId, index, is_gym) from a Codeforces problem URL."""
    for pat, gym in ((r"/problemset/problem/(\d+)/(\w+)", False),
                     (r"/contest/(\d+)/problem/(\w+)", False),
                     (r"/gym/(\d+)/problem/(\w+)", True)):
        m = re.search(pat, url)
        if m:
            return int(m.group(1)), m.group(2).upper(), gym
    return None, None, False


def create_problem(contest, index, name, tests, time_limit_ms=2000, memory_mb=256,
                   url="", gym=False, extra=None):
    pdir = PROBLEMS / f"{contest}{index}"
    (pdir / "tests").mkdir(parents=True, exist_ok=True)
    meta = {"contestId": contest, "index": index, "name": name, "url": url, "gym": gym,
            "timeLimit": time_limit_ms, "memoryLimit": memory_mb}
    meta.update(extra or {})
    (pdir / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    for i, t in enumerate(tests, 1):
        (pdir / "tests" / f"{i}.in").write_text(t["input"])
        (pdir / "tests" / f"{i}.ans").write_text(t["output"])
    if tests or not (pdir / "problem.md").exists():
        write_problem_md(pdir)
    sol = pdir / "solution.cpp"
    if not sol.exists():
        if TEMPLATE.exists():
            shutil.copy(TEMPLATE, sol)
        else:
            sol.write_text("#include <bits/stdc++.h>\nusing namespace std;\n\nint main() {\n\n}\n")
    cfg = load_config()
    cfg["current"] = pdir.name
    save_config(cfg)
    return pdir


# ---------------------------------------------------------------- Codeforces API
_last_api_call = 0.0


def api(method, **params):
    """Call the official API, keeping to its limit of about one call every 2 seconds."""
    global _last_api_call
    wait = 2.1 - (time.time() - _last_api_call)
    if wait > 0:
        time.sleep(wait)
    url = f"https://codeforces.com/api/{method}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "cf-cli"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        try:
            data = json.load(e)
        except Exception:
            die(f"API {method} failed: HTTP {e.code}")
    except OSError as e:
        die(f"API {method} failed: {e}")
    finally:
        _last_api_call = time.time()
    if data.get("status") != "OK":
        die(f"API {method}: {data.get('comment', data)}")
    return data["result"]


# ---------------------------------------------------------------- commands
def cmd_config(args):
    cfg = load_config()
    if args.key is None:
        print(json.dumps(cfg, indent=2))
        return
    if args.key not in DEFAULT_CONFIG:
        die(f"unknown key {args.key}; keys: {', '.join(DEFAULT_CONFIG)}")
    if args.value is None:
        print(cfg[args.key])
        return
    val = args.value
    if args.key == "port":
        val = int(val)
    elif args.key == "flags":
        val = val.split()
    cfg[args.key] = val
    save_config(cfg)
    print(f"{args.key} = {val}")


def cmd_listen(args):
    port = args.port or load_config()["port"]

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            self.send_response(200)
            self.end_headers()
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                return
            contest, index, gym = parse_url(data.get("url", ""))
            if contest is None:
                print(f"{YELLOW}skipped{RESET} (not a Codeforces problem): {data.get('url')}")
                return
            pdir = create_problem(contest, index, data.get("name", ""), data.get("tests", []),
                                  data.get("timeLimit", 2000), data.get("memoryLimit", 256),
                                  data.get("url", ""), gym,
                                  {"interactive": data.get("interactive", False)})
            note = f"  {YELLOW}(interactive: samples can't be checked locally){RESET}" \
                if data.get("interactive") else ""
            print(f"{GREEN}got{RESET} {data.get('name')}  ->  {pdir.relative_to(ROOT)}  "
                  f"({len(data.get('tests', []))} samples){note}")

        def log_message(self, *a):
            pass

    server = http.server.HTTPServer(("127.0.0.1", port), Handler)
    print(f"Listening on port {port}. Click the green + of Competitive Companion on a problem "
          f"(or a whole contest). Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()


def problem_list():
    """All problemset problems, cached for a day."""
    cache = ROOT / ".problemset_cache.json"
    if not cache.exists() or time.time() - cache.stat().st_mtime > 86400:
        print(f"{CYAN}downloading the problem list...{RESET}")
        cache.write_text(json.dumps(api("problemset.problems")["problems"]))
    return json.loads(cache.read_text())


def write_problem_md(pdir):
    """problem.md: the problem's details and a link to its statement."""
    m = read_meta(pdir)
    lines = [f"# {m['name']}", "",
             f"Statement: {m.get('url') or 'https://codeforces.com/contest/%s/problem/%s' % (m['contestId'], m['index'])}",
             "",
             f"- Time limit: {m.get('timeLimit', 2000) / 1000:g} s",
             f"- Memory limit: {m.get('memoryLimit', 256)} MB"]
    if m.get("rating"):
        lines.append(f"- Rating: {m['rating']}")
    if m.get("tags"):
        lines.append(f"- Tags: {', '.join(m['tags'])}")
    tests = sorted((pdir / "tests").glob("*.in"))
    for t in tests:
        ans = t.with_suffix(".ans")
        lines += ["", f"## Sample {t.stem}", "", "Input:", "```", t.read_text().rstrip("\n"), "```"]
        if ans.exists():
            lines += ["Output:", "```", ans.read_text().rstrip("\n"), "```"]
    lines += ["", "## Notes", "", ""]
    md = pdir / "problem.md"
    if md.exists():  # keep anything written under "## Notes"
        old = md.read_text()
        if "## Notes" in old:
            lines = lines[:-3] + ["## Notes" + old.split("## Notes", 1)[1].rstrip("\n"), ""]
    md.write_text("\n".join(lines))


def cmd_open(args):
    pdir = problem_dir(args.problem)
    m = read_meta(pdir)
    url = m.get("url") or f"https://codeforces.com/contest/{m['contestId']}/problem/{m['index']}"
    print(f"opening {url}")
    webbrowser.open(url)


def cmd_pick(args):
    import random
    allp = [p for p in problem_list()
            if p.get("rating") == args.rating and "contestId" in p
            and (not args.tag or args.tag in p.get("tags", []))]
    skip = {d.name for d in PROBLEMS.iterdir()} if PROBLEMS.exists() else set()
    handle = load_config()["handle"]
    if handle:
        subs = api("user.status", handle=handle)
        skip |= {f"{s['problem'].get('contestId')}{s['problem']['index']}"
                 for s in subs if s.get("verdict") == "OK"}
    pool = [p for p in allp if f"{p['contestId']}{p['index']}" not in skip]
    if not pool:
        die("no unsolved problems left with that rating/tag")
    picked = random.sample(pool, min(args.n, len(pool)))
    print(f"{len(pool)} unsolved problems rated {args.rating}"
          f"{' with tag ' + args.tag if args.tag else ''}; picked {len(picked)}:")
    for prob in picked:
        c, i = prob["contestId"], prob["index"]
        url = f"https://codeforces.com/contest/{c}/problem/{i}"
        pdir = create_problem(c, i, f"{i}. {prob['name']}", [], url=url,
                              extra={"rating": prob.get("rating"), "tags": prob.get("tags", [])})
        print(f"  {pdir.name:8} {prob['name']}  [{', '.join(prob.get('tags', []))}]\n           {url}")
    print("No samples yet: run `cf listen` and click the green + on each problem page.")


def cmd_fetch(args):
    contest, index = parse_problem_id(args.problem)
    allp = problem_list()
    problems = [p for p in allp if p.get("contestId") == contest]
    prob = next((p for p in problems if p["index"] == index), None)
    if not prob:
        die(f"contest {contest} has no problem {index}"
            + (f" (it has {', '.join(sorted(p['index'] for p in problems))})" if problems
               else " in the problem list (too new, or a gym contest?)"))
    url = f"https://codeforces.com/contest/{contest}/problem/{index}"
    pdir = create_problem(contest, index, f"{index}. {prob['name']}", [], url=url,
                          extra={"rating": prob.get("rating"), "tags": prob.get("tags", [])})
    print(f"{GREEN}created{RESET} {pdir.relative_to(ROOT)}: {index}. {prob['name']}"
          f"  rating {prob.get('rating', '?')}  [{', '.join(prob.get('tags', []))}]")
    print(f"statement: {url}")
    print("The API has no sample tests. Use `cf listen` + Competitive Companion, or add "
          f"tests/1.in and tests/1.ans in {pdir.relative_to(ROOT)} yourself.")


def compile_cpp(pdir, source="solution.cpp", quiet=False):
    """Compile if the binary is older than the source. Returns the binary path."""
    src = pdir / source
    if not src.exists():
        die(f"{src} does not exist")
    binary = pdir / ".build" / src.stem
    binary.parent.mkdir(exist_ok=True)
    if binary.exists() and binary.stat().st_mtime >= src.stat().st_mtime:
        return binary
    cfg = load_config()
    if not quiet:
        print(f"{CYAN}compiling {source}...{RESET}")
    r = subprocess.run([cfg["compiler"], *cfg["flags"], str(src), "-o", str(binary)],
                       capture_output=True, text=True)
    if r.stderr.strip():
        print(r.stderr.rstrip())
    if r.returncode != 0:
        die(f"compilation of {source} failed")
    return binary


def run(binary, input_text, timeout_s):
    """Returns (status, stdout, stderr, seconds). status: OK, TLE, RE."""
    start = time.perf_counter()
    try:
        r = subprocess.run([str(binary)], input=input_text, capture_output=True,
                           text=True, timeout=timeout_s)
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        return "TLE", out, "", timeout_s
    elapsed = time.perf_counter() - start
    if r.returncode != 0:
        return f"RE (exit {r.returncode})", r.stdout, r.stderr, elapsed
    return "OK", r.stdout, r.stderr, elapsed


def same_output(got, expected):
    """Compare token by token, like Codeforces does; reals compared to 1e-6."""
    a, b = got.split(), expected.split()
    if len(a) != len(b):
        return False
    for x, y in zip(a, b):
        if x == y:
            continue
        if x.lower() == y.lower() and x.isalpha():  # YES/yes, both accepted on most problems
            continue
        try:
            fx, fy = float(x), float(y)
        except ValueError:
            return False
        if "." not in x + y or abs(fx - fy) > 1e-6 * max(1.0, abs(fy)):
            return False
    return True


def show_block(title, text, limit=40):
    lines = text.rstrip("\n").split("\n")
    print(f"  {BOLD}{title}:{RESET}")
    for line in lines[:limit]:
        print(f"    {line}")
    if len(lines) > limit:
        print(f"    ... ({len(lines) - limit} more lines)")


def run_tests(pdir, verbose=True):
    """Run all tests. Returns True if all pass."""
    meta = read_meta(pdir)
    tests = sorted((pdir / "tests").glob("*.in"),
                   key=lambda p: (not p.stem.isdigit(), int(p.stem) if p.stem.isdigit() else 0, p.stem))
    binary = compile_cpp(pdir)
    if not tests:
        print(f"{YELLOW}no tests in {pdir / 'tests'}{RESET}")
        return False
    if meta.get("interactive"):
        print(f"{YELLOW}interactive problem: the expected outputs are only a guide{RESET}")
    tl = meta.get("timeLimit", 2000) / 1000
    passed = 0
    for t in tests:
        inp = t.read_text()
        ans_file = t.with_suffix(".ans")
        status, out, err, secs = run(binary, inp, max(2 * tl, 1.0) + 1)
        ms = f"{secs * 1000:.0f} ms"
        if status == "OK" and secs > tl:
            status = "TLE"
        if status == "OK" and ans_file.exists() and not same_output(out, ans_file.read_text()):
            status = "WA"
        if status == "OK":
            passed += 1
            print(f"{GREEN}  PASS{RESET}  test {t.stem}  {ms}"
                  + ("" if ans_file.exists() else f"  {YELLOW}(no .ans file, not checked){RESET}"))
            continue
        print(f"{RED}  {status}{RESET}  test {t.stem}  {ms}")
        if verbose:
            show_block("input", inp)
            if ans_file.exists():
                show_block("expected", ans_file.read_text())
            show_block("your output", out or "(nothing)")
            if err.strip():
                show_block("stderr", err)
    total = len(tests)
    colour = GREEN if passed == total else RED
    print(f"{colour}{BOLD}{passed}/{total} tests passed{RESET}")
    return passed == total


def cmd_test(args):
    pdir = problem_dir(args.problem)
    meta = read_meta(pdir)
    print(f"{BOLD}{meta['name']}{RESET}  ({pdir.relative_to(ROOT) if pdir.is_relative_to(ROOT) else pdir})")
    ok = run_tests(pdir)
    sys.exit(0 if ok else 1)


def copy_to_clipboard(text):
    for cmd in (["wl-copy"], ["xclip", "-selection", "clipboard"], ["xsel", "-ib"]):
        if shutil.which(cmd[0]):
            subprocess.run(cmd, input=text, text=True)
            return True
    return False


def submit_url(meta):
    kind = "gym" if meta.get("gym") else "contest"
    return (f"https://codeforces.com/{kind}/{meta['contestId']}/submit"
            f"?submittedProblemIndex={meta['index']}")


def cmd_submit(args):
    pdir = problem_dir(args.problem)
    meta = read_meta(pdir)
    print(f"{BOLD}{meta['name']}{RESET}")
    if not args.force and not run_tests(pdir, verbose=True):
        die("local tests failed, not submitting (use --force to submit anyway)")
    code = (pdir / "solution.cpp").read_text()
    if copy_to_clipboard(code):
        print(f"{GREEN}solution.cpp copied to the clipboard{RESET}")
    else:
        print(f"{YELLOW}no clipboard tool found (install xclip or wl-clipboard); "
              f"choose the file instead: {pdir / 'solution.cpp'}{RESET}")
    url = submit_url(meta)
    print(f"opening {url}")
    print("Paste the code (language: GNU G++17 or newer) and press Submit.")
    webbrowser.open(url)
    if not load_config()["handle"]:
        print(f"{YELLOW}set your handle with `cf config handle <you>` to get the verdict here{RESET}")
        return
    started = int(time.time()) - 5
    print("waiting for your submission... (Ctrl+C to stop; `cf status` resumes)")
    watch(meta, since=started)


VERDICT_TEXT = {
    "OK": "Accepted", "WRONG_ANSWER": "Wrong answer", "TIME_LIMIT_EXCEEDED": "Time limit exceeded",
    "MEMORY_LIMIT_EXCEEDED": "Memory limit exceeded", "RUNTIME_ERROR": "Runtime error",
    "COMPILATION_ERROR": "Compilation error", "IDLENESS_LIMIT_EXCEEDED": "Idleness limit exceeded",
    "PRESENTATION_ERROR": "Presentation error", "CHALLENGED": "Hacked", "SKIPPED": "Skipped",
    "PARTIAL": "Partial", "FAILED": "Judge failed", "REJECTED": "Rejected",
}


def watch(meta, since=0, wait_queue=True):
    """Poll user.status until the newest matching submission has a final verdict.
    With wait_queue=False, return at once if there is no submission or it is still in the queue."""
    handle = load_config()["handle"]
    if not handle:
        die("set your handle first: cf config handle <you>")
    shown = None
    try:
        while True:
            subs = api("user.status", handle=handle, **{"from": 1, "count": 10})
            sub = next((s for s in subs
                        if s.get("contestId") == meta["contestId"]
                        and s["problem"]["index"] == meta["index"]
                        and s["creationTimeSeconds"] >= since), None)
            in_queue = sub is not None and sub.get("verdict") is None
            if not wait_queue and (sub is None or in_queue):
                if shown:
                    print("\r" + " " * 60 + "\r", end="")
                if sub is None:
                    print("No submission for this problem yet.")
                else:
                    mins = int(time.time() - sub["creationTimeSeconds"]) // 60
                    print(f"{YELLOW}In queue{RESET} (submitted {mins} min ago, not judged yet). "
                          "Run `cf status` again later.")
                return None
            if sub is None:
                line = "no submission yet..."
            elif in_queue:
                line = "in queue, waiting for a judge..."
            elif sub.get("verdict") == "TESTING":
                n = sub.get("passedTestCount", 0)
                line = f"testing... passed {n} test{'s' if n != 1 else ''} so far"
            else:
                if shown:
                    print("\r" + " " * 60 + "\r", end="")
                report(sub)
                return sub
            if line != shown:
                print("\r" + " " * 60 + "\r" + line, end="", flush=True)
                shown = line
    except KeyboardInterrupt:
        print()


def report(sub):
    v = sub["verdict"]
    passed = sub.get("passedTestCount", 0)
    text = VERDICT_TEXT.get(v, v)
    link = (f"https://codeforces.com/{'gym' if sub.get('contestId', 0) >= 100000 else 'contest'}/"
            f"{sub['contestId']}/submission/{sub['id']}")
    time_ms, mem_kb = sub.get("timeConsumedMillis", 0), sub.get("memoryConsumedBytes", 0) // 1024
    if v == "OK":
        print(f"{GREEN}{BOLD}{text}{RESET}  ({passed} tests, {time_ms} ms, {mem_kb} KB)")
    else:
        where = "" if v == "COMPILATION_ERROR" else f" on test {passed + 1}"
        print(f"{RED}{BOLD}{text}{where}{RESET}  ({time_ms} ms, {mem_kb} KB)")
        tips = {
            "WRONG_ANSWER": "check edge cases (n=1, max values, overflow: use long long), or try `cf stress`",
            "TIME_LIMIT_EXCEEDED": "check your complexity against the limits; use fast IO",
            "MEMORY_LIMIT_EXCEEDED": "your arrays or containers are too big",
            "RUNTIME_ERROR": "out-of-bounds index, division by zero or deep recursion; "
                             "add -fsanitize=address,undefined to flags to find it",
            "COMPILATION_ERROR": "check the language chosen on the submit page",
        }
        if v in tips:
            print(f"  hint: {tips[v]}")
    print(f"  {link}")


def cmd_status(args):
    pdir = problem_dir(args.problem)
    meta = read_meta(pdir)
    print(f"{BOLD}{meta['name']}{RESET}")
    watch(meta, wait_queue=False)


def cmd_stress(args):
    pdir = problem_dir(args.problem)
    for f in ("brute.cpp", "gen.cpp"):
        if not (pdir / f).exists():
            die(f"stress needs {f} in {pdir}: brute.cpp = a slow but surely correct solution, "
                "gen.cpp = prints a random small test, seeded by argv[1]")
    sol, brute, gen = (compile_cpp(pdir, f) for f in ("solution.cpp", "brute.cpp", "gen.cpp"))
    for i in range(1, args.n + 1):
        g = subprocess.run([str(gen), str(i)], capture_output=True, text=True, timeout=10)
        test = g.stdout
        s1, out1, err1, _ = run(sol, test, 5)
        s2, out2, _, _ = run(brute, test, 30)
        if s2 != "OK":
            die(f"brute.cpp failed ({s2}) on seed {i}")
        if s1 != "OK" or not same_output(out1, out2):
            print(f"\r{' ' * 30}\r{RED}{BOLD}mismatch on seed {i}{RESET} ({s1})")
            show_block("input", test)
            show_block("brute", out2)
            show_block("solution", out1 or "(nothing)")
            n = len(list((pdir / "tests").glob("*.in"))) + 1
            (pdir / "tests" / f"{n}.in").write_text(test)
            (pdir / "tests" / f"{n}.ans").write_text(out2)
            print(f"saved as tests/{n}.in so `cf test` checks it from now on")
            sys.exit(1)
        if i % 50 == 0:
            print(f"\r{i}/{args.n} ok", end="", flush=True)
    print(f"\r{GREEN}{args.n}/{args.n} random tests match brute.cpp{RESET}")


def main():
    sys.stdout.reconfigure(line_buffering=True)  # show output at once, even when piped
    p = argparse.ArgumentParser(prog="cf", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("config", help="show or set config (handle, port, compiler, flags)")
    c.add_argument("key", nargs="?")
    c.add_argument("value", nargs="?")
    c.set_defaults(fn=cmd_config)
    c = sub.add_parser("listen", help="receive problems from Competitive Companion")
    c.add_argument("--port", type=int)
    c.set_defaults(fn=cmd_listen)
    c = sub.add_parser("fetch", help="create a problem folder from the API, e.g. 1980A")
    c.add_argument("problem")
    c.set_defaults(fn=cmd_fetch)
    c = sub.add_parser("open", help="open the problem statement in the browser")
    c.add_argument("problem", nargs="?")
    c.set_defaults(fn=cmd_open)
    c = sub.add_parser("pick", help="create folders for random unsolved problems of a rating")
    c.add_argument("rating", type=int, nargs="?", default=800)
    c.add_argument("-n", type=int, default=5, help="how many (default 5)")
    c.add_argument("--tag", help="only problems with this tag, e.g. greedy")
    c.set_defaults(fn=cmd_pick)
    for name, fn, h in (("test", cmd_test, "compile and run the sample tests"),
                        ("submit", cmd_submit, "test, open the submit page, wait for the verdict"),
                        ("status", cmd_status, "show the verdict of your latest submission")):
        c = sub.add_parser(name, help=h)
        c.add_argument("problem", nargs="?")
        if name == "submit":
            c.add_argument("--force", action="store_true", help="submit even if local tests fail")
        c.set_defaults(fn=fn)
    c = sub.add_parser("stress", help="random tests against brute.cpp")
    c.add_argument("problem", nargs="?")
    c.add_argument("-n", type=int, default=500)
    c.set_defaults(fn=cmd_stress)
    args = p.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
