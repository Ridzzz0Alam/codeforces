# Codeforces practice project: context for agents

Read this first. It says what this project is, how it works, what the user wants, and where we stopped.
Command reference for the user: `COMMAND.md`. Front page: `README.md`.

## What this is

A command-line tool (`cf.py`, launched by `./cf`) for the user's Codeforces practice in **C++**, plus their
solutions. Loop: get a problem and its samples → write `problems/<id>/solution.cpp` → `./cf test` →
`./cf submit` → verdict shown in the terminal → fix and resubmit.

- Python 3 standard library only (no pip packages). g++ 14, Debian.
- Repo: `git@github.com:Ridzzz0Alam/codeforces.git`, branch `main`, public.
- Codeforces handle: `Ridzzz_alam` (stored in `cf_config.json`, which is git-ignored).

## How it works (key facts, all verified)

- **Codeforces problem pages return 403 to scripts (Cloudflare).** Do not try to get around that.
  Problems and samples come from the **Competitive Companion** browser extension: `./cf listen` runs an
  HTTP server on port **10045** (one of the extension's default ports); each click on the extension's
  green + POSTs JSON with name, url, timeLimit, memoryLimit, tests. Verified working with the user's Chrome.
- **The official API works** (`codeforces.com/api/...`), max ~1 call / 2 s (`api()` enforces this).
  - `problemset.problems` → problem list, cached in `.problemset_cache.json` for a day (`fetch`, `pick`).
  - `user.status` → verdicts. `verdict` missing = **in queue**; `TESTING` = being judged.
  - `contest.standings` refuses extra parameters for non-admins; don't use it.
- **There is no submit API.** `./cf submit` runs the tests, copies `solution.cpp` with xclip (installed),
  opens the submit page, then polls `user.status`. The user pastes and presses Submit.
- `./cf status` prints "In queue" and exits if not judged yet; waits only while testing.
- Output check: token by token, YES/yes treated as equal, reals compared to 1e-6.
- `problems/<id>/`: `solution.cpp`, `tests/N.in` + `N.ans`, `meta.json`, `problem.md`
  (link, limits, rating, tags, samples, and a `## Notes` section kept when the file is regenerated),
  `.build/` (binaries, ignored).
- Commands: `listen, fetch, pick, open, test, submit, status, stress, config`. See `COMMAND.md`.

## The user's wishes

- Main language C++. `template.cpp` is the user's own template (fixed earlier: sieve, `using ll`,
  `sza(x)`, `INF = 1e18`, `IINF = 1e9`). Its `main` reads `t`; **for single-test problems delete the
  `cin >> t;` line** (forgetting this made 4A print NO eight times).
- **Commits are authored by the user only. Never add a Co-Authored-By line or any Claude attribution**,
  in commits or PRs. The user does not want Claude to appear in GitHub contributors.
- Keep `COMMAND.md` up to date whenever a command is added or changed.
- Explain things plainly; the user is learning.

## Decisions to respect

- Don't copy full problem statements into files (Codeforces' copyrighted text). `problem.md` holds
  details and the link; `./cf open` opens the statement.
- Don't submit to Codeforces without the user asking each time. Never during a rated contest.
- Sample tests may be read from the problem page in the user's own Chrome (done once for the 5 picked
  problems), or via the extension.

## Where we stopped (2026-12-20)

- Tool finished and tested; repo renamed from Phantom-Chess-Game-Rust (old history wiped at the user's
  request), pushed as one commit by the user.
- **4A Watermelon**: solved and submitted (GNU G++23). Still "In queue" on Codeforces when last checked;
  run `./cf status 4A` for the verdict.
- **Unsolved, with samples ready** (all rated 800; `solution.cpp` is the empty template):
  - `1676B` Equal Candies
  - `1709A` Three Doors
  - `1041A` Heist (single test case: `cin >> t;` already removed)
  - `2133B` Villagers (answer needs `ll`)
  - `1810B` Candies (constructive; several answers may be correct, so local WA may be wrong; use
    `./cf submit --force`)
- Root `solution.cpp`, `inputf.in`, `outputf.out` are from before the tool existed; left as they were.

## Possible next steps (only if the user asks)

- Browser-driven submit (e.g. Playwright with the user's login) instead of paste.
- A checker for problems with several correct answers.
- `cf pick` options such as only recent contests.
