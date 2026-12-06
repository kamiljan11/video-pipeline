"""publish_post.py: an article from out/blog/<slug>/ (article_check.py) -> a pull request on the kamiljan.com repo.

The site (kamiljan11/comfy-container, Lovable + Vercel) keeps blog posts as data in src/data/posts.ts; a post needs its
entry there (the film embedded as a `youtube` block after the first paragraph), its pictures in public/blog/<slug>/, a line in public/sitemap.xml and its page in e2e/og-meta.spec.ts. This
script writes all four on a new branch in a separate worktree (the main checkout is someone else's work in progress),
commits, pushes and opens the PR. Merging it is Kamil's click (nothing goes live from here); Vercel deploys after the merge.

It refuses an article that fails article_check, or that has no YouTube URL yet unless --no-video says so (Kamil
2026-12-06: the text goes live first, the film's embed follows with --update once the long is on YouTube). Without --confirm it only prints what it would write.

  python3 publish_post.py out/blog/<slug> [--repo ~/src/comfy-container] [--words <film words json>] [--remote <push url>] [--confirm]
      --no-video  publish the text before the film is up (its video slot is left out)
      --update    after blog_ready.py fill <url>: a second PR that replaces the published entry, now with the film
  push and PR go through the secrets bridge: python3 ~/infisical/infisical_bridge.py run --secrets GITHUB_Token -- ...
"""
from __future__ import annotations

import base64
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import blog_art
import blog_ready
from article_check import problems

REPO = Path.home() / "src" / "comfy-container"
GH_REPO = "kamiljan11/comfy-container"
BASE = "main"
PUSH_HOOKS = ("pre-push", "reference-transaction")  # hooks git runs locally during a push
PG_HOOKS = Path.home() / ".claude" / "git-hooks"  # our quality hooks (core.hooksPath of our repos): the only trusted pre-push
POSTS = "src/data/posts.ts"
ANCHOR = "export const POSTS: Post[] = ["
SITEMAP = "public/sitemap.xml"
OG_SPEC = "e2e/og-meta.spec.ts"
BLOG_E2E = "e2e/blog.spec.ts"  # asserts the newest post is first on /blog
NEWEST = re.compile(r'(\.blog-item h2 a"\)\.first\(\);\s*await expect\(first\)\.toHaveAttribute\("href", "/blog/)([^"]+)("\))')
BOT = "src/server/bot.prompt.ts"
TOKEN_FD = "PUBLISH_TOKEN_FD"  # shed_token: the pipe the token comes on after the re-exec  # the site's chat bot must name every post and their count (bot.prompt.test.ts)
BOT_COUNT = re.compile(r"(\d+) posts? so far")
BOT_TAIL = ". Point people to them"
WEBP_Q = 82
TIMEOUT = int(os.environ.get("PUBLISH_TIMEOUT", "300"))  # seconds per git/ffmpeg/gh call: a hung network or a credential prompt ends with a message, not a hang


YT_ID = re.compile(r"^https://(?:www\.)?(?:youtube\.com/watch\?v=|youtu\.be/)([A-Za-z0-9_-]{11})(?:[&?#].*)?$")


def youtube_id(url: str) -> str:
    """the 11-character video id from a youtube.com/watch?v= or youtu.be URL (the site validates the same rule)"""
    m = YT_ID.match(url or "")
    if not m: sys.exit(f"youtube {url!r}: not a youtube.com/watch?v= or youtu.be link")
    return m.group(1)


def with_video(blocks: list[dict], video: dict) -> list[dict]:
    """the film's player right after the first paragraph (the lead is a separate field above the blocks), so a reader
    can watch it before the first section; with no paragraph it opens the body"""
    i = next((k + 1 for k, x in enumerate(blocks) if x.get("t") == "p"), 0)
    return blocks[:i] + [video] + blocks[i:]


def pictures(a: dict) -> list[str]:
    """every file the post shows (cover, img blocks, the filled video slot's poster): each becomes /blog/<slug>/<name>.webp"""
    blocks = [x for b in a["body"].values() for x in b["blocks"]]
    posters = [x["poster"] for x in blocks if x.get("t") == "youtube" and x.get("poster")] if a.get("youtube") else []
    return sorted({a["cover"]["src"], *(x["src"] for x in blocks if x.get("t") == "img"), *posters})


def ts_post(a: dict, slug: str) -> str:
    """the posts.ts entry: the article's JSON with picture paths moved to /blog/<slug>/ (JSON is a valid TS literal) and
    the film embedded as a `youtube` block (site ADR 0009: our cover as the poster, YouTube loads only after a click).
    An article with its own video slot (a `youtube` block, blog_ready.py) gets the film there; without one the player goes
    after the first paragraph. No film yet ("youtube": null, --no-video): the slot is left out, blog_ready.py fill and
    publish_post --update add it once the long is up (Kamil 2026-12-06: "embeda dorzucimy po prostu jak na yt wyjdzie")."""
    web = lambda f: f"/blog/{slug}/{Path(f).with_suffix('.webp').name}"
    cover = web(a["cover"]["src"])
    vid = youtube_id(a["youtube"]) if a.get("youtube") else None
    def blocks(b: dict) -> list[dict]:
        out = []
        for x in b["blocks"]:
            if x.get("t") == "img": out.append({**x, "src": web(x["src"])})
            elif x.get("t") == "youtube":
                if vid: out.append({**x, "id": vid, "poster": web(x["poster"])})
            else: out.append(x)
        has_slot = any(x.get("t") == "youtube" for x in b["blocks"])
        return with_video(out, {"t": "youtube", "id": vid, "title": b["title"], "poster": cover}) if vid and not has_slot else out
    body = {lang: unmark({**b, "blocks": blocks(b)}, lang) if not vid else {**b, "blocks": blocks(b)} for lang, b in a["body"].items()}
    post = {"slug": slug, "date": a["date"], "cover": {**a["cover"], "src": cover}, "body": body}
    return "  " + json.dumps(post, ensure_ascii=False, indent=2).replace("\n", "\n  ") + ","


FILM_LINK = re.compile(r"\[([^\]]+)\]\(#film\)")
NOT_YET = {"pl": " (wideo dodam tutaj, gdy wyjdzie)", "en": " (the video goes here once it is out)"}  # the reader is told, not left looking


def unmark(b: dict, lang: str = "pl") -> dict:
    """before the film is up its draft links "[label](#film)" go out as plain words plus a note that the video comes
    later (no link to nowhere, no promise the page cannot keep): every string of the body"""
    note = NOT_YET.get(lang, NOT_YET["en"])

    def plain(v):
        if isinstance(v, str): return FILM_LINK.sub(lambda m: m.group(1) + note, v)
        if isinstance(v, list): return [plain(i) for i in v]
        if isinstance(v, dict): return {k: plain(i) for k, i in v.items()}
        return v
    out = plain(b)
    assert isinstance(out, dict)
    return out


def entry_span(src: str, slug: str) -> tuple[int, int] | None:
    """(start, end) of the posts.ts object literal whose slug is `slug`: from the line of its "{" to the "}," that closes
    it. One pass over the file that skips strings and // or /* */ comments (posts.ts has comments with apostrophes),
    so the slug key counts only in code and braces only outside text; None when the post is not there"""
    key = re.compile(r'(?:"slug"|slug):\s*"' + re.escape(slug) + '"')
    stack: list[int] = []
    owner, i, n = None, 0, len(src)
    while i < n:
        if src.startswith("//", i):
            e = src.find("\n", i); i = n if e < 0 else e; continue
        if src.startswith("/*", i):
            e = src.find("*/", i + 2); i = n if e < 0 else e + 2; continue
        if owner is None and stack and key.match(src, i): owner = stack[-1]
        c = src[i]
        if c in "\"'`":
            j = i + 1
            while j < n and src[j] != c: j += 2 if src[j] == "\\" else 1
            i = j + 1; continue
        if c == "{": stack.append(i)
        elif c == "}" and stack and stack.pop() == owner:
            end = i + 1 + (i + 1 < n and src[i + 1] == ",")
            return src.rfind("\n", 0, owner) + 1, end
        i += 1
    return None


def replace_post(src: str, entry: str, slug: str) -> str:
    """--update: the published entry of `slug` becomes `entry` (the video slot filled once the long is up)"""
    span = entry_span(src, slug)
    if span is None: sys.exit(f"{POSTS}: no post with slug {slug!r} to update; publish it first (without --update)")
    if len(re.findall(r'(?:"slug"|slug):\s*"', src[span[0]:span[1]])) != 1: sys.exit(f"{POSTS}: the entry of {slug!r} did not come out as one post; fix posts.ts by hand")
    return src[: span[0]] + entry + src[span[1]:]


def add_post(src: str, entry: str, slug: str) -> str:
    if f'"slug": "{slug}"' in src or f'slug: "{slug}"' in src: sys.exit(f"{POSTS}: a post with slug {slug!r} is already there")
    if ANCHOR not in src: sys.exit(f"{POSTS}: {ANCHOR!r} not found; the site changed, update publish_post.py")
    return src.replace(ANCHOR, f"{ANCHOR}\n{entry}", 1)  # newest first, as the list on /blog


def add_sitemap(src: str, slug: str, date: str) -> str:
    loc = f"https://kamiljan.com/blog/{slug}"
    if loc in src: return src
    url = f"  <url>\n    <loc>{loc}</loc>\n    <lastmod>{date}</lastmod>\n    <changefreq>monthly</changefreq>\n    <priority>0.6</priority>\n  </url>\n"
    if "</urlset>" not in src: sys.exit(f"{SITEMAP}: no </urlset>")
    return src.replace("</urlset>", url + "</urlset>", 1)


def add_og_page(src: str, slug: str) -> str:
    page = f'  "/blog/{slug}",'
    if page in src: return src
    last = [m for m in re.finditer(r'^  "/blog/[^"]+",$', src, re.MULTILINE)]
    if not last: sys.exit(f"{OG_SPEC}: no /blog/ page list found")
    i = last[-1].end()
    return src[:i] + "\n" + page + src[i:]


def add_bot_post(src: str, slug: str, blurb: str) -> str:
    """the bot's prompt learns the new post: its URL with a one-line English blurb, and the count goes up by one"""
    url = f"kamiljan.com/blog/{slug}"
    if re.search(re.escape(url) + r"(?![a-z0-9-])", src): return src  # whole slug: "bramki" is not in ".../bramki-dla-agenta"
    m = BOT_COUNT.search(src)
    tail = src.find(BOT_TAIL, m.end()) if m else -1  # the tail of THIS line, not an earlier one (or one inside a blurb)
    if not m or tail < 0: sys.exit(f"{BOT}: the blog line ('N posts so far' ... '{BOT_TAIL}') not found; the site changed, update publish_post.py")
    n = int(m.group(1)) + 1
    # the prompt is a JS template literal; the blurb sits in "( )" on one line and never carries the line's own tail
    safe = re.sub(r"[()\s]+", " ", blurb.replace("\\", "").replace("`", "'").replace("${", "$ {")).replace(BOT_TAIL.strip(), ";").strip()
    return src[: m.start()] + f"{n} post{'' if n == 1 else 's'} so far" + src[m.end(): tail] + f" and {url} ({safe})" + src[tail:]


def set_newest(src: str, slug: str) -> str:
    """the site's e2e names the post at the top of /blog: a new post (newest date) takes that place"""
    if not NEWEST.search(src): sys.exit(f"{BLOG_E2E}: the 'newest first' assertion not found; the site changed, update publish_post.py")
    return NEWEST.sub(lambda m: m.group(1) + slug + m.group(3), src, count=1)


def prettier(wt: Path, *rel: str) -> None:
    """the site's own formatter on the files we wrote (its lint runs prettier as an error); needs the site's node_modules"""
    if (wt / "node_modules" / ".bin" / "prettier").exists(): run(str(wt / "node_modules" / ".bin" / "prettier"), "--write", *rel, cwd=wt)
    else: sys.exit(f"{wt}: no node_modules/.bin/prettier (npm ci in the site clone): its lint would fail on our entry")


def shed_token(argv: list[str]) -> None:
    """os.environ.pop is not enough: /proc/<pid>/environ keeps the environment we started with, readable by every child
    of the same user (ffmpeg, the site's prettier and hooks; security review 2026-12-06). With --confirm we re-exec once,
    the token on an inherited pipe instead of in the environment."""
    tok = os.environ.get("GITHUB_Token")
    if not tok or "--confirm" not in argv: return
    r, w = os.pipe()
    os.write(w, tok.encode()); os.close(w)  # a token fits the pipe buffer: no deadlock
    os.set_inheritable(r, True)
    env = {k: v for k, v in os.environ.items() if k != "GITHUB_Token"} | {TOKEN_FD: str(r)}
    os.execve(sys.executable, [sys.executable, str(Path(__file__).resolve()), *argv], env)


def take_token() -> str | None:
    """the token from shed_token's pipe (closed before any child starts), else from the environment (main() called in-process)"""
    fd = os.environ.pop(TOKEN_FD, None)
    if fd is None: return os.environ.pop("GITHUB_Token", None)
    with os.fdopen(int(fd), "rb") as f: return f.read().decode() or None


def redact(text: str, token: str | None) -> str:
    return text.replace(token, "***") if token else text


def run(*cmd: str, cwd: Path | None = None, env: dict | None = None, token: str | None = None) -> str:
    try:
        r = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, check=False, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        sys.exit(f"{' '.join(cmd[:3])}...: no answer in {TIMEOUT} s")
    if r.returncode: sys.exit(f"{' '.join(cmd[:3])}...: rc {r.returncode}\n{redact(r.stderr[-1500:], token)}")
    return r.stdout


def auth_env(token: str) -> dict:
    """the token as a git config header for the push alone (owner-only /proc/<pid>/environ), never in argv or a remote URL;
    os.environ no longer holds GITHUB_Token (main pops it), so git add/commit and the site's pre-commit hook never see it"""
    basic = base64.b64encode(f"x-access-token:{token}".encode()).decode()
    return {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "http.https://github.com/.extraheader", "GIT_CONFIG_VALUE_0": f"AUTHORIZATION: basic {basic}"}


def opt(argv: list[str], name: str) -> str | None:
    return argv[argv.index(name) + 1] if name in argv else None


def write_post(a: dict, folder: Path, wt: Path, pics: list[str], entry: str, update: bool = False) -> None:
    slug = a["slug"]
    out = wt / "public" / "blog" / slug
    out.mkdir(parents=True, exist_ok=True)
    for p in pics:
        run("ffmpeg", "-v", "error", "-y", "-i", str(folder / p), "-c:v", "libwebp", "-quality", str(WEBP_Q), str(out / Path(p).with_suffix(".webp").name))
    put = (lambda s: replace_post(s, entry, slug)) if update else (lambda s: add_post(s, entry, slug))
    blurb = str(a["body"].get("en", a["body"]["pl"]).get("description", "")) + (" Kamil's YouTube video goes with it." if a.get("youtube") else "")
    for rel, fn in ((POSTS, put), (SITEMAP, lambda s: add_sitemap(s, slug, a["date"])), (OG_SPEC, lambda s: add_og_page(s, slug)),
                    (BOT, lambda s: add_bot_post(s, slug, blurb)), *(() if update else ((BLOG_E2E, lambda s: set_newest(s, slug)),))):
        f = wt / rel
        f.write_text(fn(f.read_text(encoding="utf-8")), encoding="utf-8")
    prettier(wt, POSTS, OG_SPEC, BOT, BLOG_E2E)


def main(argv: list[str]) -> int:
    args = [x for i, x in enumerate(argv) if not x.startswith("--") and (i == 0 or argv[i - 1] not in ("--repo", "--words", "--remote"))]
    if len(args) != 1: print(__doc__); return 2
    folder = Path(args[0])
    repo = Path(opt(argv, "--repo") or REPO)
    words = opt(argv, "--words")
    remote = opt(argv, "--remote") or f"https://github.com/{GH_REPO}.git"
    w = Path(words) if words else None
    # an article on the ADR-0043 path (it has art_plan.json) goes through every blog gate: refs bands, pictures, slot
    bad = blog_ready.gates(folder, w)[0] if (folder / blog_art.PLAN).exists() else problems(folder, w)
    if bad: print("\n".join(bad)); sys.exit("article_check failed: fix the article first")
    a = json.loads((folder / "article.json").read_text(encoding="utf-8"))
    slug = a["slug"]
    update, no_video = "--update" in argv, "--no-video" in argv
    if not a.get("youtube") and not no_video:
        sys.exit('"youtube" is null: put the long\'s URL in (blog_ready.py fill), or publish the text now with --no-video and --update later')
    if a.get("youtube") and no_video: sys.exit('--no-video with "youtube" set: drop --no-video, the film goes in')
    if update and not a.get("youtube"): sys.exit("--update is for adding the film once it is up: blog_ready.py fill <url> first")
    pics = pictures(a)
    entry = ts_post(a, slug)
    if "--confirm" not in argv:
        print(f"dry run{' (update: the published post gets the film)' if update else ''}{' (no film yet)' if no_video else ''}: branch {'blog/' + slug + ('-video' if update else '')} on {GH_REPO}, {len(pics)} pictures -> public/blog/{slug}/*.webp, "
              f"{POSTS} +{entry.count(chr(10)) + 1} lines, {SITEMAP} +1 url, {OG_SPEC} +1 page, {BOT} + bot entry{"" if update else f", {BLOG_E2E} newest"}, prettier. Add --confirm to open the PR.")
        return 0
    token = take_token()
    if not token: sys.exit("GITHUB_Token not set: run through python3 ~/infisical/infisical_bridge.py run --secrets GITHUB_Token -- ...")
    tail = "-video" if update else ""  # the update gets its own branch: blog/<slug> was merged and may be deleted
    wt, branch = repo.parent / f"comfy-blog-{slug}{tail}", f"blog/{slug}{tail}"
    if wt.exists(): sys.exit(f"{wt} exists: a previous run left it (git -C {repo} worktree remove {wt})")
    run("git", "-C", str(repo), "fetch", "-q", "origin", BASE)
    run("git", "-C", str(repo), "worktree", "add", "-q", "-b", branch, str(wt), f"origin/{BASE}")
    if (repo / "node_modules").is_dir():  # the site's pre-commit (scripts/check-encoding.mjs) imports esbuild; ignored by the site's .gitignore
        (wt / "node_modules").symlink_to(repo / "node_modules")
    pushing = False
    try:  # until the push nothing left the laptop: a failure removes the worktree and the branch, the next run starts clean
        write_post(a, folder, wt, pics, entry, update)
        run("git", "add", "-A", cwd=wt)
        film = a.get("youtube") or "(film not up yet: the video follows in an update PR)"
        msg = f"feat(blog): {slug} video\n\nThe film {film} in the post's video slot." if update else f"feat(blog): {slug}\n\nArticle made from the film {film} by video-pipeline (article_check passed)."
        run("git", "commit", "-q", "-m", msg, cwd=wt)
        hooks = Path(run("git", "rev-parse", "--path-format=absolute", "--git-path", "hooks", cwd=wt).strip())
        # only our own quality hooks are trusted (the git-hooks folder of PG), nothing else under it: a temp dir there passed
        # as trusted (test failed when TMPDIR sat in that folder)
        # the hooks git runs on our side of a push, not only pre-push (security review 2026-11-07: reference-transaction);
        # the site's pre-commit runs with the token on a closed pipe, out of every environment (shed_token), so it may stay
        live = [h for h in PUSH_HOOKS if (hooks / h).is_file() and os.access(hooks / h, os.X_OK)]
        if live and hooks.resolve() != PG_HOOKS.resolve():
            sys.exit(f"{hooks}: the site's own {', '.join(live)} (a push hook would run with the token in its environment); read it, then push by hand")
        pushing = True
        run("git", "push", "-q", remote, f"{branch}:{branch}", cwd=wt, env=auth_env(token), token=token)
    except BaseException:
        if pushing:  # a push that timed out or failed may still have landed: keep the branch, say how to check
            print(f"push of {branch} failed or hung: check {GH_REPO} for the branch; worktree {wt} kept", file=sys.stderr)
            raise
        subprocess.run(["git", "-C", str(repo), "worktree", "remove", "--force", str(wt)], capture_output=True, check=False, timeout=TIMEOUT)
        subprocess.run(["git", "-C", str(repo), "branch", "-D", branch], capture_output=True, check=False, timeout=TIMEOUT)
        raise
    title = a["body"]["pl"]["title"]
    film = a.get("youtube") or "not up yet (the video embed follows in a second PR, publish_post.py --update)"
    pr = ["gh", "pr", "create", "--repo", GH_REPO, "--base", BASE, "--head", branch, "--title", (f"feat(blog): {title}" + (" (film)" if update else ""))[:120],
          "--body", f"Article made from the film: {film} (video-pipeline, article_check passed).\n\nMerge = publish (Vercel deploys main)."]
    try:
        r = subprocess.run(pr, cwd=wt, env={**os.environ, "GH_TOKEN": token}, capture_output=True, text=True, check=False, timeout=TIMEOUT)
        failed = f"rc {r.returncode}\n{redact(r.stderr[-800:], token)}" if r.returncode else ""
    except subprocess.TimeoutExpired:
        r, failed = None, f"no answer in {TIMEOUT} s"
    if failed or r is None:
        sys.exit(f"gh pr create: {failed}\nbranch {branch} is pushed; open the PR by hand from {wt}, then: git -C {repo} worktree remove {wt} && git -C {repo} branch -D {branch}")
    print(f"PR: {r.stdout.strip()}  (worktree {wt}; remove it after the merge)")
    return 0


if __name__ == "__main__":
    shed_token(sys.argv[1:])
    sys.exit(main(sys.argv[1:]))
