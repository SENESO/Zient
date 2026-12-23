# Entries

One file per program, named after its id:

- `steam:1091500` becomes `steam-1091500.json`
- `exe:<sha256 of the installer>` becomes `exe-<first 12 hex>.json`

Start from `../schema/template.json`. The rating in a new file is `unknown`
until a run exists, and `check.py` will not accept anything else.

There are no entries yet, on purpose. The first ones are written from the first
image that carries `zient-wine`, and each one names a real machine, a real
package hash, a log and a screenshot.
