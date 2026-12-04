# Contributing

The bar for a new rule or guard: **it must come from a real failure, and it must have a test that reproduces that failure.**

1. Describe the incident in the hook's docstring in one or two sentences (what happened, what it cost).
2. Add at least one bad case (must be blocked or warned) and one good case (must pass untouched) to `tests/cases.json`. False positives make people disable guards, so the good case matters as much as the bad one.
3. Break your guard on purpose and confirm `python tests/run_tests.py` fails, then restore it.
4. Stdlib only, Python 3.9+. Hooks must never crash the session: on unexpected input, exit 0 silently.
5. Messages are in English and tell the model what to do instead, not only what is forbidden.

Ideas welcome: Windows support (replace `fcntl`), a Rust/Go port of `no_hang_guard` for speed, more languages for `language_guard`, an `@always` trigger for rules.
