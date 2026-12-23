# The patch queue

Each file here is a `git format-patch` diff against the upstream tree named in
`../version.mk`, applied in filename order by `build.sh`. The commit message in
each patch is the reason; this file is the index and the state of each one.

| Patch | What it does | Why we carry it | Upstream |
| --- | --- | --- | --- |
| `0001-wineboot-quiet-option.patch` | adds `-q` / `--quiet` to `wineboot`, which skips the "configuring" window and keeps every step of the prefix update | the first Windows program a person opens creates the prefix, and that first run currently puts a Wine-branded window in the middle of it. The launcher runs this quietly and shows its own progress | additive and off by default, so it can be sent to wine-devel once a run on a real image has shown it |
| `0002-wine-inf-prefix-runtime.patch` | writes `HKLM\Software\Zient\WineRuntime` and `PrefixSchema` into a new prefix | the launcher has to know whether a prefix was built by this runtime or by an older one, without asking the user; file timestamps are not an answer | not for upstream, it is our key space and nothing in Wine reads it |

## How a patch gets in

1. It fixes something the product promise actually hits. "A program we tested
   did not run, and this is why" is a reason. Tidiness is not.
2. It comes with a test that fails without it. `0001` is proven by
   `smoke.sh`, which runs `wineboot --init --quiet` on a fresh prefix: without
   the patch the option is refused and the check fails.
3. It is written as a commit with the reason in the message, so that whoever
   sends it upstream sends the reasoning with it.

## What was considered and left out

- **Reporting a different Windows version or product name** (`ProductName`,
  `CurrentBuild`). Installers and anti-cheat checks read these; changing them to
  look nicer is exactly the kind of change that breaks a program nobody can
  debug. Per-program version overrides belong to the launcher, as registry
  values in that program's prefix, where they can be seen and undone.
- **Turning off Wine's crash dialog.** Tempting, because we want our own error
  screen, but until that screen exists, silencing the one that explains what
  crashed takes information away from the person who hit it.
- **Window decorations** (`Decorated`). Whether Wine should draw its own frame
  depends on how the shell decorates Wayland clients, and that is a question
  about the desktop, not about Wine. It goes in when there is a Zient session to
  measure it on.
