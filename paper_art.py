"""paper_art.py: the house look of a short's own drawings (NOTES_LOG 131, orchestrator "ROOT CAUSE: every gen.py is copied
from the previous short"): 6 px ink outline, flat fill, a darker copy shifted down-right as the thickness, a soft floor
shadow (the look of gfx/prop_art.mjs), plus the one recurring character, the robot that stands for "AI". A short's art.py
imports these and draws its OWN pictures for its own thoughts (ideas.md); no drawing of a thought lives here, so the next
short cannot take one off the shelf. Every drawing function returns one <svg> for a scene prop's inline "svg"."""
INK = "#16181d"
S = f'stroke="{INK}" stroke-width="6" stroke-linejoin="round" stroke-linecap="round"'
MOTIF = 'data-motif="robot"'  # the mark of the recurring character in a drawing's svg (film_check motif_share)
S4 = f'stroke="{INK}" stroke-width="4" stroke-linejoin="round" stroke-linecap="round"'


def svg(vb: str, body: str) -> str:
    """vb = the box of the drawing itself, tight: the prop's "w" is then the width of what is seen"""
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" width="100%">{body}</svg>'


def solid(d: str, face: str, side: str, dx: int = 7, dy: int = 9) -> str:
    return f'<path d="{d}" fill="{side}" {S} transform="translate({dx} {dy})"/><path d="{d}" fill="{face}" {S}/>'


def shadow(cx: float, cy: float, rx: float) -> str:
    return f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{rx * 0.16:.1f}" fill="{INK}" opacity=".14"/>'


def rrect(x: float, y: float, w: float, h: float, r: float) -> str:
    return (f"M{x + r} {y} H{x + w - r} Q{x + w} {y} {x + w} {y + r} V{y + h - r} Q{x + w} {y + h} {x + w - r} {y + h} "
            f"H{x + r} Q{x} {y + h} {x} {y + h - r} V{y + r} Q{x} {y} {x + r} {y} Z")


def head(x: float, y: float, face: str = "#dfe7f2", side: str = "#93a6c2", eyes: str = "open", mouth: str = "flat", glasses: bool = False) -> str:
    """a robot head 200 x 170 with its top-left at x, y (antenna above); the antenna ball carries data-motif="robot", so
    film_check motif_share can count how much of a short is this one character (Kamil 2026-12-05)"""
    b = f'<path d="M{x + 100} {y} L{x + 100} {y - 34}" {S}/><circle cx="{x + 100}" cy="{y - 44}" r="13" fill="#ff8a3d" {S} {MOTIF}/>'
    b += solid(rrect(x, y, 200, 170, 38), face, side)
    b += f'<path d="{rrect(x - 22, y + 62, 22, 50, 8)}" fill="{side}" {S}/><path d="{rrect(x + 200, y + 62, 22, 50, 8)}" fill="{side}" {S}/>'
    ex, ey = x + 62, y + 70
    if eyes == "open":
        b += f'<circle cx="{ex}" cy="{ey}" r="19" fill="#fff" {S}/><circle cx="{ex + 76}" cy="{ey}" r="19" fill="#fff" {S}/>'
        b += f'<circle cx="{ex + 4}" cy="{ey + 2}" r="8" fill="{INK}"/><circle cx="{ex + 80}" cy="{ey + 2}" r="8" fill="{INK}"/>'
    elif eyes == "happy":
        b += f'<path d="M{ex - 18} {ey + 6} Q{ex} {ey - 22} {ex + 18} {ey + 6}" fill="none" {S}/><path d="M{ex + 58} {ey + 6} Q{ex + 76} {ey - 22} {ex + 94} {ey + 6}" fill="none" {S}/>'
    if glasses:
        b += f'<circle cx="{ex}" cy="{ey}" r="29" fill="none" {S}/><circle cx="{ex + 76}" cy="{ey}" r="29" fill="none" {S}/><path d="M{ex + 29} {ey} L{ex + 47} {ey}" {S}/>'
    mx, my = x + 100, y + 128
    b += {"flat": f'<path d="M{mx - 30} {my} L{mx + 30} {my}" {S}/>',
          "smile": f'<path d="M{mx - 34} {my - 8} Q{mx} {my + 22} {mx + 34} {my - 8}" fill="none" {S}/>',
          "o": f'<ellipse cx="{mx}" cy="{my}" rx="13" ry="11" fill="{INK}"/>'}[mouth]
    return b


def body(x: float, y: float, face: str = "#c9d5e6", side: str = "#93a6c2") -> str:
    """a small torso under a head at x, y (same x as the head)"""
    return f'<path d="M{x + 86} {y + 170} L{x + 86} {y + 190} M{x + 114} {y + 170} L{x + 114} {y + 190}" {S}/>' + solid(rrect(x + 30, y + 188, 140, 96, 26), face, side)
