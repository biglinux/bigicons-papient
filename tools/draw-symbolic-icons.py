#!/usr/bin/env python3
"""Draw the big-* symbolic icons on Papirus's 16 px grid and write their 16 and 22 px files.

Usage: draw-symbolic-icons.py usr/share/icons/bigicons-papient

The SVG files are generated: change a glyph here and run the script again. It needs
python-shapely, and only to draw; the package ships the files it writes.

Papirus's 22 px symbolic icons are its 16 px glyph moved 3 px in, so each glyph is
drawn once at 16 and translated. Every shape ends as a filled path with
fill:currentColor and the ColorScheme-Text class, as in the theme's other symbolic
icons, which is what GTK recolours. A glyph's -filled variant marks a state that is
on or needs the person; the plain one is the state at rest.
"""

import math
import os
import sys

from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

Q = 16  # segments per quarter circle
W = 1.5  # contour of an outline glyph

HEADER = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="{s}" height="{s}" viewBox="0 0 {s} {s}" version="1.1">\n'
    " <defs>\n"
    '  <style id="current-color-scheme" type="text/css">\n'
    "   .ColorScheme-Text { color:#444444; } .ColorScheme-Highlight { color:#4285f4; } "
    ".ColorScheme-NeutralText { color:#ff9800; } .ColorScheme-PositiveText { color:#4caf50; } "
    ".ColorScheme-NegativeText { color:#f44336; }\n"
    "  </style>\n"
    " </defs>\n"
)


# ---- primitives (16 px grid, y down) -------------------------------------------------


def circle(cx, cy, r):
    return Point(cx, cy).buffer(r, quad_segs=Q)


def rrect(x, y, w, h, r=0):
    if r <= 0:
        return box(x, y, x + w, y + h)
    return box(x + r, y + r, x + w - r, y + h - r).buffer(r, quad_segs=Q)


def poly(*pts):
    return Polygon(pts)


def arc(cx, cy, r, a0, a1, n=None):
    """Points on a circle from angle a0 to a1 in degrees, clockwise on screen."""
    n = n or max(8, int(abs(a1 - a0) / 90 * Q * 2))
    return [
        (
            cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
            cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n)),
        )
        for i in range(n + 1)
    ]


def stroke(pts, w=2, cap="round", join="round"):
    return LineString(pts).buffer(w / 2, quad_segs=Q, cap_style=cap, join_style=join)


def sector(cx, cy, r, a0, a1):
    return Polygon([(cx, cy)] + arc(cx, cy, r, a0, a1))


def contour(shape, w=W):
    """The band of width w just inside the shape's edge."""
    return shape.difference(inside(shape, w))


def inside(shape, w=W):
    """The shape with its edge moved in by w."""
    return shape.buffer(-w, quad_segs=Q, join_style="mitre")


def soften(shape, r):
    """Round the convex corners of a polygon by r."""
    return shape.buffer(-r, join_style="mitre").buffer(r, quad_segs=Q)


def union(*shapes):
    return unary_union(shapes)


# ---- glyphs --------------------------------------------------------------------------
# Each glyph returns a list of (geometry, opacity) layers, drawn in order.

FAN_APEX = (8, 15)
FAN_R = 14
FAN_HALF = math.degrees(math.asin(7.5 / FAN_R))  # top corners land on x = 0.5 and 15.5


def fan(r=FAN_R):
    return sector(*FAN_APEX, r, -90 - FAN_HALF, -90 + FAN_HALF)


# The signal as a dot and three bands; level n lights the first n of them.
WIFI_BANDS = [(0, 4.25), (5.5, 7.5), (8.75, 10.75), (12, FAN_R)]


def band(r0, r1):
    return fan(r1) if r0 == 0 else fan(r1).difference(fan(r0))


def wifi(level, filled):
    """At rest the bands stand apart, lit ones in full ink; on, the lit part is one solid fan."""
    if filled:
        lit = fan(WIFI_BANDS[level - 1][1])
        return [(fan().difference(lit), 0.35), (lit, 1)]
    bands = [band(*b) for b in WIFI_BANDS]
    return [(union(*bands[level:]), 0.35), (union(*bands[:level]), 1)]


def wifi_with(badge, filled):
    body = fan() if filled else union(*(band(*b) for b in WIFI_BANDS))
    return [(union(body.difference(badge.buffer(1, quad_segs=Q)), badge), 1)]


def exclamation():
    return union(rrect(13.5, 7.5, 2, 5, 1), circle(14.5, 14.5, 1))


def person():
    head = circle(13, 9.75, 1.75)
    shoulders = circle(13, 16.75, 4).intersection(box(0, 0, 16, 15.75))
    return union(head, shoulders)


def wired(filled):
    # Three machines joined by cable. A plug or a socket front reads as a power
    # plug or a wall outlet at 16 px.
    boxes = [rrect(5, 0.5, 6, 5, 1), rrect(0.5, 10.5, 6, 5, 1), rrect(9.5, 10.5, 6, 5, 1)]
    links = union(
        rrect(7.25, 5, 1.5, 4),
        rrect(2.75, 7.5, 10.5, 1.5),
        rrect(2.75, 7.5, 1.5, 3.5),
        rrect(11.75, 7.5, 1.5, 3.5),
    )
    body = union(*boxes) if filled else union(*(contour(b) for b in boxes))
    return [(union(body, links), 1)]


def airplane(filled):
    half = [
        (8, 0.5),
        (9.1, 1.1),
        (9.75, 2.5),
        (9.75, 5),
        (15.5, 9),
        (15.5, 11.25),
        (9.75, 10),
        (9.75, 12),
        (12, 13.75),
        (12, 15.5),
        (8, 14.75),
    ]
    pts = half + [(16 - x, y) for x, y in reversed(half[1:-1])]
    plane = soften(Polygon(pts), 0.35)
    if filled:
        return [(plane, 1)]
    return [(contour(plane, 1.25), 1)]


def vpn(filled):
    shackle = stroke(arc(8, 4.25, 2.5, 180, 360), 1.5, cap="flat")
    shackle = union(shackle, rrect(4.75, 4.25, 1.5, 2.5), rrect(9.75, 4.25, 1.5, 2.5))
    body = rrect(3.5, 6, 9, 6, 1.5)
    keyhole = union(circle(8, 8.5, 1), rrect(7.5, 8.5, 1, 2))
    lock = union(shackle, body.difference(keyhole) if filled else contour(body))
    stem = rrect(7.25, 12, 1.5, 1.5)
    node = rrect(5.5, 13, 5, 2.5, 1)
    wires = union(rrect(0.5, 13.5, 4, 1.5, 0.75), rrect(11.5, 13.5, 4, 1.5, 0.75))
    return [(union(lock, stem, node, wires), 1)]


def phone_hotspot(filled):
    phone = rrect(1.5, 2, 7.5, 13, 1.5)
    home = rrect(4, 12.25, 2.5, 1, 0.5)
    waves = union(
        stroke(arc(9.5, 6.5, 2.75, -50, 50), 1.5),
        stroke(arc(9.5, 6.5, 5.25, -50, 50), 1.5),
    )
    waves = waves.difference(phone.buffer(1, quad_segs=Q))
    body = phone.difference(home) if filled else union(contour(phone), home)
    return [(union(body, waves), 1)]


def speaker(filled):
    cone = soften(
        poly((0.75, 5), (4, 5), (8, 1.5), (8, 14.5), (4, 11), (0.75, 11)), 0.5
    )
    return cone if filled else contour(cone)


def volume(level, filled):
    spk = speaker(filled)
    waves = [stroke(arc(8, 8, r, -55, 55), 1.5) for r in (2.75, 4.9, 7.05)[:level]]
    return [(union(spk, *waves), 1)]


def muted(filled):
    spk = speaker(filled)
    cross = union(
        stroke([(10.5, 5.5), (15, 10)], 1.75), stroke([(15, 5.5), (10.5, 10)], 1.75)
    )
    return [(union(spk, cross), 1)]


BATTERY = union(rrect(3, 2, 10, 13.5, 1.5), rrect(6, 0.5, 4, 2.5, 0.75))
BATTERY_IN = inside(rrect(3, 2, 10, 13.5, 1.5))  # 4.5..11.5 x 3.5..14


def battery(percent, filled):
    """At rest the charge is a bar inside the shell; on, it fills the shell solid."""
    top = 13 - 8.5 * percent / 100
    shell = BATTERY.difference(BATTERY_IN)
    if filled:
        charge = BATTERY_IN.intersection(box(0, top - 1, 16, 16)) if percent else None
        dim = BATTERY_IN if charge is None else BATTERY_IN.difference(charge)
        lit = shell if charge is None else union(shell, charge)
        return [(dim, 0.35), (lit, 1)]
    gauge = rrect(5.5, top, 5, 13 - top, 0.5) if percent else None
    return [(shell if gauge is None else union(shell, gauge), 1)]


def bolt():
    return soften(
        poly(
            (9.25, 3.75), (5.25, 9.5), (7.6, 9.5), (6.75, 13.75), (10.75, 8), (8.4, 8)
        ),
        0.2,
    )


def plug():
    prongs = union(rrect(6, 4.5, 1.25, 2.5, 0.5), rrect(8.75, 4.5, 1.25, 2.5, 0.5))
    head = rrect(5.25, 6.5, 5.5, 3.75, 1.25)
    cord = rrect(7.4, 10, 1.2, 3, 0)
    return union(prongs, head, cord)


def battery_with(mark, filled):
    shell = BATTERY.difference(BATTERY_IN)
    if filled:
        return [(BATTERY.difference(mark), 1)]
    return [(union(shell, mark), 1)]


def bell_shape():
    dome = union(
        circle(8, 7, 4.5).intersection(box(0, 0, 16, 7)),
        rrect(3.5, 7, 9, 3.5),
        poly((3.5, 10.5), (12.5, 10.5), (14.25, 12.25), (1.75, 12.25)),
        rrect(1.75, 11.5, 12.5, 1.75, 0.5),
    )
    knob = circle(8, 2, 1.25)
    return union(dome, knob)


def clapper():
    return circle(8, 14, 2).intersection(box(0, 14, 16, 16))


def bell(filled, notice=False, slashed=False):
    shape = bell_shape()
    body = shape if filled else contour(shape)
    glyph = union(body, clapper().difference(shape.buffer(0.75)))
    extra = []
    if notice:
        dot = circle(13.25, 2.75, 2.25)
        glyph = glyph.difference(dot.buffer(1, quad_segs=Q))
        extra.append(dot)
    if slashed:
        line = stroke([(1.75, 1.75), (14.25, 14.25)], 1.5)
        glyph = glyph.difference(line.buffer(1, quad_segs=Q))
        extra.append(line)
    return [(union(glyph, *extra), 1)]


# ---- session -------------------------------------------------------------------------


def session_lock():
    shackle = union(
        stroke(arc(8, 5, 3, 180, 360), 2, cap="flat"),
        rrect(4, 5, 2, 2.5),
        rrect(10, 5, 2, 2.5),
    )
    body = rrect(2.5, 7, 11, 8, 1.5)
    keyhole = union(circle(8, 10.25, 1.25), rrect(7.4, 10.25, 1.2, 2.5, 0.4))
    return [(union(shackle, body.difference(keyhole)), 1)]


def session_suspend():
    moon = circle(7.5, 8.5, 6.5).difference(circle(11.25, 4.75, 5.25))
    return [(soften(moon, 0.3), 1)]


def session_logout():
    door = union(
        stroke([(7, 2), (4, 2)], 2),
        stroke([(2, 4), (2, 12)], 2),
        stroke([(4, 14), (7, 14)], 2),
        contour(rrect(1, 1, 8, 14, 3), 2).intersection(box(0, 0, 4, 16)),
    )
    shaft = stroke([(6.5, 8), (13.5, 8)], 2)
    head = stroke([(11, 4.75), (14.25, 8), (11, 11.25)], 2)
    return [(union(door, shaft, head), 1)]


def session_restart():
    ring = stroke(arc(8, 8.5, 5.5, -60, 230), 2)
    x, y = arc(8, 8.5, 5.5, -60, -60, 1)[0]
    head = soften(poly((x - 0.25, y - 4.25), (x + 3, y + 0.9), (x - 2.6, y + 1.6)), 0.3)
    return [(union(ring, head), 1)]


def session_poweroff():
    ring = stroke(arc(8, 8.75, 5.75, -55, 235), 2)
    bar = stroke([(8, 1.5), (8, 8)], 2)
    return [(union(ring, bar), 1)]


# ---- menu categories -----------------------------------------------------------------


def globe(cx, cy, r, rim, line):
    """A globe in lines: its rim, the equator and one meridian."""
    edge = contour(circle(cx, cy, r), rim)
    rx = r * 0.48
    meridian = affinity.scale(circle(cx, cy, rx), 1, r / rx)
    meridian = meridian.difference(
        affinity.scale(circle(cx, cy, rx - line), 1, (r - line / 2) / (rx - line))
    )
    equator = rrect(cx - r, cy - line / 2, 2 * r, line)
    return union(edge, meridian, equator).intersection(circle(cx, cy, r))


def cat_internet():
    return [(globe(8, 8, 7, 2, 1.5), 1)]


def cat_webapps():
    # A browser window: a solid title band with an address field, tiles of apps below.
    frame = rrect(1, 1.5, 14, 13, 2)
    page = rrect(2.5, 6, 11, 7, 0.5)
    address = rrect(4.5, 3, 7, 1.5, 0.75)
    tiles = union(*(rrect(x, y, 4, 2.25, 0.5) for x in (3.5, 8.5) for y in (7, 10.25)))
    return [(union(frame.difference(union(page, address)), tiles), 1)]


def cat_work():
    handle = contour(rrect(5, 1, 6, 4.5, 1.5), 1.5).intersection(box(0, 0, 16, 4))
    case = rrect(1, 4, 14, 11, 2)
    seam = rrect(1, 8.5, 14, 1)
    clasp = rrect(6.5, 7.5, 3, 3, 0.75)
    gaps = union(seam, clasp.buffer(0.8)).difference(clasp)
    return [(union(handle, case.difference(gaps)), 1)]


def cat_photos():
    frame = rrect(1, 2, 14, 12, 2)
    window = rrect(2.5, 3.5, 11, 9, 0.75)
    hills = soften(
        poly((1.5, 13.5), (6.25, 7.5), (9, 11), (10.75, 9), (14.5, 13.5)), 0.3
    ).intersection(window.buffer(0.5))
    sun = circle(10.75, 6, 1.4)
    return [(union(frame.difference(window), hills, sun), 1)]


def cat_media():
    disc = circle(8, 8, 7)
    play = soften(poly((6, 4.6), (11.5, 8), (6, 11.4)), 0.4)
    return [(disc.difference(play), 1)]


def cat_games():
    pad = union(
        rrect(1, 4, 14, 7, 3.5),
        circle(4, 10.5, 3.25),
        circle(12, 10.5, 3.25),
    ).intersection(box(0, 0, 16, 14.5))
    pad = soften(pad, 0.5)
    dpad = union(rrect(3, 6.75, 4, 1.5, 0.3), rrect(4.25, 5.5, 1.5, 4, 0.3))
    buttons = union(circle(11, 6.6, 1), circle(12.6, 8.9, 1))
    return [(pad.difference(union(dpad, buttons)), 1)]


def cat_development():
    left = stroke([(5, 4), (1.5, 8), (5, 12)], 2, join="mitre")
    right = stroke([(11, 4), (14.5, 8), (11, 12)], 2, join="mitre")
    slash = stroke([(9.5, 2.5), (6.5, 13.5)], 2)
    return [(union(soften(left, 0.4), soften(right, 0.4), slash), 1)]


def cat_system():
    teeth = [
        affinity.rotate(rrect(6.75, 0.75, 2.5, 4, 0.5), k * 45, origin=(8, 8))
        for k in range(8)
    ]
    gear = union(circle(8, 8, 5.5), *teeth)
    return [(gear.difference(circle(8, 8, 2.25)), 1)]


def cat_home():
    house = soften(
        poly(
            (8, 1.25),
            (15.25, 8),
            (13.25, 8),
            (13.25, 14.75),
            (2.75, 14.75),
            (2.75, 8),
            (0.75, 8),
        ),
        0.45,
    )
    door = rrect(6.75, 10, 2.5, 5, 0.5)
    return [(house.difference(door), 1)]


def cat_all():
    tiles = [rrect(1 + 5 * i, 1 + 5 * j, 4, 4, 1) for i in range(3) for j in range(3)]
    return [(union(*tiles), 1)]


# ---- catalogue -----------------------------------------------------------------------


def both(name, draw):
    """An outline glyph for rest and a filled one for on or needs attention."""
    return {
        f"{name}-symbolic": lambda: draw(False),
        f"{name}-filled-symbolic": lambda: draw(True),
    }


STATUS = {}
for n in range(1, 5):
    STATUS.update(both(f"big-wifi-{n}", lambda f, n=n: wifi(n, f)))
STATUS.update(both("big-wifi-no-internet", lambda f: wifi_with(exclamation(), f)))
STATUS.update(both("big-wifi-sign-in", lambda f: wifi_with(person(), f)))
STATUS.update(both("big-wired", wired))
STATUS.update(both("big-airplane-mode", airplane))
STATUS.update(both("big-vpn", vpn))
STATUS.update(both("big-phone-hotspot", phone_hotspot))
for n in range(4):
    STATUS.update(both(f"big-volume-{n}", lambda f, n=n: volume(n, f)))
STATUS.update(both("big-volume-muted", muted))
for p in (0, 25, 50, 75, 100):
    STATUS.update(both(f"big-battery-{p}", lambda f, p=p: battery(p, f)))
STATUS.update(both("big-battery-charging", lambda f: battery_with(bolt(), f)))
STATUS.update(both("big-battery-plugged", lambda f: battery_with(plug(), f)))
STATUS.update(both("big-bell", lambda f: bell(f)))
STATUS.update(both("big-bell-notice", lambda f: bell(f, notice=True)))
STATUS.update(both("big-do-not-disturb", lambda f: bell(f, slashed=True)))

ACTIONS = {
    "big-lock-symbolic": session_lock,
    "big-suspend-symbolic": session_suspend,
    "big-log-out-symbolic": session_logout,
    "big-restart-symbolic": session_restart,
    "big-power-off-symbolic": session_poweroff,
}

CATEGORIES = {
    "big-category-internet-symbolic": cat_internet,
    "big-category-web-apps-symbolic": cat_webapps,
    "big-category-work-symbolic": cat_work,
    "big-category-photos-symbolic": cat_photos,
    "big-category-media-symbolic": cat_media,
    "big-category-games-symbolic": cat_games,
    "big-category-development-symbolic": cat_development,
    "big-category-system-symbolic": cat_system,
    "big-category-home-symbolic": cat_home,
    "big-category-all-symbolic": cat_all,
}


# ---- output --------------------------------------------------------------------------


def num(v):
    s = f"{v:.3f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def ring(coords, clockwise):
    pts = list(coords)[:-1]
    area = sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]))
    if (area > 0) != clockwise:  # y points down, so a positive area turns clockwise
        pts.reverse()
    head = f"M {num(pts[0][0])},{num(pts[0][1])}"
    return head + " " + " ".join(f"{num(x)},{num(y)}" for x, y in pts[1:]) + " Z"


def path_data(geom):
    geom = geom.simplify(0.004, preserve_topology=True)
    parts = []
    for p in getattr(geom, "geoms", [geom]):
        if p.is_empty or p.geom_type != "Polygon":
            continue
        # Holes turn against their outline, so the default nonzero rule cuts them out.
        parts.append(ring(p.exterior.coords, True))
        parts.extend(ring(i.coords, False) for i in p.interiors)
    return " ".join(parts)


def render(layers, size):
    out = [HEADER.replace("{s}", str(size))]
    shift = (size - 16) / 2
    for geom, opacity in layers:
        if geom.is_empty:  # a full level leaves nothing dim
            continue
        geom = affinity.translate(geom, shift, shift)
        style = (
            "fill:currentColor"
            if opacity == 1
            else f"opacity:{num(opacity)};fill:currentColor"
        )
        out.append(
            f' <path style="{style}" class="ColorScheme-Text" d="{path_data(geom)}"/>\n'
        )
    out.append("</svg>\n")
    return "".join(out)


def main():
    theme = sys.argv[1]
    for context, table in (
        ("status", STATUS),
        ("actions", ACTIONS),
        ("categories", CATEGORIES),
    ):
        for size in (16, 22):
            folder = os.path.join(theme, f"{size}x{size}", "symbolic", context)
            os.makedirs(folder, exist_ok=True)
            for name, draw in table.items():
                with open(
                    os.path.join(folder, name + ".svg"), "w", encoding="utf-8"
                ) as f:
                    f.write(render(draw(), size))
    print(len(STATUS) + len(ACTIONS) + len(CATEGORIES), "glyphs")


if __name__ == "__main__":
    main()
