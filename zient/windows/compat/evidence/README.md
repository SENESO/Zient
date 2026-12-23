# Evidence

One directory per entry, one directory per run inside it:

```
evidence/<entry slug>/<run id>/stdout.log
evidence/<entry slug>/<run id>/screenshot.png
```

Both names are the ones the entry points at in `runs[].evidence`, and `check.py`
fails when a path does not resolve, when the log is too small to be a log, or
when a pass has no screenshot that is actually a PNG.

Screenshots are kept small: one window, not a whole desktop at 4K. A run's
evidence is the only thing standing between a rating and a guess, so it stays in
the repository next to the entry rather than in a CI artifact that expires.
