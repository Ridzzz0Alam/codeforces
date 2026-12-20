# cf commands

Run these from `~/Desktop/codeforces` as `./cf <command>`.
(After `echo 'alias cf=~/Desktop/codeforces/cf' >> ~/.bashrc && source ~/.bashrc` you can type `cf <command>` from anywhere.)

`[prob]` means a problem id like `1980A`. You can leave it out: the tool then uses the problem
folder you are in, or the last problem you used.

## The usual loop

```bash
./cf listen        # 1. leave running, click the green + of Competitive Companion on a problem
                   #    -> creates problems/<id>/solution.cpp and the sample tests
                   # 2. write problems/<id>/solution.cpp
./cf test          # 3. check against the samples
./cf submit        # 4. submit and get the verdict
```

## All commands

| Command | What it does |
|---|---|
| `./cf listen` | Waits for problems from the Competitive Companion browser extension. Each click on the green **+** creates `problems/<id>/` with `solution.cpp` (copied from `template.cpp`), the sample tests and the time/memory limits. Click it on a contest page to get every problem. Stop with Ctrl+C. |
| `./cf fetch 1980A` | Creates the problem folder from the Codeforces API: name, rating and tags, **but no sample tests**. Use when you can't use the extension. |
| `./cf pick 800` | Picks 5 random problems rated 800 that you haven't solved yet (and that aren't already in `problems/`) and creates their folders, without samples: run `./cf listen` and click the green **+** on each page to add them. |
| `./cf pick 1000 -n 3 --tag greedy` | Same, with a different rating, how many, and only problems with a tag. |
| `./cf open [prob]` | Opens the problem statement in your browser. Each folder also has `problem.md` with the link, limits, rating, tags, the samples and a **Notes** section for your own ideas (your notes are kept when the file is updated). |
| `./cf test [prob]` | Compiles `solution.cpp` (only if it changed) and runs every test in `tests/`. Prints PASS, or WA / TLE / RE with the input, the expected output and your output. |
| `./cf submit [prob]` | Runs the tests first and stops if any fail. Then copies `solution.cpp` to the clipboard, opens the submit page, and waits for the verdict. On the page: choose GNU G++17 or newer, paste (Ctrl+V), press Submit. |
| `./cf submit --force [prob]` | Same, but submits even if local tests fail (e.g. problems where several answers are correct). |
| `./cf status [prob]` | Shows the verdict of your latest submission for that problem. If it is still **in queue** it says so and exits; if it is being tested it waits for the result. Use it if you closed the terminal during `submit`. |
| `./cf stress [prob]` | Finds a failing test when Codeforces says "Wrong answer on test N". See below. |
| `./cf stress -n 2000 [prob]` | Same, with 2000 random tests (default 500). |
| `./cf config` | Shows all settings. |
| `./cf config handle <name>` | Sets your Codeforces handle (needed for verdicts). Yours: `Ridzzz_alam`. |
| `./cf config flags "-std=c++20 -O2 -Wall -DLOCAL"` | Changes the compiler flags. Keep `-DLOCAL` so `dbg()` works. |
| `./cf config port 10045` | Changes the port `listen` uses. |
| `./cf --help` | Short help. |

## What the verdicts mean

| Verdict | Meaning | What to check |
|---|---|---|
| Accepted | Correct on all tests | — |
| Wrong answer on test N | Wrong output on test N | edge cases (n = 1, max values), overflow (use `ll`), then `./cf stress` |
| Time limit exceeded | Too slow | complexity vs. limits, fast IO (`fast;` is in the template) |
| Memory limit exceeded | Uses too much memory | array / container sizes |
| Runtime error | Crashed | out-of-bounds index, division by zero, deep recursion |
| Compilation error | Did not compile on Codeforces | the language chosen on the submit page |

## Stress testing

Put two more files in the problem folder:

- `brute.cpp`: a slow but surely correct solution (try every possibility).
- `gen.cpp`: prints one random small test; use `argv[1]` as the seed:

```cpp
#include <bits/stdc++.h>
using namespace std;
int main(int argc, char** argv) {
    mt19937 rng(atoi(argv[1]));
    int n = rng() % 10 + 1;
    cout << n << "\n";
}
```

`./cf stress` runs both solutions on many random tests. When they differ it shows the test and
saves it as a new test, so `./cf test` checks it from then on.

## Running your program by hand (there is no `./cf run`)

`./cf test` builds your program into `problems/<id>/.build/solution`. To run it on your own input:

```bash
./problems/4A/.build/solution          # type the input, then Ctrl+D
echo 8 | ./problems/4A/.build/solution # or pipe it in
```

To add your own test so `./cf test` always checks it, create two files in `problems/<id>/tests/`:
`5.in` (the input) and `5.ans` (the expected output).

## Files

| Path | What it is |
|---|---|
| `template.cpp` | Copied into every new problem as `solution.cpp`. For one-test-case problems, delete the `cin >> t;` line in `main`. |
| `problems/<id>/solution.cpp` | Your solution |
| `problems/<id>/tests/` | `1.in` / `1.ans`, ... |
| `problems/<id>/problem.md` | Link, limits, rating, tags, samples, your notes |
| `problems/<id>/meta.json` | Problem name, URL, limits |
| `cf_config.json` | Your settings |
