"""Draws my GitHub profile: an ice core of every commit in my public projects.

    python3 core/draw.py                      # ask GitHub (needs GITHUB_TOKEN), then draw
    python3 core/draw.py --from history.json  # draw from a saved answer

The newest commit is at the top and the oldest at the bottom. Each commit is one stripe of ice, and its colour
is the project, nothing else. The grey trace beside it is how many lines it changed, on a log scale. Each project
is a window with the same colour down its edge, hung off a stretch of its own stripes. The snowflake is grown from the same commits, one arm per project.

Every repo is read before anything is written, so when GitHub does not answer the last drawing stays. The
same commits always give the same drawing, so a quiet week changes nothing. Standard library only.
glyphs.json holds the lettering as outlines (Rubik and JetBrains Mono, SIL Open Font License), because
GitHub does not load fonts inside images. art.json holds the small picture in each window.
"""
import json, math, os, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

HERE = Path(__file__).parent
OWNER = "parsaj-dev"
PROJECTS, TYPE, ART = (json.loads((HERE / f).read_text()) for f in ("projects.json", "glyphs.json", "art.json"))
QUERY = """query($o:String!,$r:String!,$a:String){repository(owner:$o,name:$r){defaultBranchRef{target{
... on Commit{history(first:100,after:$a){pageInfo{endCursor hasNextPage}
nodes{abbreviatedOid authoredDate additions deletions}}}}}}}"""
THEMES = {
    "light": dict(bg="#F4F8FC", ink="#16222F", soft="#52667A", line="#C6D4E2", pink="#C2417F", ring=("#5277C3", "#7EBAE4", "#E879B0"), sheen="#FFFFFF", deep="#1B3A5C",
                  nq="#1FB2C6", teamup="#2F62D6", demure="#9A6BE0", printpal="#EDB91E", sdcx="#1F8049", usage="#EE7A2E", history="#BF2F3C", pixel="#CC3F9A", sweet="#34424F", tray="#E3ECF5"),
    "dark": dict(bg="#101A26", ink="#E6F0FA", soft="#8FA5BB", line="#26384B", pink="#FBB1D8", ring=("#5277C3", "#7EBAE4", "#FBB1D8"), sheen="#FFFFFF", deep="#050B13",
                 nq="#45D3E3", teamup="#4A7DF5", demure="#B790F7", printpal="#F5CB45", sdcx="#4DB96A", usage="#F2853F", history="#DE4650", pixel="#E45FB9", sweet="#EAF0F6", tray="#0B131D"),
}
R, GAP = 18, 8  # rounding and gaps, the way my own desktop is set up


def history(repo):
    out, after = [], None
    while True:
        body = json.dumps({"query": QUERY, "variables": {"o": OWNER, "r": repo, "a": after}}).encode()
        req = urllib.request.Request("https://api.github.com/graphql", body, {
            "Authorization": f"bearer {os.environ['GITHUB_TOKEN']}", "User-Agent": "ice-core"})
        page = json.load(urllib.request.urlopen(req, timeout=30))["data"]["repository"]["defaultBranchRef"]["target"]["history"]
        out += [[c["authoredDate"], c["additions"] + c["deletions"], c["abbreviatedOid"]] for c in page["nodes"]]
        if not page["pageInfo"]["hasNextPage"]:
            return out
        after = page["pageInfo"]["endCursor"]


def day(iso, short=False):
    d = date.fromisoformat(iso[:10])
    return f"{d:%b} {d.year}" if short else f"{d.day} {d:%b} {d.year}"


def f1(v):
    return f"{v:.1f}".removesuffix(".0")


class Sheet:
    """One tall drawing, cut into strips so that each window can be its own link."""
    def __init__(self, w, t): self.w, self.t, self.parts = w, t, []

    def add(self, y0, y1, svg, glyphs=()): self.parts.append([y0, y1, svg, set(glyphs)])

    def width(self, font, s, size):
        g, k = TYPE[font]["glyphs"], TYPE[font]["kern"]
        return (sum(g[c][0] for c in s) + sum(k.get(a + b, 0) for a, b in zip(s, s[1:]))) * size / 1000

    def text(self, font, s, x, y, size, fill, at="start", cls=""):
        x -= {"start": 0, "middle": .5, "end": 1}[at] * self.width(font, s, size)
        g, k, cx, uses = TYPE[font]["glyphs"], TYPE[font]["kern"], 0, []
        for i, c in enumerate(s):
            if g[c][1]: uses.append(f'<use href="#{font[0].upper()}{ord(c)}" x="{cx}"/>')
            cx += g[c][0] + k.get(s[i:i + 2], 0)
        self.add(y - size, y + size * .3, f'<g{f" class={chr(34)}{cls}{chr(34)}" if cls else ""} transform="translate({f1(x)} {f1(y)}) scale({size / 1000:.4g})" fill="{fill}">{"".join(uses)}</g>', {(font, c) for c in s})
        return x + cx * size / 1000

    def lines(self, font, s, size, width):
        out = [""]
        for word in s.split():
            trial = f"{out[-1]} {word}".strip()
            if out[-1] and self.width(font, trial, size) > width: out.append(word)
            else: out[-1] = trial
        return out

    def wrap(self, font, s, x, y, size, fill, width, lead):
        ls = self.lines(font, s, size, width)
        while len(ls) > 1 and len(self.lines(font, s, size, width - 6)) == len(ls): width -= 6   # even lines, no lonely word
        ls = self.lines(font, s, size, width)
        for i, l in enumerate(ls): self.text(font, l, x, y + i * lead, size, fill)
        return y + (len(ls) - 1) * lead

    def window(self, x, y, w, h, beat):
        """A tiled window. The focus ring visits each one in turn."""
        t, cid = self.t, f"c{int(x)}_{int(y)}"
        ring = lambda i, r: f"M{x + i + r} {y + i}h{w - 2 * i - 2 * r}a{r} {r} 0 0 1 {r} {r}v{h - 2 * i - 2 * r}a{r} {r} 0 0 1 {-r} {r}h{-(w - 2 * i - 2 * r)}a{r} {r} 0 0 1 {-r} {-r}v{-(h - 2 * i - 2 * r)}a{r} {r} 0 0 1 {r} {-r}z"
        big = math.hypot(w, h) / 2 + 4
        self.add(y, y + h, f'<rect x="{x + .75}" y="{y + .75}" width="{w - 1.5}" height="{h - 1.5}" rx="{R}" fill="{t["bg"]}" stroke="{t["line"]}" stroke-width="1.5"/>'
                 f'<clipPath id="{cid}"><path d="{ring(0, R)}{ring(2.6, R - 2.6)}" clip-rule="evenodd"/></clipPath>'
                 f'<g clip-path="url(#{cid})"><g class="focus" style="animation-delay:{beat * 1.6 - .4:.1f}s"><circle class="turn" cx="{x + w / 2}" cy="{y + h / 2}" r="{f1(big)}" fill="url(#ring)" style="transform-origin:{x + w / 2}px {y + h / 2}px"/></g></g>')

    def strip(self, y0, y1, title, css, defs):
        kept = [p for p in self.parts if p[1] >= y0 and p[0] <= y1]
        glyphs = "".join(f'<path id="{f[0].upper()}{ord(c)}" d="{TYPE[f]["glyphs"][c][1]}"/>' for f, c in sorted(set().union(*(p[3] for p in kept))) if TYPE[f]["glyphs"][c][1])
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 {f1(y0)} {self.w} {f1(y1 - y0)}" width="{self.w}" height="{f1(y1 - y0)}" preserveAspectRatio="none" style="overflow:visible" role="img">'
                f'<title>{title}</title><style>{css}</style><defs>{glyphs}{defs}</defs>{"".join(p[2] for p in kept)}</svg>\n')


def flake(s, layers, cx, cy, r, phone):
    """A snow crystal with one arm for each of the six main projects. Along an arm runs that project's own life,
    first commit at the centre, latest at the tip. The more commits in a stretch, the longer its branches."""
    t = s.t
    order = ["natural-queries", "teamup", "demurecs", "printpal", "sdcx-keypad", "claude-usage"]
    main = sorted((l for l in layers if l["id"] in order), key=lambda l: order.index(l["id"]))
    arms, labels = "", []
    for i, l in enumerate(main):
        c, n, body = sorted(l["commits"]), len(l["commits"]), ""
        bins = [0] * 9
        for j in range(n): bins[min(8, int((date.fromisoformat(c[j][0][:10]) - date.fromisoformat(c[0][0][:10])).days / max(1, (date.fromisoformat(c[-1][0][:10]) - date.fromisoformat(c[0][0][:10])).days) * 9))] += 1
        top = max(bins)
        for j, b in enumerate(bins):
            y = r * (.26 + .08 * j); ln = min(y * .5, r * (.075 + .3 * math.sqrt(b / top)) * (1.12 - .06 * j))
            for side in (-1, 1):
                dx, dy = side * ln * .866, -ln * .5
                body += f"M0 {f1(-y)}l{f1(dx)} {f1(dy)}"
                if ln > r * .15:
                    for q in (.45, .72):
                        k = ln * .34 * (1.2 - q); body += f"M{f1(dx * q)} {f1(-y + dy * q)}v{f1(-k)}M{f1(dx * q)} {f1(-y + dy * q)}l{f1(side * k * .866)} {f1(k * .5)}"
        arms += f'<g transform="rotate({i * 60})" stroke="{t[l["hue"]]}"><path d="M0 0V{f1(-r)}" stroke-width="{f1(r * .038)}"/><path d="{body}" stroke-width="{f1(r * .023)}"/><path d="M0 {f1(-r * .1)}V{f1(-r * .97)}" stroke="{t["sheen"]}" stroke-opacity=".5" stroke-width="{f1(r * .009)}"/></g>'
        labels.append((i, l))
    hexa = lambda q: "M" + "L".join(f"{f1(q * math.sin(math.radians(a)))} {f1(-q * math.cos(math.radians(a)))}" for a in range(0, 360, 60)) + "z"
    s.add(cy - r - 30, cy + r + 30, f'<g transform="translate({cx} {cy})"><g class="flake" fill="none" stroke-linecap="round" stroke-linejoin="round">'
          f'<path d="{hexa(r * .84)}" fill="{t["nq"]}" fill-opacity=".05" stroke="{t["nq"]}" stroke-opacity=".22" stroke-width="1"/><path d="{hexa(r * .56)}" fill="{t["teamup"]}" fill-opacity=".07" stroke="{t["teamup"]}" stroke-opacity=".28" stroke-width="1"/><path d="{hexa(r * .3)}" fill="{t["demure"]}" fill-opacity=".12" stroke="{t["demure"]}" stroke-opacity=".35" stroke-width="1"/>{arms}'
          f'<path d="{hexa(r * .17)}{hexa(r * .09)}" stroke="{t["ink"]}" stroke-opacity=".7" stroke-width="{f1(r * .016)}"/></g></g>')
    size = 14 if phone else 11.5
    for i, l in labels:
        a = math.radians(i * 60); lx, ly = cx + r * math.sin(a), cy - r * math.cos(a)
        name = l["name"].split(" dash")[0]; ly += {0: -13, 1: -24, 5: -20, 3: 13 + size}.get(i, 20 + size)
        s.text("body", name, lx, ly, size, t["ink"], "middle")


def draw(layers, theme, phone):
    t = THEMES[theme]; W = 400 if phone else 846
    s = Sheet(W, t); cuts = []
    commits = sorted(([*c, l] for l in layers for c in l["commits"]), key=lambda c: c[0], reverse=True)
    total, beat = len(commits), 0
    mono, soft, ink = (13, t["soft"], t["ink"]) if phone else (12, t["soft"], t["ink"])
    # the bar
    h = 44 if phone else 38
    s.add(0, h, f'<rect x=".75" y=".75" width="{W - 1.5}" height="{h - 1.5}" rx="{h / 2 - .75}" fill="{t["bg"]}" stroke="{t["line"]}" stroke-width="1.5"/>')
    n, bx = 6, 20
    s.add(0, h, "".join(f'<circle cx="{bx + i * 17}" cy="{h / 2}" r="4" fill="{t["line"]}"/>' for i in range(n)) + f'<g class="ws"><rect x="{bx - 9}" y="{h / 2 - 5}" width="18" height="10" rx="5" fill="{t["pink"]}"/></g>')
    if phone: s.text("mono", f"{total} commits", W - 18, h / 2 + 4.6, mono, ink, "end")
    else:
        s.text("mono", f"{total} commits, last one {day(commits[0][0])}", W / 2, h / 2 + 4.3, mono, ink, "middle")
        s.text("mono", "NixOS  Hyprland", W - 18, h / 2 + 4.3, mono, soft, "end")
    # the terminal with my name, and the snowflake
    y0 = h + GAP; tw, th = (W, 404) if phone else (504, 384)
    s.window(0, y0, tw, th, beat); beat += 1
    x, y = 24, y0 + 40
    def prompt(y, cmd): s.text("mono", "~", x, y, mono + 1, t["teamup"]); s.text("mono", "❯", x + 14, y, mono + 1, t["pink"]); return s.text("mono", cmd, x + 32, y, mono + 1, ink)
    prompt(y, "whoami"); big = min(80, (tw - 50) / s.width("title", "Parsa Jafari", 1))
    s.text("title", "Parsa Jafari", x - 3, y + big * .98, big, ink)
    y += big * .98 + (36 if phone else 38); s.text("body", "Software developer in Calgary.", x, y, 20 if phone else 19, ink)
    y = s.wrap("body", "I build web products end to end and keep them running after launch.", x, y + 27, 20 if phone else 19, ink, tw - 48, 27)
    y += 36; prompt(y, "cat stack"); y += 25
    y = s.wrap("body", "TypeScript, React, Python, SQL. Deploys on Azure, AWS and Cloudflare.", x, y, 17 if phone else 15.5, soft, tw - 44, 23)
    y += 32; prompt(y, "cat desk"); y += 25
    s.wrap("body", "NixOS and Hyprland, with my own forks of the tools I use every day.", x, y, 17 if phone else 15.5, soft, tw - 44, 23)
    fx, fy, fw, fh = (0, y0 + th + GAP, W, 384) if phone else (tw + GAP, y0, W - tw - GAP, th)
    s.window(fx, fy, fw, fh, beat); beat += 1
    s.text("mono", "flake.svg", fx + 20, fy + 27, mono, soft)
    if phone: flake(s, layers, fx + fw / 2, fy + fh / 2 + 8, 134, True)
    else: flake(s, layers, fx + fw / 2, fy + fh / 2 + 8, 128, False)
    top = fy + fh + GAP / 2; cuts += [("bar", 0, h + GAP / 2, "Status bar"), ("hero", h + GAP / 2, top, "Parsa Jafari, software developer in Calgary")]
    # how to read it, right above the core
    y = top + GAP / 2 + (34 if phone else 36); ks, kl, kf = (20, 27, 15.5) if phone else (19, 26, 13)
    mark = len(s.parts)
    y = s.wrap("title", "Each stripe in the core below is one commit. Its colour is the project.", 24, y, ks, ink, W - 48, kl) + (32 if phone else 30)
    kx = 24
    for l in layers:
        wide = 27 + s.width("body", l["name"], kf)
        if kx + wide > W - 20: kx = 24; y += 27 if phone else 25
        s.add(y - 11, y + 1, f'<rect x="{f1(kx)}" y="{f1(y - 10.5)}" width="20" height="11" rx="2.5" fill="{t[l["hue"]]}"/>')
        s.text("body", l["name"], kx + 27, y, kf, ink); kx += wide + (18 if phone else 22)
    y += 30; s.wrap("body", "Newest at the top. The grey line beside it is how many lines each commit changed.", 24, y, 16 if phone else 14, soft, W - 48, 22)
    y += (22 if phone else 0) + 20; group = s.parts[mark:]; del s.parts[mark:]
    s.window(0, top + GAP / 2, W, y - top - GAP / 2, beat); beat += 1; s.parts += group
    cuts.append(("key", top, y + GAP / 2, "How to read the core: each stripe is one commit, its colour is the project")); top = y + GAP / 2
    # one window per project
    cw = 96 if phone else 250; px = cw + GAP; pw = W - px
    ns, fs, lead, pad = (25, 18.5, 24.5, 18) if phone else (23, 15.5, 21.5, 24)
    rows, y = [], top + GAP / 2
    for l in layers:
        art = ART.get(l.get("art"), {}).get(theme); aw = 0
        if phone:
            tl = len(s.lines("body", l["text"], fs, pw - 2 * pad)); nl = len(s.lines("title", l["name"], ns, pw - 2 * pad))
            ah = (pw - 2 * pad) * (art["h"] / art["w"]) if art else 0
            if l.get("art") == "nq": ah = 250
            hh = 40 + (nl - 1) * 29 + 26 + 30 + (tl - 1) * lead + 22 + (ah + 14 if art else 0)
        else:
            aw = (208 if l.get("art") == "nq" else 212) if art else 0; tl = len(s.lines("body", l["text"], fs, pw - 2 * pad - (aw + 14 if aw else 0)))
            hh = max((106 if art else 88) + (tl - 1) * lead, {"nq": 232}.get(l.get("art"), 150 if art else 0))
        rows.append((y, y + hh, art, aw)); y += hh + GAP
    bottom = y - GAP
    # the core itself: one long window beside them
    s.window(0, rows[0][0], cw, bottom - rows[0][0], 0); s.parts.pop()
    a, b = rows[0][0], bottom
    s.add(a, b, f'<rect x=".75" y="{a + .75}" width="{cw - 1.5}" height="{b - a - 1.5}" rx="{R}" fill="{t["bg"]}" stroke="{t["line"]}" stroke-width="1.5"/>')
    kx, kw, tx, tr = (12, 34, 50, 28) if phone else (76, 58, 142, 62)
    ka, kb = a + (22 if phone else 44), b - 22; sc = (kb - ka) / total
    if not phone:
        s.text("mono", "core.log", 20, a + 27, mono, soft)
        s.text("mono", "lines changed", tx, a + 24, 9.5, soft)
        for v, lab in ((1, "1"), (100, "100"), (10000, "10k")): s.text("mono", lab, tx + tr * math.log10(v) / 4.4, ka - 6, 8.5, soft, "middle" if v > 1 else "start")
    s.add(ka, kb, f'<rect x="{kx}" y="{ka}" width="{kw}" height="{kb - ka}" rx="7" fill="{t["tray"]}"/>')
    pts, where = [], {}
    for i, (when, size, oid, l) in enumerate(commits):
        yb = ka + i * sc; big = min(1, math.log10(max(1, size)) / 4.4)
        s.add(yb, yb + sc, f'<path d="M{kx} {yb:.2f}h{kw}v{sc + .3:.2f}h-{kw}z" fill="{t[l["hue"]]}" opacity="{1 if i % 2 else .86}"/>')
        pts.append((tx + tr * big, yb + sc / 2)); where.setdefault(l["id"], []).append(i)
    s.add(ka, kb, f'<rect x="{kx}" y="{ka}" width="{kw}" height="{kb - ka}" rx="7" fill="url(#ice)"/><rect x="{kx + kw * .16:.1f}" y="{ka + 6}" width="{kw * .07:.1f}" height="{kb - ka - 12}" rx="2" fill="{t["sheen"]}" opacity=".26"/>')
    for i in range(0, total - 1, 16):
        seg = pts[i:i + 17]; line = "L".join(f"{f1(p)} {f1(q)}" for p, q in seg)
        s.add(seg[0][1], seg[-1][1], f'<path d="M{tx} {f1(seg[0][1])}L{line}L{tx} {f1(seg[-1][1])}z" fill="{t["soft"]}" opacity=".14"/><path d="M{line}" fill="none" stroke="{t["soft"]}" stroke-width="1.15" stroke-linejoin="round"/>')
    if not phone:  # the age of the ice, wherever a month has room
        last, prev = -99, None
        for i, c in enumerate(commits):
            m = c[0][:7]
            if m != prev:
                yy = ka + i * sc
                if yy - last > 17: s.text("mono", day(c[0], True), kx - 9, yy + 9, 9.5, soft, "end"); s.add(yy, yy, f'<path d="M{kx - 6} {f1(yy)}h6" stroke="{soft}" stroke-width="1.2"/>'); last = yy
                prev = m
    # a line from each layer to its window
    for l, (r0, r1, art, aw) in zip(layers, rows):
        runs = []   # unbroken stretches of this project's stripes; the line starts at the longest, or the latest good one
        for i in where[l["id"]]:
            if runs and runs[-1][-1] == i - 1: runs[-1].append(i)
            else: runs.append([i])
        long = max(map(len, runs)); group = next(g for g in runs if len(g) >= (min(6, long) if l.get("at") == "latest" else long))
        g0, g1 = ka + group[0] * sc, ka + (group[-1] + 1) * sc; ya = (g0 + g1) / 2; yt = min(r1 - 20, r0 + 31); xa = kx + kw; lane = cw - (18 if phone else 40); c = t[l["hue"]]
        s.add(min(g0, yt) - 4, max(g1, yt) + 4, f'<path d="M{xa} {f1(ya)}H{lane}L{px + 2} {f1(yt)}" fill="none" stroke="{c}" stroke-width="{1.8 if phone else 2.2}"/><path d="M{xa + 2} {f1(g0 + .5)}V{f1(g1 - .5)}" stroke="{c}" stroke-width="4"/>')
    for l, (r0, r1, art, aw) in zip(layers, rows):
        mark = len(s.parts); s.window(px, r0, pw, r1 - r0, beat); beat += 1
        newest = l["tip"]; c = t[l["hue"]]
        s.add(r0, r1, f'<clipPath id="e{int(r0)}"><rect x="{px}" y="{f1(r0)}" width="{pw}" height="{f1(r1 - r0)}" rx="{R}"/></clipPath><rect x="{px}" y="{f1(r0)}" width="{9 if phone else 12}" height="{f1(r1 - r0)}" fill="{c}" clip-path="url(#e{int(r0)})"/>')
        y = r0 + 39
        if phone:
            y = s.wrap("title", l["name"], px + pad, y, ns, ink, pw - 2 * pad, 29)
            s.text("mono", f'{len(l["commits"])} commits, {day(newest[0])}', px + pad, y + 25, 13, soft); y += 25 + 30
        else:
            s.text("title", l["name"], px + pad, y, ns, ink)
            meta = f'{len(l["commits"])} commits   {day(newest[0])}   {newest[2]}'
            if art: s.text("mono", meta, px + pad, y + 22, 11, soft); y += 50
            else: s.text("mono", meta, W - 22, y - 1, 11, soft, "end"); y += 28
        y = s.wrap("body", l["text"], px + pad, y, fs, ink, pw - 2 * pad - (aw + 14 if aw else 0), lead)
        if art:
            if phone: k = (pw - 2 * pad) / art["w"]; ax, ay, bw, bh = px + pad, y + 18, pw - 2 * pad, (250 if l["art"] == "nq" else art["h"] * k)
            elif l["art"] == "nq": bw, bh = 208, r1 - r0 - 6; ax, ay, k = W - 3 - bw, r0 + 3, 1
            else: k = 212 / art["w"]; bw, bh = 212, art["h"] * k; ax, ay = W - 22 - bw, r0 + (r1 - r0 - bh) / 2
            cid = f"a{int(r0)}"
            s.add(ay, ay + bh, f'<clipPath id="{cid}"><rect x="{f1(ax)}" y="{f1(ay)}" width="{f1(bw)}" height="{f1(bh)}" rx="{15 if l["art"] == "nq" else 0}"/></clipPath><g clip-path="url(#{cid})"><g transform="translate({f1(ax)} {f1(ay)}) scale({k:.3f})">{art["body"]}</g></g>')
        group = s.parts[mark:]; del s.parts[mark:]   # the window opens as one piece
        s.add(r0, r1, f'<g class="open" style="transform-origin:{px + pw / 2}px {f1((r0 + r1) / 2)}px">' + "".join(p[2] for p in group) + "</g>", set().union(*(p[3] for p in group)))
        cuts.append((l["id"], r0 - GAP / 2, r1 + GAP / 2, l["name"]))
    # the last window
    y = bottom + GAP; hh = 104 if phone else 76
    s.window(0, y, W, hh, beat)
    x = 24; s.text("mono", "~", x, y + 33, mono + 1, t["teamup"]); s.text("mono", "❯", x + 14, y + 33, mono + 1, t["pink"])
    if phone: s.text("mono", "nix eval --raw \\", x + 32, y + 33, mono + 1, ink); e = s.text("mono", "github:parsaj-dev/parsaj-dev#core", x + 32, y + 55, mono + 1, ink); s.text("body", "The same core, printed in your terminal.", x, y + 84, 16, soft); cy = y + 55
    else: e = s.text("mono", "nix eval --raw github:parsaj-dev/parsaj-dev#core", x + 32, y + 33, mono + 1, ink); s.text("body", "Prints the same core in your terminal. No Nix? Click for the text.", x, y + 58, 15, soft); cy = y + 33
    s.add(cy - 12, cy + 3, f'<rect class="caret" x="{f1(e + 5)}" y="{f1(cy - 11)}" width="8" height="15" fill="{t["pink"]}"/>')
    cuts.append(("end", bottom + GAP / 2, y + hh, "The same core in your terminal"))
    cycle = (beat + 1) * 1.6
    base = (f"@keyframes focus{{0%,{100 / (beat + 1):.1f}%{{opacity:1}}{100 / (beat + 1) + 2:.1f}%,98%{{opacity:0}}100%{{opacity:1}}}}.focus{{opacity:0;animation:focus {cycle:.1f}s linear infinite}}"
            "@keyframes turn{to{transform:rotate(360deg)}}.turn{animation:turn 5s linear infinite}"
            "@keyframes open{from{transform:scale(.93);opacity:0}}.open{animation:open .55s cubic-bezier(.05,.9,.1,1.05) .1s backwards}"
            "@keyframes blink{50%{opacity:0}}.caret{animation:blink 1.1s steps(1) infinite}"
            "@keyframes ws{" + "".join(f"{i * 100 / 6 + (2.5 if i else 0):.1f}%,{(i + 1) * 100 / 6 - 2.5:.1f}%{{transform:translateX({i * 17}px)}}" for i in range(6)) + "to{transform:none}}.ws{animation:ws 18s ease-in-out infinite}"
            f"@keyframes grow{{from{{transform:scale(.2) rotate(-60deg);opacity:0}}}}@keyframes sway{{50%{{transform:rotate(3deg)}}}}.flake{{animation:grow 1.6s cubic-bezier(.05,.9,.1,1) backwards,sway 14s ease-in-out 1.6s infinite}}")
    rm = "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
    g = t["ring"]
    defs = (f'<linearGradient id="ring"><stop offset=".1" stop-color="{g[2]}"/><stop offset=".45" stop-color="{g[1]}"/><stop offset=".6" stop-color="{g[0]}"/><stop offset=".95" stop-color="{g[2]}"/></linearGradient>'
            f'<linearGradient id="ice"><stop stop-color="{t["deep"]}" stop-opacity=".16"/><stop offset=".2" stop-color="{t["sheen"]}" stop-opacity=".2"/><stop offset=".55" stop-color="{t["sheen"]}" stop-opacity="0"/><stop offset="1" stop-color="{t["deep"]}" stop-opacity=".22"/></linearGradient>')
    by_id = {l["id"]: l for l in layers}; out = {}
    for name, c0, c1, title in cuts:
        art = ART.get(by_id.get(name, {}).get("art"), {}).get(theme) or dict(css="", defs="")
        out[name] = s.strip(c0, c1, title, base + art["css"] + rm, defs + art["defs"])
    return out


def terminal(layers, plain=False):
    """The same core for a terminal, 80 columns wide: stripes, trace, and a window per project on a line from its layer.
    In colour each row holds two stripes (upper and lower half block). The plain one writes a letter per project instead."""
    commits = sorted(([*c, l] for l in layers for c in l["commits"]), key=lambda c: c[0], reverse=True)
    halves, rows = (1 if plain else 2), 5 * len(layers) - 1
    per = math.ceil(len(commits) / (rows * halves)); bins = [commits[i:i + per] for i in range(0, len(commits), per)]
    count = lambda b, l: sum(c[3] is l for c in b)
    face = [max(layers, key=lambda l: count(b, l)) for b in bins]   # a stripe takes the colour of most of its commits
    for l in layers:   # a small project still gets its best stripe
        if not any(f is l for f in face): face[max(range(len(bins)), key=lambda i: count(bins[i], l))] = l
    while len(face) % halves: face.append(None)
    deep = len(face) // halves; rows = max(rows, deep)
    rgb = lambda h, k=1: ";".join(str(round(v * k if k <= 1 else v + (255 - v) * (k - 1))) for v in bytes.fromhex(THEMES["dark"][h][1:]))
    grid = [[(" ", "")] * 80 for _ in range(rows)]
    def put(y, x, text, sgr=""):
        for i, ch in enumerate(text): grid[y][x + i] = (ch, sgr)
    core, trace, lanes, box = 9, 20, 24, 33; grey = "38;2;" + rgb("soft")
    shade, last, shown = (.6, .82, 1.4, 1.1, 1, 1, 1, .92, .78, .6), None, -9
    for y in range(deep):
        top, low = face[y * halves], face[y * halves + halves - 1]
        for i, k in enumerate(shade):
            put(y, core + i, top["mark"] if plain else "▀", "38;2;" + rgb(top["hue"], k) + (";48;2;" + rgb(low["hue"], k) if low else ""))
        part = [c for b in bins[y * halves:(y + 1) * halves] for c in b]
        size = sum(math.log10(max(1, c[1])) for c in part) / len(part) / 4.4   # the usual size here, on the log scale of the page
        n = min(32, max(1, round(size * 5 * 8))); put(y, trace, "█" * (n // 8) + (" ▏▎▍▌▋▊▉"[n % 8] if n % 8 else ""), "38;2;" + rgb("soft", .55))
        month = part[0][0][:7]
        if month != last and y - shown > 1: put(y, 0, day(part[0][0], True), grey); last, shown = month, y
    taps = []   # each line starts in the longest stretch of its own colour, or the latest good one
    rows_of = lambda l: [y for y in range(deep) if any(f is l for f in face[y * halves:(y + 1) * halves])]
    for i, l in sorted(enumerate(layers), key=lambda p: len(rows_of(p[1]))):   # the project with the fewest stripes picks first
        own, runs = rows_of(l), []
        free = [y for y in own if y not in [t[0] for t in taps]] or own
        for y in free:
            if runs and runs[-1][-1] == y - 1: runs[-1].append(y)
            else: runs.append([y])
        run = runs[0] if l.get("at") == "latest" else max(runs, key=len)
        y = run[len(run) // 2]; taps.append((y, y if i * 5 <= y < i * 5 + 4 else i * 5 + 1, l))   # level with its window: straight across
    for lane, (y0, y1, l) in enumerate(sorted(taps, key=lambda t: -t[0])):   # deepest first: this order crosses least
        c, x = "38;2;" + rgb(l["hue"]), lanes + lane
        for i in range(core + 10, x):
            if grid[y0][i][0] == " ": put(y0, i, "─", c)
        for y in range(min(y0, y1) + 1, max(y0, y1)): put(y, x, "│", c)
        for i in range(x + 1, box): put(y1, i, "─", c)
        put(y0, x, "─" if y0 == y1 else "╮" if y1 > y0 else "╯", c)
        if y0 != y1: put(y1, x, "╰" if y1 > y0 else "╭", c)
    for i, l in enumerate(layers):
        y, c, wide = i * 5, "38;2;" + rgb(l["hue"]), 80 - box
        put(y, box + 1, "─" * (wide - 2) + "╮", grey); put(y + 3, box + 1, "─" * (wide - 2) + "╯", grey)
        for q in range(4): put(y + q, box, l["mark"] if plain else "█", c)
        meta = f'{len(l["commits"])} commits'
        put(y + 1, box + 2, l["name"], "1"); put(y + 1, 78 - len(meta), meta, grey); put(y + 1, 79, "│", grey)
        put(y + 2, box + 2, f'github.com/{OWNER}/{l["repos"][0]}'[:45], grey); put(y + 2, 79, "│", grey)
    def line(cells):
        out, now = "", ""
        for ch, sgr in cells:
            if sgr != now and not plain: out += "\033[0m" + (f"\033[{sgr}m" if sgr else "")
            now = sgr; out += ch
        return out.rstrip() if plain or not now else out + "\033[0m"
    bold = (lambda t: t) if plain else (lambda t: f"\033[1m{t}\033[0m")
    how = f"Each row is {per} commits, and its letter is the project." if plain else f"Each stripe is {per} commits, and its colour is the project."
    return "\n".join(["", f"{bold('Parsa Jafari')}  software developer in Calgary", "I build web products end to end and keep them running after launch.", "",
                      f"{len(commits)} commits, newest at the top.", how, "The grey bars are how many lines they changed.", "",
                      *map(line, grid), "", "https://parsaj.dev   hi@parsaj.dev", ""]) + "\n"


def main():
    if "--from" in sys.argv: raw = json.loads(Path(sys.argv[sys.argv.index("--from") + 1]).read_text())
    else:
        repos = [r for p in PROJECTS for r in p["repos"]]
        with ThreadPoolExecutor(6) as pool: raw = dict(zip(repos, pool.map(history, repos)))
    layers = [dict(p, commits=sum((raw[r] for r in p["repos"]), []), tip=max(raw[p["repos"][0]] or [["", 0, ""]])) for p in PROJECTS]
    if not all(l["commits"] for l in layers): sys.exit("a repo came back empty: keeping the last drawing")
    files = {f"{part}{'-phone' if phone else ''}-{theme}.svg": svg for theme in THEMES for phone in (False, True) for part, svg in draw(layers, theme, phone).items()}
    (HERE / "img").mkdir(exist_ok=True)
    for f, svg in files.items(): (HERE / "img" / f).write_text(svg)
    (HERE / "core.ansi").write_text(terminal(layers)); (HERE / "core.txt").write_text(terminal(layers, plain=True))
    print(f"{sum(len(l['commits']) for l in layers)} commits, {len(files)} strips, {sum(map(len, files.values())) // 1024} KB")


if __name__ == "__main__":
    main()
