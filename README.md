# codeforces

A small command-line tool for practising Codeforces problems in C++, plus my solutions.

```
./cf listen    # get a problem and its sample tests from the Competitive Companion extension
./cf test      # compile solution.cpp and check it against the samples
./cf submit    # test, open the submit page, then show the verdict in the terminal
./cf stress    # find a failing test by comparing with a brute-force solution
./cf pick 800  # pick unsolved problems of a rating
```

Every command is explained in [COMMAND.md](COMMAND.md).

## Setup

- Python 3 and g++ (no Python packages needed)
- The [Competitive Companion](https://github.com/jmerle/competitive-companion) browser extension
- `xclip` (optional) so `cf submit` copies your code to the clipboard
- `./cf config handle <your handle>` to get verdicts

Each problem lives in `problems/<id>/` with `solution.cpp`, `problem.md` (link, limits, samples, notes) and `tests/`.
New solutions start from `template.cpp`.
