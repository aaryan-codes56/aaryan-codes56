#!/usr/bin/env python3
"""Build the README's header, skills, buttons and project images.

Only needed when the design or the project list changes. The daily chart is
separate: scripts/build_stats.py. Run it with:

    pip install pillow fonttools brotli
    python3 design/build.py

To add a project, put a 16:10 screenshot in design/shots, add it to
projects.json, then add its card to README.md. recount.webp and mizaaj.webp in
assets/work are screen recordings and are not made here.
"""

import base64
import io
import json
import pathlib
import re
from fontTools import subset
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent / "assets"
SHOTS = HERE / "shots"
GEIST = HERE / "geist.woff2"
PROJECTS = json.loads((HERE / "projects.json").read_text())
ICONS = json.loads((HERE / "icons.json").read_text())


# Returns a function that measures text at one font weight.
def measure(w):
    f = instantiateVariableFont(TTFont(GEIST), {"wght": w})
    cm, h, u = (f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm)
    return lambda s, size: sum((h[cm[ord(c)]][0] for c in s)) * size / u


width_500 = measure(500)
THEMES = {
    "dark": dict(
        field="#14181D",
        edge="#2B3037",
        ink="#F1EEE8",
        mute="#A3A7AE",
        acc="#D8C3A0",
        onacc="#121519",
        panel="#14181D",
        chip="#1D2229",
        chipl="#2F353D",
        shadow=".5",
    ),
    "light": dict(
        field="#F1E9DC",
        edge="#DFD3BF",
        ink="#1B1D21",
        mute="#5E5A52",
        acc="#96713A",
        onacc="#FFFFFF",
        panel="#FFFFFF",
        chip="#F6F8FA",
        chipl="#DDE2E7",
        shadow=".18",
    ),
}


def subset_font(ch):
    o = subset.Options()
    o.flavor = "woff2"
    o.layout_features = ["kern"]
    o.hinting = False
    o.name_IDs = []
    o.notdef_outline = False
    f = instantiateVariableFont(TTFont(GEIST), {"wght": (400, 600)})
    q = subset.Subsetter(o)
    q.populate(text=ch)
    q.subset(f)
    f.flavor = "woff2"
    b = io.BytesIO()
    f.save(b)
    return base64.b64encode(b.getvalue()).decode()


# Embeds only the letters an image uses, which keeps each SVG small.
def font_for(body):
    return subset_font("".join(re.findall(">([^<]+)<", body)))


FONT_600 = instantiateVariableFont(TTFont(GEIST), {"wght": 600})


# Turns text into a shape, for the buttons.
def outline(s, cx, y, size, fill):
    gs, cm, u = (FONT_600.getGlyphSet(), FONT_600.getBestCmap(), FONT_600["head"].unitsPerEm)
    k = size / u
    x = cx - sum((FONT_600["hmtx"][cm[ord(c)]][0] for c in s)) * k / 2
    d = ""
    for c in s:
        p = SVGPathPen(gs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
        gs[cm[ord(c)]].draw(TransformPen(p, (k, 0, 0, -k, x, y)))
        d += p.getCommands()
        x += FONT_600["hmtx"][cm[ord(c)]][0] * k
    return f'<path d="{d}" fill="{fill}"/>'


# Wraps a drawing with its font, styles and the reduced-motion rule.
def svg(w, h, label, css, body, t):
    FONT = font_for(body) if "<text" in body else None
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{label}">\n<style>{(f'@font-face{{font-family:G;src:url(data:font/woff2;base64,{FONT}) format("woff2");font-weight:400 600}}' if FONT else '')}\ntext{{font-family:G,ui-sans-serif,-apple-system,"Segoe UI",sans-serif;fill:{t['ink']}}}.m{{fill:{t['mute']}}}\n{css}\n@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>\n{body}</svg>"""


def shot(p):
    b = io.BytesIO()
    Image.open(SHOTS / p).convert("RGB").resize((540, 338), Image.LANCZOS).save(b, "WEBP", quality=50, method=6)
    return base64.b64encode(b.getvalue()).decode()


SCREENSHOTS = [shot(p["shot"]) for p in PROJECTS]


# The deck of project cards. It loops through every project in projects.json.
def header(n, t, ph=0):
    N = len(PROJECTS)
    D = 3.6
    T = N * D
    M = 0.75
    X, Y, CW, CH = (24, 222, 342, 214) if ph else (434, 66, 376, 235)
    VW, VH = (390, 484) if ph else (846, 350)
    css = []
    SL = [(0, 0, 1, 0), (0, -20, 0.93, 0.45), (0, -38, 0.86, 0.72)]

    def tf(s):
        x, y, k, _ = SL[s]
        return f"transform:translate({x}px,{y}px) scale({k})"

    b = "".join(
        (
            f'<image id="i{i}" width="{CW}" height="{CH}" href="data:image/webp;base64,{s}" clip-path="url(#r)"/>'
            for i, s in enumerate(SCREENSHOTS)
        )
    )
    b = f'<defs><clipPath id="r"><rect width="{CW}" height="{CH}" rx="9"/></clipPath>{b}</defs>'
    b += (
        f"""<rect x=".5" y=".5" width="{VW - 1}" height="{VH - 1}" rx="14" fill="{t['field']}" stroke="{t['edge']}"/>"""
    )
    cards = ""
    for j in range(N + 2, -1, -1):
        A = []
        B = []

        def at(s, op, slot, dim):
            A.append((s, f"{slot};opacity:{op}"))
            B.append((s, f"opacity:{dim}"))

        for k in range(N):
            s = j - k
            nx = s - 1
            t0 = k * D
            cur = (
                (1, tf(s), SL[s][3])
                if 0 <= s <= 2
                else (0, tf(2) if s > 2 else "transform:translate(430px,0px) scale(1)", SL[2][3] if s > 2 else 0)
            )
            new = (
                (1, tf(nx), SL[nx][3])
                if 0 <= nx <= 2
                else (0, tf(2) if nx > 2 else "transform:translate(430px,0px) scale(1)", SL[2][3] if nx > 2 else 0)
            )
            at(t0, cur[0], cur[1], cur[2])
            at(t0 + D - M, cur[0], cur[1], cur[2])
            at(t0 + D - 0.001 if k < N - 1 else T, 1 if s == 0 else new[0], new[1], new[2])
        ks = lambda L: "".join((f"{100 * s / T:.3f}%{{{c}}}" for s, c in L))
        css += [f"@keyframes c{j}{{{ks(A)}}}@keyframes d{j}{{{ks(B)}}}"]
        s = j
        st = f"{tf(s)};opacity:1" if s <= 2 else "opacity:0"
        dim = SL[s][3] if s <= 2 else 0
        cards += f"""<g transform="translate({X} {Y})"><g style="transform-origin:{CW / 2}px 0;{st};animation:c{j} {T}s cubic-bezier(.4,0,.2,1) infinite"><path d="M9 {CH}H{CW - 9}" stroke="#000" stroke-opacity="{t['shadow']}" stroke-width="7" stroke-linecap="round"/><use href="#i{j % N}"/><rect width="{CW}" height="{CH}" rx="9" fill="{t['field']}" style="opacity:{dim};animation:d{j} {T}s cubic-bezier(.4,0,.2,1) infinite"/><rect x=".5" y=".5" width="{CW - 1}" height="{CH - 1}" rx="8.5" fill="none" stroke="{t['edge']}"/></g></g>"""
    b += f'<clipPath id="q"><rect x="1" y="1" width="{VW - 2}" height="{VH - 2}" rx="13.5"/></clipPath><g clip-path="url(#q)">{cards}</g>'
    for i, p in enumerate(PROJECTS):
        a, z = (i * D, (i + 1) * D)
        f = (
            [(0, 1 if i == 0 else 0)]
            + ([(a - 0.2, 0), (a + 0.1, 1)] if i else [])
            + [(z - M, 1), (z - M + 0.3, 0)]
            + ([(T - 0.2, 0), (T, 1)] if i == 0 else [(T, 0)])
        )
        css.append(f"@keyframes n{i}{{" + "".join((f"{100 * s / T:.3f}%{{opacity:{o}}}" for s, o in f)) + "}")
        b += f"""<g style="opacity:{(1 if i == 0 else 0)};animation:n{i} {T}s linear infinite"><text x="{X}" y="{Y + CH + 28}" font-size="15" font-weight="600">{p['name']}</text><text class="m" x="{X + width_500(p['name'], 15) + 12:.0f}" y="{Y + CH + 28}" font-size="15">{p['line']}</text></g>"""
    css.append("@keyframes p{0%{transform:scale(1);opacity:.9}60%,100%{transform:scale(2.3);opacity:0}}")
    L = dict(x=24, y=58, s=35, l=17, g=23, o=164, f=14.5) if ph else dict(x=40, y=140, s=43, l=18, g=25, o=262, f=15)
    x, y = (L["x"], L["y"])
    a = y + (33 if ph else 38)
    cy = L["o"] - 5
    b += f"""<text x="{x}" y="{y}" font-size="{L['s']}" font-weight="600" letter-spacing="-1.3">Aaryan Krishna</text>\n<text class="m" x="{x + 1}" y="{a}" font-size="{L['l']}">I build full-stack products and</text><text class="m" x="{x + 1}" y="{a + L['g']}" font-size="{L['l']}">the AI systems behind them.</text>\n<circle cx="{x + 6}" cy="{cy}" r="4.5" fill="{t['acc']}"/><circle cx="{x + 6}" cy="{cy}" r="4.5" fill="none" stroke="{t['acc']}" style="transform-origin:{x + 6}px {cy}px;animation:p 3.5s ease-out infinite"/><text x="{x + 21}" y="{L['o']}" font-size="{L['f']}">Open to software, data and AI/ML internships</text>"""
    (OUT / f"header-{n}{('-phone' if ph else '')}.svg").write_text(
        svg(
            VW,
            VH,
            "Aaryan Krishna. I build full-stack products and the AI systems behind them. Open to software, data and AI/ML internships. Projects: "
            + ", ".join((p["name"] for p in PROJECTS))
            + ".",
            "\n".join(css),
            b,
            t,
        )
    )


SKILLS = [
    ("Languages", ["Python:python", "TypeScript:typescript", "JavaScript:javascript", "SQL", "Verilog"]),
    ("Frontend", ["React:react", "Next.js:nextjs", "Tailwind CSS:tailwind", "Framer Motion:framer"]),
    ("Backend", ["Node.js:node", "Express:express", "FastAPI:fastapi", "Stripe:stripe", "JWT auth:jwt"]),
    (
        "Data",
        [
            "PostgreSQL:postgresql",
            "MongoDB:mongodb",
            "MySQL:mysql",
            "Prisma:prisma",
            "Firebase:firebase",
            "Pandas:pandas",
            "NumPy:numpy",
            "Tableau:tableau",
            "Looker Studio:looker",
            "Excel:excel",
            "Selenium",
        ],
    ),
    (
        "AI and ML",
        [
            "PyTorch:pytorch",
            "LangGraph:langgraph",
            "Gemini:gemini",
            "OpenAI:openai",
            "scikit-learn:scikit",
            "RAG",
            "Hugging Face",
            "ONNX",
            "LoRA",
            "XGBoost",
            "LightGBM",
            "FAISS",
        ],
    ),
    (
        "Tools",
        ["Git:git", "GitHub Actions:github", "Vercel:vercel", "Playwright", "Vitest", "Wireshark"],
    ),
]


# The skills panel. Each row lights up in turn.
def skills(n, t, ph=0):
    VW, LX, RX = (390, 20, 372) if ph else (846, 160, 822)
    y = 18
    b = ""
    css = []
    C = 15
    N = len(SKILLS)
    for r, (a, items) in enumerate(SKILLS):
        x = LX
        y0 = y
        o = ""
        y += 36 if ph else 0
        for q, it in enumerate(items):
            nm, _, ic = it.partition(":")
            w = width_500(nm, 14.5) + 24 + (23 if ic else 0)
            if x + w > RX:
                x = LX
                y += 42
            o += f"""<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="34" rx="8" fill="{t['chip']}" stroke="{t['chipl']}"/>"""
            if ic:
                o += f'<path class="i{r}" style="animation-delay:{q * 0.07:.2f}s" transform="translate({x + 12:.1f} {y + 9}) scale(.667)" d="{ICONS[ic]}"/>'
            o += f'<text x="{x + 12 + (23 if ic else 0):.1f}" y="{y + 22.2}" font-size="14.5" font-weight="500">{nm}</text>'
            x += w + 8
        a0 = 100 * r / N
        a1 = 100 * (r + 1) / N
        off, on = (t["mute"], t["acc"])
        css.append(
            f"@keyframes r{r}{{0%,{max(0, a0 - 0.01):.2f}%{{fill:{off}}}{a0 + 3:.2f}%,{a1:.2f}%{{fill:{on}}}{(min(100, a1 + 4) if r < N - 1 else 100):.2f}%,100%{{fill:{off}}}}}.i{r}{{fill:{on};animation:r{r} {C}s linear infinite}}@keyframes l{r}{{0%,{max(0, a0 - 0.01):.2f}%{{opacity:0}}{a0 + 3:.2f}%,{a1:.2f}%{{opacity:1}}{(min(100, a1 + 4) if r < N - 1 else 100):.2f}%,100%{{opacity:0}}}}"
        )
        b += (
            f"""<text x="{(20 if ph else 28)}" y="{y0 + 22.5}" font-size="15" font-weight="600">{a}</text><rect x="0" y="{y0 + 5}" width="3" height="24" rx="1.5" fill="{t['acc']}" style="opacity:0;animation:l{r} {C}s linear infinite"/>"""
            + o
        )
        y += 34
        if r < N - 1:
            b += f"""<path d="M{(20 if ph else 28)} {y + 10.5}H{RX}" stroke="{(t['edge'] if n == 'dark' else '#E6EAEE')}"/>"""
            y += 21
    h = y + 18
    b = (
        f"""<rect x=".5" y=".5" width="{VW - 1}" height="{h - 1}" rx="14" fill="{t['panel']}" stroke="{(t['edge'] if n == 'dark' else '#D1D9E0')}"/>"""
        + b
    )
    (OUT / f"skills-{n}{('-phone' if ph else '')}.svg").write_text(
        svg(
            VW,
            h,
            "Skills. " + " ".join((f"{a}: {', '.join((i.split(':')[0] for i in it))}." for a, it in SKILLS)),
            "\n".join(css),
            b,
            t,
        )
    )


for n, t in THEMES.items():
    for ph in (0, 1):
        header(n, t, ph)
        skills(n, t, ph)
    for k, (tx, main, w) in {
        "portfolio": ("See my portfolio", 1, 158),
        "linkedin": ("LinkedIn", 0, 98),
        "leetcode": ("LeetCode", 0, 100),
        "email": ("Email me", 0, 98),
    }.items():
        fill = (t["acc"] if n == "dark" else "#1B1D21") if main else "#14181D" if n == "dark" else "#FFFFFF"
        fg = t["onacc"] if main else t["ink"]
        ln = fill if main else "#3A4048" if n == "dark" else "#C9D1D9"
        (OUT / f"button-{k}-{n}.svg").write_text(
            svg(
                w,
                40,
                tx,
                "",
                f'<rect x=".75" y=".75" width="{w - 1.5}" height="38.5" rx="9" fill="{fill}" stroke="{ln}" stroke-width="1.5"/>'
                + outline(tx, w / 2, 25.5, 15, fg),
                t,
            )
        )


def encode(im, w, q):
    b = io.BytesIO()
    im = im.convert("RGB")
    im.resize((w, round(im.height * w / im.width)), Image.LANCZOS).save(b, "WEBP", quality=q, method=6)
    return base64.b64encode(b.getvalue()).decode()


# A project image that scrolls or changes, in a rounded frame.
def moving(name, label, css, body):
    (OUT / "work" / f"{name}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 417" width="640" height="417" role="img" aria-label="{label}"><style>{css}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style><clipPath id="c"><rect width="640" height="400" rx="9"/></clipPath><g clip-path="url(#c)">{body}</g><rect x=".75" y=".75" width="638.5" height="398.5" rx="8.5" fill="none" stroke="#8b949e" stroke-opacity=".45" stroke-width="1.5"/></svg>'
    )


for k, (name, lab) in enumerate(
    [
        ("rexai", "Scrolling through the RexAI home page"),
        ("poppin", "Scrolling through the Poppin homepage"),
        ("amara", "Scrolling through the Amara home page"),
    ]
):
    im = Image.open(SHOTS / f"{name}-tall.webp")
    css = f".s{{animation:s 18s cubic-bezier(.6,0,.3,1) {2 + k * 3}s infinite}}@keyframes s{{0%,14%{{transform:translateY(0)}}26%,46%{{transform:translateY(-325px)}}58%,78%{{transform:translateY(-650px)}}92%,100%{{transform:translateY(0)}}}}"
    moving(
        name,
        lab,
        css,
        f"""<image class="s" width="640" height="1050" href="data:image/webp;base64,{encode(im, 560, 46 if name == 'poppin' else 54)}"/>""",
    )
FIRE_IMAGES = "".join(
    (
        f'<image width="640" height="400" class="f{i}" href="data:image/webp;base64,{encode(Image.open(SHOTS / x), 560, 50)}"/>'
        for i, x in enumerate(("firewild.webp", "firewild-2.webp", "firewild-3.webp"))
    )
)
moving(
    "firewild",
    "The fireWild demo comparing three predictions of the same fire",
    ".f1,.f2{opacity:0}.f1{animation:a 15s linear infinite}.f2{animation:b 15s linear infinite}@keyframes a{0%,32%{opacity:0}35%,66%{opacity:1}69%,100%{opacity:0}}@keyframes b{0%,64%{opacity:0}67%,97%{opacity:1}100%{opacity:0}}",
    FIRE_IMAGES,
)
# The letters and widths scripts/build_stats.py needs, so the daily run has nothing to install.
CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789 %.+#-"
width_600 = measure(600)
(HERE.parent / "scripts" / "chart_font.json").write_text(
    json.dumps(
        {
            "woff2": subset_font(CHARS),
            "widths": {k: {c: round(w(c, 1), 4) for c in CHARS} for k, w in (("500", width_500), ("600", width_600))},
        }
    )
    + "\n"
)
