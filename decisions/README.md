# Decisions that reach production

"I already told you that" is the most expensive sentence in making films. A decision in a chat or in a notes file changes nothing.
This register ties each decision to the place that enforces it, and works out every time whether it still does.

```bash
python3 decisions/register.py list                      # everything, for a person
python3 decisions/register.py check shorts              # for a script: exit 0 = applied
python3 decisions/register.py check shorts --before film --receipt decisions/voice.json
```

Start with your own register: `cp decisions/decisions.example.json decisions/decisions.local.json` (git ignores every other
`.json` in this folder, receipts too). Until it exists,
`list` shows the example and `check` refuses with exit 2. Put the check in front of the expensive step:

```bash
python3 decisions/register.py check shorts || exit 1
```

## A row

| field | meaning |
|---|---|
| `id`, `decision`, `date` | a short name, the decision in the owner's words, when |
| `scope` | which films it concerns; `check` takes one scope |
| `checks` | `{"cmd": "..."}`: a command that shows the behaviour, or `{"file": "...", "regex": "..."}`: the line that enforces it. All must pass. Paths start at the register's folder |
| `blocking` | `false` = shown, but it does not stop the film |
| `from_stage` | the decision cannot be applied before this stage; `--before` that stage leaves the row out and says how many it left |

## Rules that keep it honest

- **A new decision goes in the same day, even without a check.** It then shows as `HOLE` and blocks. That is the point: the gap is
  visible until somebody closes it.
- **There is no "done" field.** A status somebody typed goes stale, a check does not.
- **Prefer `cmd`.** `wired` only says that the line exists; `proven` says that it works. Best is a test with the case that went wrong.
- **A regex names the line that enforces**, not a word that also stands in a help text. Try it: delete the line, the check must turn
  `BROKEN`. Comments are left out in full for Python; in other files only whole-line comments are.
- **Never bend a check to make it pass.** If the behaviour changed on purpose, that is a new decision with its own date.
- **Pipes:** a command fails when any part of its pipe fails (`pipefail`). `long_output | grep -q x` can then stop the first part early and
  show as `ERROR`; write `grep x > /dev/null` instead.
- `ERROR` (exit 2) is not "broken": the check could not run, so nobody knows. It stops the film too.

A register runs commands as you. Do not use one from somebody you do not trust.
