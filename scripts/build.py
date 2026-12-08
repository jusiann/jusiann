#!/usr/bin/env python3
"""Render the profile README as one continuous animated SVG (light + dark): a drifting red dot-grid
and node web behind borderless sections, like the portfolio background.

Text lives in the constants below; GitHub numbers are fetched live.
Run locally:   GITHUB_TOKEN=$(gh auth token) python3 scripts/build.py
In CI:         .github/workflows/update-profile.yml runs it daily.

The previous terminal design is shelved in archive/terminal-crimson/.
"""

import json
import os
import urllib.request
from datetime import datetime, timezone
from html import escape
from pathlib import Path

LOGIN = 'jusiann'
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'assets'
PORTFOLIO = 'https://aidy-portfolio.vercel.app/'

W = 900
GRID = 36

THEMES = {
    'light': dict(card='#ffffff', bg='#f8fafc', border='#e2e8f0', text='#0f172a', muted='#64748b',
                  red='#c42b2b', redsoft='#fdeaea', redtext='#a31f1f', grid='#0f172a', gridop='.055',
                  empty='#e9edf2', chip='#f1f5f9'),
    'dark': dict(card='#0f131b', bg='#0b0e14', border='#1f2733', text='#e6e9ef', muted='#8b97a8',
                 red='#e5484d', redsoft='#2a1317', redtext='#ff8d90', grid='#e6e9ef', gridop='.05',
                 empty='#1a212d', chip='#151b26'),
}

EYEBROW = 'SOFTWARE DEVELOPER  ·  WEB, MOBILE & AI'
TAGLINES = [
    'Final-year Computer Engineering student in Istanbul.',
    'I ship full-stack products: web, mobile and AI agents.',
]

STACK = [
    ('WEB', ['React', 'Next.js', 'Vite', 'Tailwind', 'TypeScript']),
    ('MOBILE', ['React Native', 'Expo', 'SwiftUI']),
    ('BACKEND', ['Node.js', 'Express', 'NestJS', 'PostgreSQL', 'Docker']),
    ('AI', ['SBERT', 'pgvector']),
]
QUOTE = 'The model reads numbers, it never makes them.'

PROJECTS = [
    ('Kelebek Dental',
     'B2B dental e-commerce: Next.js storefront and admin panel, Express + PostgreSQL API, iyzico 3D Secure payments.',
     ['Next.js', 'TypeScript', 'PostgreSQL', 'Docker'], PORTFOLIO + 'projects'),
    ('Mind Wallet',
     'AI-powered financial decision and habit app. AI agents wrapped in a deterministic shell where code does the math.',
     ['React Native', 'Node.js', 'PostgreSQL'], 'https://github.com/jusiann/mind-wallet-mobile'),
    ('Resona',
     'Focus and relaxation app: pick a mood on a 4-axis pad, get a layered audio session.',
     ['Expo', 'TypeScript', 'Supabase', 'RevenueCat'], PORTFOLIO + 'projects'),
    ('EcoMatch',
     'TEKNOFEST 2026 team project matching industrial waste with raw-material needs via SBERT + pgvector. I built the backend.',
     ['NestJS', 'Prisma', 'PostgreSQL', 'pgvector'], PORTFOLIO + 'projects'),
]

EXPERIENCE = [
    ('AUG \u2013 SEP 2026', 'Peax \u00b7 Maslaking', 'Software intern. Built Resona, a focus and relaxation app, end to end.'),
    ('AUG \u2013 SEP 2025', 'Neferius.co', 'Software intern.'),
]
EDUCATION = [
    ('2023 \u2013 PRESENT', 'Istanbul Rumeli University', 'B.Sc. Computer Engineering, final year.'),
    ('2026', 'TEKNOFEST', 'Team VectorMatch, Zero Waste and Circular Economy category.'),
]

LINKS = [
    ('portfolio', 'Portfolio', PORTFOLIO, True),
    ('linkedin', 'LinkedIn', 'https://www.linkedin.com/in/adil-efe-023645294/', False),
    ('mail', 'Mail', 'mailto:adilefe257@gmail.com', False),
]


# ---------------------------------------------------------------- GitHub data

def graphql(query, variables, token):
    req = urllib.request.Request(
        'https://api.github.com/graphql',
        data=json.dumps({'query': query, 'variables': variables}).encode(),
        headers={'Authorization': f'bearer {token}', 'User-Agent': LOGIN},
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        body = json.load(res)
    if 'errors' in body:
        raise RuntimeError(body['errors'])
    return body['data']


def fetch_stats(token):
    data = graphql('''
        query($login: String!) {
          user(login: $login) {
            createdAt
            followers { totalCount }
            contributionsCollection { contributionCalendar { totalContributions weeks { contributionDays { contributionCount } } } }
            repositories(ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false, first: 100) {
              totalCount
              nodes {
                stargazerCount
                languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
                  edges { size node { name } }
                }
              }
            }
          }
        }''', {'login': LOGIN}, token)['user']

    langs = {}
    for repo in data['repositories']['nodes']:
        for edge in repo['languages']['edges']:
            langs[edge['node']['name']] = langs.get(edge['node']['name'], 0) + edge['size']

    commits = 0
    start = datetime.fromisoformat(data['createdAt'].replace('Z', '+00:00')).year
    for year in range(start, datetime.now(timezone.utc).year + 1):
        c = graphql('''
            query($login: String!, $from: DateTime!, $to: DateTime!) {
              user(login: $login) {
                contributionsCollection(from: $from, to: $to) {
                  totalCommitContributions restrictedContributionsCount
                }
              }
            }''', {'login': LOGIN, 'from': f'{year}-01-01T00:00:00Z', 'to': f'{year}-12-31T23:59:59Z'},
            token)['user']['contributionsCollection']
        commits += c['totalCommitContributions'] + c['restrictedContributionsCount']

    return {
        'repos': data['repositories']['totalCount'],
        'stars': sum(r['stargazerCount'] for r in data['repositories']['nodes']),
        'followers': data['followers']['totalCount'],
        'commits': commits,
        'contributions': data['contributionsCollection']['contributionCalendar']['totalContributions'],
        'languages': sorted(langs.items(), key=lambda kv: kv[1], reverse=True),
        'calendar': [[d['contributionCount'] for d in w['contributionDays']]
                     for w in data['contributionsCollection']['contributionCalendar']['weeks']],
    }


# ---------------------------------------------------------------- SVG helpers

def wrap(text, limit):
    lines, line = [], ''
    for word in text.split():
        if line and len(line) + 1 + len(word) > limit:
            lines.append(line)
            line = word
        else:
            line = f'{line} {word}'.strip()
    if line:
        lines.append(line)
    return lines


def chip_w(label, size=13):
    return round(len(label) * size * 0.58 + 26)


ICONS = json.loads((Path(__file__).resolve().parent / 'icons.json').read_text())
ICON_FOR = {
    'React': 'react', 'Next.js': 'nextdotjs', 'Vite': 'vite', 'Tailwind': 'tailwindcss', 'TypeScript': 'typescript',
    'React Native': 'react', 'Expo': 'expo', 'SwiftUI': 'swift', 'Node.js': 'nodedotjs', 'Express': 'express',
    'NestJS': 'nestjs', 'PostgreSQL': 'postgresql', 'Docker': 'docker', 'LangGraph': 'langgraph',
    'Gemini': 'googlegemini', 'SBERT': 'huggingface', 'pgvector': 'postgresql', 'Supabase': 'supabase',
    'RevenueCat': 'revenuecat', 'Prisma': 'prisma', 'Mail': 'gmail', 'GitHub': 'github',
}


def icon(name, x, y, size, color):
    """simple-icons glyph (24x24 viewBox) drawn at (x, y = top-left) in a single colour."""
    if name == 'linkedin':
        d = ('M5 1.5h14A3.5 3.5 0 0122.5 5v14a3.5 3.5 0 01-3.5 3.5H5A3.5 3.5 0 011.5 19V5A3.5 3.5 0 015 1.5z'
             'M7.4 5.2a1.7 1.7 0 100 3.4 1.7 1.7 0 000-3.4zM5.9 10h3v8.2h-3zM10.8 10h2.8v1.2c.5-.9 1.5-1.4 2.7-1.4 2.4 0 3.5 1.5 3.5 4.1v4.3h-3v-3.8c0-1.1-.4-1.8-1.4-1.8-1 0-1.6.7-1.6 1.8v3.8h-3z')
        return f'<path transform="translate({x} {y}) scale({size / 24:.3f})" d="{d}" fill="{color}" fill-rule="evenodd"/>'
    if name == 'globe':
        return (f'<g transform="translate({x} {y}) scale({size / 24:.3f})" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round">'
                f'<circle cx="12" cy="12" r="9.5"/><path d="M2.5 12h19M12 2.500c3 3 3 16.500 0 19M12 2.500c-3 3-3 16.500 0 19"/></g>')
    return f'<path transform="translate({x} {y}) scale({size / 24:.3f})" d="{ICONS[name]}" fill="{color}"/>'


def tech(x, y, labels, t, size=13, accent=False):
    """Row of 'icon + label' items. No capsules. y is the text baseline-ish centre. Returns svg and end x."""
    out, cx = [], x
    color = t['red'] if accent else t['text']
    for label in labels:
        key = ICON_FOR.get(label)
        w = 20 + 7 + round(len(label) * size * 0.56)
        if key:
            out.append(icon(key, cx, y - 9, 18, color))
        out.append(f'<text x="{cx + 27}" y="{y + 5}" font-size="{size}" style="fill:{color}">{escape(label)}</text>')
        cx += w + 22
    return ''.join(out), cx


def arrow(x, y, color, s=10):
    """Up-right arrow drawn as a path so it never depends on a font glyph."""
    return (f'<path d="M{x} {y + s}L{x + s} {y}M{x + 2} {y}H{x + s}V{y + s - 2}" fill="none" stroke="{color}" '
            f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>')


FONT = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Inter, Helvetica, Arial, sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"


def style(t):
    return f"""<style>
  text {{ font-family: {FONT}; fill: {t['text']}; }}
  .m {{ font-family: {MONO}; }}
  .mu {{ fill: {t['muted']}; }}
  .in {{ animation: up .8s cubic-bezier(.2,.7,.2,1) both; }}
  .pulse {{ transform-box: fill-box; transform-origin: center; animation: ping 3s ease-out infinite; }}
  @keyframes up {{ from {{ opacity: 0; transform: translateY(8px); }} }}
  @keyframes ping {{ 0% {{ transform: scale(.5); opacity: .7; }} 100% {{ transform: scale(3.2); opacity: 0; }} }}
  @media (prefers-reduced-motion: reduce) {{ .in, .pulse {{ animation: none; }} }}
</style>"""


def smooth(attr, start, delta, dur):
    return (f'<animate attributeName="{attr}" values="{start:.1f};{start + delta:.1f};{start:.1f}" dur="{dur}s" '
            f'repeatCount="indefinite" calcMode="spline" keyTimes="0;.5;1" keySplines=".45 0 .55 1;.45 0 .55 1"/>')


def background(t, h, seed=11):
    """Whole-page backdrop like the portfolio's crimson web: drifting glowing nodes joined by threads.
    No grid. Transparent, edges feathered."""
    def rnd():
        nonlocal seed
        seed = (seed * 1103515245 + 12345) % 2147483648
        return seed / 2147483648

    reach = 230
    nodes = []
    for _ in range(int(W * h / 30000)):
        nodes.append(dict(x=rnd() * W, y=rnd() * h, dx=(rnd() - .5) * 90, dy=(rnd() - .5) * 90,
                          dur=round(14 + rnd() * 12, 1), r=2 + rnd() * 2))
    lines, used = [], [0] * len(nodes)
    for i, a in enumerate(nodes):
        for j in range(i + 1, len(nodes)):
            b = nodes[j]
            d = ((a['x'] - b['x']) ** 2 + (a['y'] - b['y']) ** 2) ** .5
            if d < reach and used[i] < 4 and used[j] < 4:
                used[i] += 1
                used[j] += 1
                lines.append((a, b, d))
    thread = ''.join(
        f'<line x1="{a["x"]:.1f}" y1="{a["y"]:.1f}" x2="{b["x"]:.1f}" y2="{b["y"]:.1f}" stroke="{t["red"]}" '
        f'stroke-opacity="{.55 * (1 - d / reach):.2f}" stroke-width="1.3">'
        f'{smooth("x1", a["x"], a["dx"], a["dur"])}{smooth("y1", a["y"], a["dy"], a["dur"])}'
        f'{smooth("x2", b["x"], b["dx"], b["dur"])}{smooth("y2", b["y"], b["dy"], b["dur"])}</line>'
        for a, b, d in lines)
    glow = ''.join(
        f'<circle cx="{n["x"]:.1f}" cy="{n["y"]:.1f}" r="{n["r"] * 3.2:.1f}" fill="{t["red"]}" opacity=".16" filter="url(#soft)">'
        f'{smooth("cx", n["x"], n["dx"], n["dur"])}{smooth("cy", n["y"], n["dy"], n["dur"])}</circle>' for n in nodes)
    dots = ''.join(
        f'<circle cx="{n["x"]:.1f}" cy="{n["y"]:.1f}" r="{n["r"]:.1f}" fill="{t["red"]}" opacity=".85">'
        f'{smooth("cx", n["x"], n["dx"], n["dur"])}{smooth("cy", n["y"], n["dy"], n["dur"])}</circle>' for n in nodes)
    pulses = ''.join(
        f'<circle class="pulse" cx="{n["x"]:.1f}" cy="{n["y"]:.1f}" r="4" fill="{t["red"]}" style="animation-delay:{i * 1.1:.1f}s">'
        f'{smooth("cx", n["x"], n["dx"], n["dur"])}{smooth("cy", n["y"], n["dy"], n["dur"])}</circle>'
        for i, n in enumerate(nodes[::6]))
    return f"""<defs>
<filter id="soft" x="-100%" y="-100%" width="300%" height="300%"><feGaussianBlur stdDeviation="4"/></filter>
<filter id="feather" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="26"/></filter>
<mask id="fade"><rect x="46" y="40" width="{W - 92}" height="{h - 80}" rx="30" fill="#fff" filter="url(#feather)"/></mask>
</defs>
<g mask="url(#fade)">{thread}{glow}{dots}{pulses}</g>"""


def label(y, text, t, delay=0):
    return (f'<g class="in" style="animation-delay:{delay}s"><rect x="56" y="{y - 9}" width="18" height="2" fill="{t["red"]}"/>'
            f'<text class="m" x="84" y="{y - 4}" font-size="12" font-weight="700" letter-spacing="2" style="fill:{t["red"]}">{escape(text)}</text></g>')


def hero_section(t):
    out = [label(76, EYEBROW, t),
           f'<g class="in" style="animation-delay:.1s"><text x="54" y="170" font-size="76" font-weight="800" letter-spacing="-2.5">Adil <tspan style="fill:{t["red"]}">Efe</tspan></text></g>']
    for i, line in enumerate(TAGLINES):
        out.append(f'<g class="in" style="animation-delay:{.2 + i * .1}s"><text class="mu" x="56" y="{214 + i * 28}" font-size="18">{escape(line)}</text></g>')
    out.append('<g class="in" style="animation-delay:.45s"><text class="m mu" x="56" y="292" font-size="13">Istanbul, Türkiye</text></g>')
    return '\n'.join(out), 320


def stack_section(t):
    out = [label(40, 'STACK', t)]
    y = 66
    for row, (name, items) in enumerate(STACK):
        svg, _ = tech(150, y + 15, items, t)
        out.append(f'<g class="in" style="animation-delay:{.1 + row * .08}s"><text class="m mu" x="56" y="{y + 20}" font-size="12" letter-spacing="1.5">{name}</text>{svg}</g>')
        y += 44
    y += 22
    out.append(f'<g class="in" style="animation-delay:.55s"><rect x="56" y="{y - 14}" width="3" height="22" rx="1.5" fill="{t["red"]}"/>'
               f'<text class="mu" x="70" y="{y + 2}" font-size="15" font-style="italic">“{escape(QUOTE)}”</text></g>')
    return '\n'.join(out), y + 40


def journey_section(t):
    out = [label(40, 'EXPERIENCE', t),
           f'<g class="in"><rect x="480" y="31" width="18" height="2" fill="{t["red"]}"/>'
           f'<text class="m" x="508" y="36" font-size="12" font-weight="700" letter-spacing="2" style="fill:{t["red"]}">EDUCATION</text></g>']
    for col, entries in enumerate((EXPERIENCE, EDUCATION)):
        x0 = 56 + col * 424
        y = 74
        out.append(f'<rect x="{x0 + 3.25}" y="{y + 4}" width="1.5" height="{(len(entries) - 1) * 100}" fill="{t["border"]}"/>')
        for i, (date, title, desc) in enumerate(entries):
            out.append(f'<g class="in" style="animation-delay:{.1 + i * .1}s"><circle cx="{x0 + 4}" cy="{y + 4}" r="4.5" fill="{t["red"]}"/>'
                       f'<text class="m mu" x="{x0 + 24}" y="{y + 8}" font-size="11" letter-spacing="1.4">{date}</text>'
                       f'<text x="{x0 + 24}" y="{y + 32}" font-size="18" font-weight="700">{escape(title)}</text>')
            for k, line in enumerate(wrap(desc, 46)[:2]):
                out.append(f'<text class="mu" x="{x0 + 24}" y="{y + 54 + k * 19}" font-size="14">{escape(line)}</text>')
            out.append('</g>')
            y += 100
    return '\n'.join(out), 74 + 100 * 2


def projects_section(t):
    out = [label(40, 'FEATURED WORK', t)]
    for i, (title, desc, tags, _) in enumerate(PROJECTS):
        ox, oy = 56 + (i % 2) * 424, 70 + (i // 2) * 196
        d = i * .08
        out.append(f'<g class="in" style="animation-delay:{d}s"><rect x="{ox}" y="{oy}" width="3" height="158" rx="1.5" fill="{t["red"]}"/>'
                   f'<text class="m" x="{ox + 20}" y="{oy + 14}" font-size="12" font-weight="700" letter-spacing="2" style="fill:{t["red"]}">0{i + 1}</text>'
                   f'<text x="{ox + 20}" y="{oy + 48}" font-size="26" font-weight="800" letter-spacing="-.6">{escape(title)}</text></g>')
        for k, line in enumerate(wrap(desc, 50)[:3]):
            out.append(f'<g class="in" style="animation-delay:{d + .1}s"><text class="mu" x="{ox + 20}" y="{oy + 78 + k * 21}" font-size="14">{escape(line)}</text></g>')
        row, cx, seen = [], ox + 20, set()
        for tag in tags:
            key = ICON_FOR.get(tag)
            if not key or key in seen:
                continue
            seen.add(key)
            row.append(icon(key, cx, oy + 134, 22, t['muted']))
            cx += 36
        out.append(f'<g class="in" style="animation-delay:{d + .2}s">{"".join(row)}</g>')
    return '\n'.join(out), 70 + 196 * 2 + 10


def streaks(calendar):
    days = [c for week in calendar for c in week]
    tail = days[:-1] if days and days[-1] == 0 else days
    current = 0
    for c in reversed(tail):
        if not c:
            break
        current += 1
    longest = run = 0
    for c in days:
        run = run + 1 if c else 0
        longest = max(longest, run)
    return current, longest


def stats_section(stats, t):
    out = [label(40, 'GITHUB', t)]
    blocks = [('REPOSITORIES', stats['repos']), ('COMMITS', stats['commits']),
              ('CONTRIBUTIONS / YR', stats['contributions']), ('STARS', stats['stars'])]
    for i, (name, value) in enumerate(blocks):
        x = 56 + i * 205
        out.append(f'<g class="in" style="animation-delay:{.1 + i * .08}s"><text x="{x}" y="104" font-size="46" font-weight="800" letter-spacing="-1.5">{value:,}</text>'
                   f'<text class="m mu" x="{x}" y="128" font-size="11" letter-spacing="1.4">{name}</text></g>')

    total = sum(size for _, size in stats['languages']) or 1
    top = stats['languages'][:5]
    bx, bw, by = 56, W - 112, 160
    out.append(f'<clipPath id="bar"><rect x="{bx}" y="{by}" width="{bw}" height="10" rx="5"/></clipPath><g clip-path="url(#bar)" class="in" style="animation-delay:.35s">')
    cx = bx
    tones = [1, .72, .5, .34, .22]
    for i, (_, size) in enumerate(top):
        seg = bw * size / total
        out.append(f'<rect x="{cx:.1f}" y="{by}" width="{seg + .5:.1f}" height="10" fill="{t["red"]}" opacity="{tones[i]}"/>')
        cx += seg
    out.append(f'<rect x="{cx:.1f}" y="{by}" width="{bx + bw - cx:.1f}" height="10" fill="{t["empty"]}"/></g>')
    lx = 56
    for i, (name, size) in enumerate(top):
        text = f'{name} {size / total * 100:.0f}%'
        out.append(f'<g class="in" style="animation-delay:.4s"><circle cx="{lx + 5}" cy="200" r="5" fill="{t["red"]}" opacity="{tones[i]}"/>'
                   f'<text class="mu" x="{lx + 16}" y="205" font-size="13">{escape(text)}</text></g>')
        lx += 16 + len(text) * 7.4 + 22

    cur, longest = streaks(stats['calendar'])
    out.append(f'<text class="m mu" x="56" y="256" font-size="11" letter-spacing="1.4">ACTIVITY  ·  LAST 12 MONTHS  ·  STREAK {cur}d  ·  BEST {longest}d</text>')
    cell, gap, ox, oy = 11, 3.2, 56, 270
    shades = [(t['empty'], 1), (t['red'], .3), (t['red'], .55), (t['red'], 1)]
    cells = []
    for c, week in enumerate(stats['calendar'][-53:]):
        for r, n in enumerate(week):
            level = 0 if n == 0 else 1 if n <= 2 else 2 if n <= 5 else 3
            fill, op = shades[level]
            cells.append(f'<rect x="{ox + c * (cell + gap):.1f}" y="{oy + r * (cell + gap):.1f}" width="{cell}" height="{cell}" rx="2.5" fill="{fill}" opacity="{op}"/>')
    out.append(f'<g class="in" style="animation-delay:.5s">{"".join(cells)}</g>')
    return '\n'.join(out), 400


def page(stats, t, part='top'):
    sections, y = [], 0
    parts = {'top': (hero_section, stack_section),
             'bottom': (journey_section, projects_section, lambda tt: stats_section(stats, tt))}[part]
    for build in parts:
        body, h = build(t)
        sections.append(f'<g transform="translate(0 {y})">{body}</g>')
        y += h + 10
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{y}" viewBox="0 0 {W} {y}" role="img" aria-label="Adil Efe, software developer: web, mobile and AI. Stack, featured work and GitHub activity.">
{style(t)}
{background(t, y, 11 if part == 'top' else 23)}
{chr(10).join(sections)}
</svg>
"""


def button(key, text, primary, t):
    """Minimal link: icon + label + arrow, centred as one group. No capsule, no line."""
    w, h = 270, 48
    color = '#d93a3f'  # one crimson that reads on both light and dark pages
    glyph = {'portfolio': 'globe', 'linkedin': 'linkedin', 'mail': 'gmail'}[key]
    tw = len(text) * 9.4
    x = (w - (22 + 10 + tw + 8 + 11)) / 2
    body = (f'{icon(glyph, x, h / 2 - 11, 22, color)}'
            f'<text x="{x + 32:.1f}" y="{h / 2 + 5.8}" font-size="17" font-weight="700" style="fill:{color}">{escape(text)}</text>'
            f'{arrow(x + 32 + tw + 8, h / 2 - 6, color, 11)}')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{escape(text)}">'
            f'<style>text {{ font-family: {FONT}; }}</style>{body}</svg>\n')


def main():
    token = os.environ.get('GITHUB_TOKEN') or os.environ.get('GH_TOKEN')
    if not token:
        raise SystemExit('GITHUB_TOKEN is required')
    stats = fetch_stats(token)

    for theme, t in THEMES.items():
        folder = OUT / theme
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.glob('*.svg'):
            old.unlink()
        files = {'page-top': page(stats, t, 'top'), 'page-bottom': page(stats, t, 'bottom')}
        for name, svg in files.items():
            (folder / f'{name}.svg').write_text(svg, encoding='utf-8')
    for key, name, _, primary in LINKS:
        (OUT / f'btn-{key}.svg').write_text(button(key, name, primary, THEMES['light']), encoding='utf-8')
    print(json.dumps({k: v for k, v in stats.items() if k not in ('languages', 'calendar')}))


if __name__ == '__main__':
    main()
