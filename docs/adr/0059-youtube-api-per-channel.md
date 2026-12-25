# ADR-0059 — YouTube upload through the API, one profile per channel, publishing hours as data

Date: 2026-12-24 (first version 2026-11-29) | Status: accepted for the code; no real film sent with it yet | Doors: two-way | Review: 2027-03-31

**Context:** films were sent with small scripts outside the repository. Channel, token folder and cloud project were written into
the code, so nobody else could use them and a second channel needed a copy. Two faults came from sending by hand or by habit:
three series of Shorts (41 films) went out with a random frame instead of their cover, and films landed on days that already had one.

**Decision:**
1. A channel is a **profile** (`style/youtube_channels.json` is the example, `style/youtube_channels.local.json` is yours and is
   not in git): expected handle and id, names of the secrets, language, playlists, publishing hours. A new channel = a new object.
2. `yt_publish.py` uses the **standard library** only: a handful of REST calls does not justify Google's client packages, and the
   network is passed in, so tests run without it.
3. **Dry run by default**, and a confirmation code that covers everything that goes out. The code is claimed in a ledger before the
   first byte, so two runs cannot both send it.
4. **Secrets:** environment, else files with mode 600 in `~/.config/vp-youtube`, or an Infisical vault through its bridge.
   A token is checked against the channel before it is stored.
5. **Publishing hours** are a pure module (`yt_slots.py`): one film a day, a new one at the end, news at their own hour beside it.
   The live schedule is read from the channel before the first byte, because a list kept on a disk goes stale.
6. A Short without a cover is refused. The picture itself is measured (ffprobe), so forgetting `--short` is caught too.

**Rejected:** Google's Python packages (new dependencies, harder to test); a service account (the YouTube Data API does not take one
for uploads); the old "copy a code" sign-in (Google switched it off); only a warning for a taken day (warnings were what failed before).

**Consequences:** + anybody can send to their own channel; + the rule is checked at the moment it matters; − a dry run cannot see a
taken day, `slots` can; − the token lies in a file by default, protected by the file's mode only; − an interrupted upload starts again.

**Rollback:** revert the commit; nothing else in the repository imports these modules.
