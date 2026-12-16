"""Chen-notation ERD model -> black-and-white .svg (cropped to its content) and .drawio (same coordinates)."""
import math, html, sys, os

OX, OY = 370, 80          # global offset
FS = 1.3                   # font (and shape) scale against the 14px base
PS = 1.0                   # spacing scale: positions in the scripts are multiplied by this
CW = 7.6 * FS              # approx px per char of an attribute label

nodes = {}                 # id -> dict
edges = []                 # dicts
texts = []                 # free labels


def tw(s):
    return len(s) * CW


def E(nid, x, y, weak=False, ref=False):
    """ref=True: entity of the other ERD, drawn only to attach relationships (grey fill, dashed border)."""
    nodes[nid] = dict(t='E', label=nid, x=x * PS + OX, y=y * PS + OY, w=max(150 * FS, tw(nid) * 1.2 + 40), h=round(52 * FS), weak=weak, ref=ref)


def R(nid, x, y, ident=False, label=None):
    lab = label or nid
    nodes[nid] = dict(t='R', label=lab, x=x * PS + OX, y=y * PS + OY, w=max(150 * FS, tw(lab) * 1.25 + 70), h=round(76 * FS), ident=ident)


_ac = [0]


def A(parent, label, x, y, kind='n', absolute=False):
    _ac[0] += 1
    nid = f'a{_ac[0]}'
    if not absolute:
        x, y = x * PS + OX, y * PS + OY
    nodes[nid] = dict(t='A', label=label, x=x, y=y, w=max(70 * FS, tw(label) + 28), h=round(36 * FS), kind=kind)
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
                      wps=[(x * PS + OX, y * PS + OY) for x, y in wps]))


def T(s, x, y, size=14, bold=False, italic=False, anchor='middle'):
    texts.append(dict(s=s, x=x * PS + OX, y=y * PS + OY, size=round(size * FS), bold=bold, italic=italic, anchor=anchor))


# ---------------------------------------------------------------- SVG
def esc(s):
    return html.escape(s, quote=True)


def _bbox(pad=24):
    """Bounding box of everything drawn, so the SVG has no empty margin."""
    xs, ys = [], []
    for n in nodes.values():
        xs += [n['x'] - n['w'] / 2, n['x'] + n['w'] / 2]
        ys += [n['y'] - n['h'] / 2, n['y'] + n['h'] / 2]
    for e in edges:
        for x, y in e['wps']:
            xs.append(x); ys.append(y)
    for t in texts:
        w = len(t['s']) * 7.6 * t['size'] / 14
        x0 = t['x'] if t['anchor'] == 'start' else t['x'] - w / 2
        xs += [x0, x0 + w]
        ys += [t['y'] - t['size'], t['y'] + t['size'] * 0.3]
    return min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad


def svg(path):
    x0, y0, x1, y1 = _bbox()
    W, H = x1 - x0, y1 - y0
    fa, fe, fr, fc, fl = (round(v * FS) for v in (14, 14, 13, 17, 13))   # attribute, entity, relationship, cardinality, role
    o = []
    o.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.0f}" height="{H:.0f}" '
             f'viewBox="{x0:.0f} {y0:.0f} {W:.0f} {H:.0f}" font-family="Segoe UI, Arial, sans-serif" font-size="{fa}">')
    o.append(f'<rect x="{x0:.0f}" y="{y0:.0f}" width="{W:.0f}" height="{H:.0f}" fill="#ffffff"/>')
    # edges
    for e in edges:
        a, b = nodes[e['a']], nodes[e['b']]
        pts = [(a['x'], a['y'])] + e['wps'] + [(b['x'], b['y'])]
        d = ' '.join(f'{x:.1f},{y:.1f}' for x, y in pts)
        if e['double']:
            o.append(f'<polyline points="{d}" fill="none" stroke="#000" stroke-width="7"/>')
            o.append(f'<polyline points="{d}" fill="none" stroke="#fff" stroke-width="3"/>')
        else:
            o.append(f'<polyline points="{d}" fill="none" stroke="#000" stroke-width="1.6"/>')
    # shapes
    for n in nodes.values():
        x, y, w, h = n['x'], n['y'], n['w'], n['h']
        if n['t'] == 'E':
            dash = ' stroke-dasharray="6,4"' if n.get('ref') else ''
            o.append(f'<rect x="{x-w/2:.1f}" y="{y-h/2:.1f}" width="{w:.1f}" height="{h}" fill="#fff" stroke="#000" stroke-width="1.8"{dash}/>')
            if n['weak']:
                o.append(f'<rect x="{x-w/2+5:.1f}" y="{y-h/2+5:.1f}" width="{w-10:.1f}" height="{h-10}" fill="none" stroke="#000" stroke-width="1.5"/>')
            o.append(f'<text x="{x:.1f}" y="{y+fe*0.36:.1f}" text-anchor="middle" font-weight="700" font-size="{fe}">{esc(n["label"])}</text>')
        elif n['t'] == 'R':
            pts = f'{x},{y-h/2} {x+w/2},{y} {x},{y+h/2} {x-w/2},{y}'
            o.append(f'<polygon points="{pts}" fill="#fff" stroke="#000" stroke-width="1.8"/>')
            if n['ident']:
                k = 0.84
                pts = f'{x},{y-h/2*k} {x+w/2*k},{y} {x},{y+h/2*k} {x-w/2*k},{y}'
                o.append(f'<polygon points="{pts}" fill="none" stroke="#000" stroke-width="1.5"/>')
            o.append(f'<text x="{x:.1f}" y="{y+fr*0.36:.1f}" text-anchor="middle" font-weight="700" font-size="{fr}">{esc(n["label"])}</text>')
        else:
            k = n['kind']
            dash = ' stroke-dasharray="6,4"' if k == 'derived' else ''
            o.append(f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{w/2:.1f}" ry="{h/2}" fill="#fff" stroke="#000" stroke-width="1.4"{dash}/>')
            if k == 'multi':
                o.append(f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{w/2-4:.1f}" ry="{h/2-4}" fill="none" stroke="#000" stroke-width="1.3"/>')
            o.append(f'<text x="{x:.1f}" y="{y+fa*0.36:.1f}" text-anchor="middle">{esc(n["label"])}</text>')
            if k in ('key', 'pkey'):
                lw = tw(n['label']) / 2
                da = ' stroke-dasharray="4,3"' if k == 'pkey' else ''
                o.append(f'<line x1="{x-lw:.1f}" y1="{y+fa*0.62:.1f}" x2="{x+lw:.1f}" y2="{y+fa*0.62:.1f}" stroke="#000" stroke-width="1.3"{da}/>')
    # edge labels (cardinality / role) on the segment touching the relationship
    for e in edges:
        if not e['labels']:
            continue
        a, b = nodes[e['a']], nodes[e['b']]
        p0, p1 = (e['wps'][-1] if e['wps'] else (a['x'], a['y'])), (b['x'], b['y'])
        mx, my = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        ln = math.hypot(dx, dy) or 1
        nx, ny = -dy / ln, dx / ln
        if e.get('card'):
            cx, cy = mx + nx * 18, my + ny * 18
            o.append(f'<text x="{cx:.1f}" y="{cy+fc*0.36:.1f}" text-anchor="middle" font-weight="700" font-size="{fc}">{esc(e["card"])}</text>')
        if e.get('role'):
            cx, cy = mx - nx * 20, my - ny * 20
            o.append(f'<text x="{cx:.1f}" y="{cy+fl*0.36:.1f}" text-anchor="middle" font-style="italic" font-size="{fl}">{esc(e["role"])}</text>')
    for t in texts:
        st = (' font-weight="700"' if t['bold'] else '') + (' font-style="italic"' if t['italic'] else '')
        o.append(f'<text x="{t["x"]:.1f}" y="{t["y"]:.1f}" text-anchor="{t["anchor"]}" font-size="{t["size"]}"{st}>{esc(t["s"])}</text>')
    o.append('</svg>')
    open(path, 'w', encoding='utf-8').write('\n'.join(o))


# ---------------------------------------------------------------- draw.io
def drawio(path):
    """Same model as svg(), as an editable diagrams.net file; edges stay attached when shapes are moved."""
    x0, y0, x1, y1 = _bbox()
    W, H = x1 - x0, y1 - y0
    fa, fe, fr, fc, fl = (round(v * FS) for v in (14, 14, 13, 17, 13))
    c = ['<mxfile host="app.diagrams.net"><diagram name="ERD (Chen)" id="erd">',
         f'<mxGraphModel dx="{W:.0f}" dy="{H:.0f}" grid="0" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" fold="1" '
         f'page="1" pageScale="1" pageWidth="{W:.0f}" pageHeight="{H:.0f}" math="0" shadow="0" background="#ffffff">',
         '<root><mxCell id="0"/><mxCell id="1" parent="0"/>']
    base = 'whiteSpace=wrap;html=1;strokeColor=#000000;fontColor=#000000;fillColor=#ffffff;'
    ids = {}
    for i, (nid, n) in enumerate(nodes.items()):
        did = f'n{i}'
        ids[nid] = did
        lab = esc(n['label'])
        if n['t'] == 'E':
            st = base + f'fontStyle=1;fontSize={fe};strokeWidth=1.8;' + ('dashed=1;' if n.get('ref') else '')
            st += 'shape=ext;double=1;margin=5;' if n['weak'] else 'rounded=0;'
        elif n['t'] == 'R':
            st = base + f'rhombus;fontStyle=1;fontSize={fr};strokeWidth=1.8;' + ('double=1;' if n['ident'] else '')
        else:
            k = n['kind']
            st = base + f'ellipse;fontSize={fa};strokeWidth=1.4;'
            if k == 'multi':
                st += 'shape=doubleEllipse;'
            if k == 'derived':
                st += 'dashed=1;'
            if k == 'key':
                lab = esc(f'<u>{n["label"]}</u>')
            if k == 'pkey':
                lab = esc(f'<span style="border-bottom:1.5px dashed #000">{n["label"]}</span>')
        c.append(f'<mxCell id="{did}" value="{lab}" style="{st}" vertex="1" parent="1">'
                 f'<mxGeometry x="{n["x"] - n["w"] / 2 - x0:.0f}" y="{n["y"] - n["h"] / 2 - y0:.0f}" '
                 f'width="{n["w"]:.0f}" height="{n["h"]}" as="geometry"/></mxCell>')
    for i, e in enumerate(edges):
        eid = f'e{i}'
        st = 'endArrow=none;html=1;rounded=0;strokeColor=#000000;' + ('shape=link;width=4;' if e['double'] else 'strokeWidth=1.6;')
        pts = ''
        if e['wps']:
            pts = '<Array as="points">' + ''.join(f'<mxPoint x="{x - x0:.0f}" y="{y - y0:.0f}"/>' for x, y in e['wps']) + '</Array>'
        # edges go under the shapes: insert right after the root cells
        c.insert(3 + i, f'<mxCell id="{eid}" style="{st}" edge="1" parent="1" source="{ids[e["a"]]}" target="{ids[e["b"]]}">'
                        f'<mxGeometry relative="1" as="geometry">{pts}</mxGeometry></mxCell>')
        pos = 0.45 if e['wps'] else 0
        lab_st = 'edgeLabel;html=1;fontColor=#000000;labelBackgroundColor=#ffffff;'
        if e.get('card'):
            c.append(f'<mxCell id="{eid}c" value="{esc(e["card"])}" style="{lab_st}fontStyle=1;fontSize={fc};" vertex="1" connectable="0" parent="{eid}">'
                     f'<mxGeometry x="{pos}" relative="1" as="geometry"><mxPoint x="0" y="-16" as="offset"/></mxGeometry></mxCell>')
        if e.get('role'):
            c.append(f'<mxCell id="{eid}r" value="{esc(e["role"])}" style="{lab_st}fontStyle=2;fontSize={fl};" vertex="1" connectable="0" parent="{eid}">'
                     f'<mxGeometry x="{pos}" relative="1" as="geometry"><mxPoint x="0" y="16" as="offset"/></mxGeometry></mxCell>')
    for i, t in enumerate(texts):
        st = f'text;html=1;fontSize={t["size"]};align={"left" if t["anchor"] == "start" else "center"};verticalAlign=middle;fontColor=#000000;'
        st += 'fontStyle=' + str((1 if t['bold'] else 0) + (2 if t['italic'] else 0)) + ';'
        w = len(t['s']) * 7.6 * t['size'] / 14 + 20
        x = t['x'] - (0 if t['anchor'] == 'start' else w / 2)
        c.append(f'<mxCell id="t{i}" value="{esc(t["s"])}" style="{st}" vertex="1" parent="1">'
                 f'<mxGeometry x="{x - x0:.0f}" y="{t["y"] - t["size"] - y0:.0f}" width="{w:.0f}" height="{t["size"] + 10}" as="geometry"/></mxCell>')
    c.append('</root></mxGraphModel></diagram></mxfile>')
    open(path, 'w', encoding='utf-8').write('\n'.join(c))
