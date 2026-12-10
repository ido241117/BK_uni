"""Chen-notation ERD model -> .drawio + .svg (same coordinates)."""
import math, html, sys, os

OX, OY = 370, 80          # global offset
CW = 7.6                   # approx px per char at 14px

nodes = {}                 # id -> dict
edges = []                 # dicts
texts = []                 # free labels
groups = []                # group frames, drawn first (bottom layer)


def tw(s):
    return len(s) * CW


def E(nid, x, y, weak=False, ref=False):
    """ref=True: entity of the other ERD, drawn only to attach relationships (grey fill, dashed border)."""
    nodes[nid] = dict(t='E', label=nid, x=x + OX, y=y + OY, w=max(150, tw(nid) * 1.2 + 40), h=52, weak=weak, ref=ref)


def G(title, x0, y0, x1, y1):
    """Group frame; coordinates are relative, as for E/R/A."""
    groups.append(dict(title=title, x=x0 + OX, y=y0 + OY, w=x1 - x0, h=y1 - y0))


def R(nid, x, y, ident=False, label=None):
    lab = label or nid
    nodes[nid] = dict(t='R', label=lab, x=x + OX, y=y + OY, w=max(150, tw(lab) + 70), h=76, ident=ident)


_ac = [0]


def A(parent, label, x, y, kind='n', absolute=False):
    _ac[0] += 1
    nid = f'a{_ac[0]}'
    if not absolute:
        x, y = x + OX, y + OY
    nodes[nid] = dict(t='A', label=label, x=x, y=y, w=max(70, tw(label) + 28), h=36, kind=kind)
    edges.append(dict(a=parent, b=nid, double=False, labels=[], wps=[]))
    return nid


def ring(parent, items, a0, a1, r, r2=None):
    """items: (label, kind) or (label, kind, [children]). Angles in degrees, 0 = east, 90 = south."""
    p = nodes[parent]
    n = len(items)
    for i, it in enumerate(items):
        ang = math.radians(a0 + (a1 - a0) * (i / (n - 1) if n > 1 else 0.5))
        x = p['x'] + r * math.cos(ang) * 1.35
        y = p['y'] + r * math.sin(ang)
        aid = A(parent, it[0], x, y, it[1], absolute=True)
        if len(it) > 2:
            kids = it[2]
            rr = r2 or r * 0.75
            m = len(kids)
            for j, k in enumerate(kids):
                da = (j - (m - 1) / 2) * 34
                kang = ang + math.radians(da)
                kx = x + rr * math.cos(kang) * 1.35
                ky = y + rr * math.sin(kang)
                A(aid, k, kx, ky, 'n', absolute=True)


def L(entity, rel, card=None, double=False, role=None, wps=()):
    labs = []
    if card:
        labs.append(card)
    if role:
        labs.append(role)
    edges.append(dict(a=entity, b=rel, double=double, labels=labs, card=card, role=role,
                      wps=[(x + OX, y + OY) for x, y in wps]))


def T(s, x, y, size=14, bold=False, italic=False, anchor='middle'):
    texts.append(dict(s=s, x=x + OX, y=y + OY, size=size, bold=bold, italic=italic, anchor=anchor))


# ---------------------------------------------------------------- SVG
def esc(s):
    return html.escape(s, quote=True)


def svg(path, W, H, title):
    o = []
    o.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
             f'font-family="Segoe UI, Arial, sans-serif" font-size="14">')
    o.append(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')
    if title:
        o.append(f'<text x="40" y="50" font-size="26" font-weight="700">{esc(title)}</text>')
    for g in groups:
        o.append(f'<rect x="{g["x"]:.0f}" y="{g["y"]:.0f}" width="{g["w"]:.0f}" height="{g["h"]:.0f}" rx="8" '
                 f'fill="#f8fafc" stroke="#64748b" stroke-width="1.6" stroke-dasharray="10,6"/>')
        o.append(f'<text x="{g["x"]+16:.0f}" y="{g["y"]+30:.0f}" font-size="20" font-weight="700" fill="#334155">{esc(g["title"])}</text>')
    # edges
    for e in edges:
        a, b = nodes[e['a']], nodes[e['b']]
        pts = [(a['x'], a['y'])] + e['wps'] + [(b['x'], b['y'])]
        d = ' '.join(f'{x:.1f},{y:.1f}' for x, y in pts)
        if e['double']:
            o.append(f'<polyline points="{d}" fill="none" stroke="#000" stroke-width="7"/>')
            o.append(f'<polyline points="{d}" fill="none" stroke="#fff" stroke-width="3"/>')
        else:
            o.append(f'<polyline points="{d}" fill="none" stroke="#000" stroke-width="1.4"/>')
    # shapes
    for nid, n in nodes.items():
        x, y, w, h = n['x'], n['y'], n['w'], n['h']
        if n['t'] == 'E' and n.get('ref'):
            o.append(f'<rect x="{x-w/2:.1f}" y="{y-h/2:.1f}" width="{w:.1f}" height="{h}" fill="#eeeeee" stroke="#000" stroke-width="1.4" stroke-dasharray="6,4"/>')
            o.append(f'<text x="{x:.1f}" y="{y+5:.1f}" text-anchor="middle" font-weight="700">{esc(n["label"])}</text>')
        elif n['t'] == 'E':
            o.append(f'<rect x="{x-w/2:.1f}" y="{y-h/2:.1f}" width="{w:.1f}" height="{h}" fill="#dbeafe" stroke="#000" stroke-width="1.6"/>')
            if n['weak']:
                o.append(f'<rect x="{x-w/2+5:.1f}" y="{y-h/2+5:.1f}" width="{w-10:.1f}" height="{h-10}" fill="none" stroke="#000" stroke-width="1.4"/>')
            o.append(f'<text x="{x:.1f}" y="{y+5:.1f}" text-anchor="middle" font-weight="700">{esc(n["label"])}</text>')
        elif n['t'] == 'R':
            pts = f'{x},{y-h/2} {x+w/2},{y} {x},{y+h/2} {x-w/2},{y}'
            o.append(f'<polygon points="{pts}" fill="#fef3c7" stroke="#000" stroke-width="1.6"/>')
            if n['ident']:
                k = 0.84
                pts = f'{x},{y-h/2*k} {x+w/2*k},{y} {x},{y+h/2*k} {x-w/2*k},{y}'
                o.append(f'<polygon points="{pts}" fill="none" stroke="#000" stroke-width="1.4"/>')
            o.append(f'<text x="{x:.1f}" y="{y+5:.1f}" text-anchor="middle" font-weight="700" font-size="13">{esc(n["label"])}</text>')
        else:
            k = n['kind']
            dash = ' stroke-dasharray="6,4"' if k == 'derived' else ''
            o.append(f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{w/2:.1f}" ry="{h/2}" fill="#ffffff" stroke="#000" stroke-width="1.3"{dash}/>')
            if k == 'multi':
                o.append(f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{w/2-4:.1f}" ry="{h/2-4}" fill="none" stroke="#000" stroke-width="1.2"/>')
            o.append(f'<text x="{x:.1f}" y="{y+5:.1f}" text-anchor="middle">{esc(n["label"])}</text>')
            if k in ('key', 'pkey'):
                lw = tw(n['label']) / 2
                da = ' stroke-dasharray="4,3"' if k == 'pkey' else ''
                o.append(f'<line x1="{x-lw:.1f}" y1="{y+9:.1f}" x2="{x+lw:.1f}" y2="{y+9:.1f}" stroke="#000" stroke-width="1.2"{da}/>')
    # edge labels (cardinality / role) on the entity-side segment
    for e in edges:
        if not e['labels']:
            continue
        a, b = nodes[e['a']], nodes[e['b']]
        p0 = (a['x'], a['y'])
        p1 = e['wps'][0] if e['wps'] else (b['x'], b['y'])
        if e['wps']:
            # label on the segment touching the relationship
            p0, p1 = e['wps'][-1], (b['x'], b['y'])
        mx, my = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        ln = math.hypot(dx, dy) or 1
        nx, ny = -dy / ln, dx / ln
        if e.get('card'):
            cx, cy = mx + nx * 16, my + ny * 16
            o.append(f'<text x="{cx:.1f}" y="{cy+6:.1f}" text-anchor="middle" font-weight="700" font-size="17" fill="#b91c1c">{esc(e["card"])}</text>')
        if e.get('role'):
            cx, cy = mx - nx * 18, my - ny * 18
            o.append(f'<text x="{cx:.1f}" y="{cy+5:.1f}" text-anchor="middle" font-style="italic" font-size="13" fill="#1d4ed8">{esc(e["role"])}</text>')
    for t in texts:
        st = (' font-weight="700"' if t['bold'] else '') + (' font-style="italic"' if t['italic'] else '')
        o.append(f'<text x="{t["x"]:.1f}" y="{t["y"]:.1f}" text-anchor="{t["anchor"]}" font-size="{t["size"]}"{st}>{esc(t["s"])}</text>')
    o.append('</svg>')
    open(path, 'w', encoding='utf-8').write('\n'.join(o))


# ---------------------------------------------------------------- draw.io
def drawio(path, W, H, title):
    c = ['<mxfile host="app.diagrams.net"><diagram name="ERD (Chen)" id="erd">',
         f'<mxGraphModel dx="{W}" dy="{H}" grid="0" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="{W}" pageHeight="{H}" math="0" shadow="0">',
         '<root><mxCell id="0"/><mxCell id="1" parent="0"/>']
    if title: c.append(f'<mxCell id="title" value="{esc(title)}" style="text;html=1;fontSize=26;fontStyle=1;align=left;verticalAlign=middle;" vertex="1" parent="1">'
             f'<mxGeometry x="40" y="20" width="1400" height="40" as="geometry"/></mxCell>')
    base = 'whiteSpace=wrap;html=1;strokeColor=#000000;fontColor=#000000;'
    ids = {}
    for i, g in enumerate(groups):
        st = ('rounded=1;arcSize=2;dashed=1;dashPattern=10 6;fillColor=#f8fafc;strokeColor=#64748b;'
              'verticalAlign=top;align=left;spacingLeft=14;spacingTop=6;fontStyle=1;fontSize=20;fontColor=#334155;html=1;')
        c.append(f'<mxCell id="g{i}" value="{esc(g["title"])}" style="{st}" vertex="1" parent="1">'
                 f'<mxGeometry x="{g["x"]:.0f}" y="{g["y"]:.0f}" width="{g["w"]:.0f}" height="{g["h"]:.0f}" as="geometry"/></mxCell>')
    for i, (nid, n) in enumerate(nodes.items()):
        did = f'n{i}'
        ids[nid] = did
        lab = esc(n['label'])
        if n['t'] == 'E':
            if n.get('ref'):
                st = base + 'fillColor=#eeeeee;fontStyle=1;dashed=1;rounded=0;'
            else:
                st = base + 'fillColor=#dbeafe;fontStyle=1;' + ('shape=ext;double=1;margin=5;' if n['weak'] else 'rounded=0;')
        elif n['t'] == 'R':
            st = base + 'rhombus;fillColor=#fef3c7;fontStyle=1;fontSize=12;' + ('double=1;' if n['ident'] else '')
        else:
            k = n['kind']
            st = base + 'ellipse;fillColor=#ffffff;'
            if k == 'multi':
                st += 'shape=doubleEllipse;'
            if k == 'derived':
                st += 'dashed=1;'
            if k == 'key':
                lab = esc(f'<u>{n["label"]}</u>')
            if k == 'pkey':
                lab = esc(f'<span style="border-bottom:1.5px dashed #000">{n["label"]}</span>')
        x, y = n['x'] - n['w'] / 2, n['y'] - n['h'] / 2
        c.append(f'<mxCell id="{did}" value="{lab}" style="{st}" vertex="1" parent="1">'
                 f'<mxGeometry x="{x:.0f}" y="{y:.0f}" width="{n["w"]:.0f}" height="{n["h"]}" as="geometry"/></mxCell>')
    for i, e in enumerate(edges):
        eid = f'e{i}'
        st = 'endArrow=none;html=1;rounded=0;strokeColor=#000000;' + ('shape=link;width=4;' if e['double'] else '')
        pts = ''
        if e['wps']:
            pts = '<Array as="points">' + ''.join(f'<mxPoint x="{x:.0f}" y="{y:.0f}"/>' for x, y in e['wps']) + '</Array>'
        c.append(f'<mxCell id="{eid}" style="{st}" edge="1" parent="1" source="{ids[e["a"]]}" target="{ids[e["b"]]}">'
                 f'<mxGeometry relative="1" as="geometry">{pts}</mxGeometry></mxCell>')
        pos = 0.45 if e['wps'] else 0
        if e.get('card'):
            c.append(f'<mxCell id="{eid}c" value="{esc(e["card"])}" style="edgeLabel;html=1;fontStyle=1;fontSize=16;fontColor=#b91c1c;labelBackgroundColor=none;" vertex="1" connectable="0" parent="{eid}">'
                     f'<mxGeometry x="{pos}" relative="1" as="geometry"><mxPoint x="0" y="-14" as="offset"/></mxGeometry></mxCell>')
        if e.get('role'):
            c.append(f'<mxCell id="{eid}r" value="{esc(e["role"])}" style="edgeLabel;html=1;fontStyle=2;fontSize=12;fontColor=#1d4ed8;labelBackgroundColor=none;" vertex="1" connectable="0" parent="{eid}">'
                     f'<mxGeometry x="{pos}" relative="1" as="geometry"><mxPoint x="0" y="14" as="offset"/></mxGeometry></mxCell>')
    for i, t in enumerate(texts):
        st = f'text;html=1;fontSize={t["size"]};align={"left" if t["anchor"]=="start" else "center"};verticalAlign=middle;fontColor=#000000;'
        st += 'fontStyle=' + str((1 if t['bold'] else 0) + (2 if t['italic'] else 0)) + ';'
        w = tw(t['s']) * t['size'] / 14 + 20
        x = t['x'] - (0 if t['anchor'] == 'start' else w / 2)
        c.append(f'<mxCell id="t{i}" value="{esc(t["s"])}" style="{st}" vertex="1" parent="1">'
                 f'<mxGeometry x="{x:.0f}" y="{t["y"]-18:.0f}" width="{w:.0f}" height="24" as="geometry"/></mxCell>')
    c.append('</root></mxGraphModel></diagram></mxfile>')
    open(path, 'w', encoding='utf-8').write('\n'.join(c))
