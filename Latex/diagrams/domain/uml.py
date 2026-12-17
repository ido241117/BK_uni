"""UML class diagram of the TypeORM entities -> .svg + .drawio"""
import sys, os, math, html

CW = 7.5
LH = 18
HEAD = 30
classes = {}   # name -> dict(x,y,w,h,attrs,stereo)
assocs = []
notes = []
groups = []    # group frames, drawn first (bottom layer)


def C(name, x, y, attrs, stereo=None, w=None, fill='#ffffff', ref=False):
    """ref=True: class of the other diagram; only the name is drawn, dashed border."""
    lines = [] if ref else attrs
    width = w or max(220 if not ref else 160, max([len(name) * 8.5 + 30] + [len(a) * CW + 24 for a in lines]))
    h = (HEAD + 8) if ref else HEAD + (14 if stereo else 0) + max(1, len(lines)) * LH + 12
    classes[name] = dict(x=x, y=y, w=width, h=h, attrs=lines, stereo=stereo,
                         fill='#ffffff' if ref else fill, ref=ref)


def G(title, members, pad=28, top=30):
    """Group frame around the classes/notes listed in `members`."""
    bs = [classes[m] for m in members]
    x0 = min(b['x'] for b in bs) - pad
    y0 = min(b['y'] for b in bs) - pad - top
    x1 = max(b['x'] + b['w'] for b in bs) + pad
    y1 = max(b['y'] + b['h'] for b in bs) + pad
    groups.append(dict(title=title, x=x0, y=y0, w=x1 - x0, h=y1 - y0))


def AS(src, dst, m_src, m_dst, role=None, kind='assoc', sp=None, dp=None, wps=(), name=None, label_pos=0.5):
    """src --role--> dst.  kind: nav (directed association), comp (composition, diamond at dst), bidir."""
    assocs.append(dict(s=src, d=dst, ms=m_src, md=m_dst, role=role, kind=kind, sp=sp, dp=dp, wps=list(wps), name=name, label_pos=label_pos))


def N(nid, x, y, lines, w=None, to=None):
    """Note (constraint). `to`: name of the class it is attached to by a dashed line."""
    width = w or max(160, max(len(l) * 7.5 + 30 for l in lines))
    notes.append(dict(id=nid, x=x, y=y, w=width, h=14 + 18 * len(lines), lines=lines))
    classes[nid] = dict(x=x, y=y, w=width, h=14 + 18 * len(lines), attrs=[], stereo=None, fill=None, note=True)
    if to:
        AS(nid, to, None, None, kind='note')


def center(c):
    return c['x'] + c['w'] / 2, c['y'] + c['h'] / 2


def anchor(c, frac):
    """frac=(fx,fy) in [0,1] -> point on the box."""
    return c['x'] + c['w'] * frac[0], c['y'] + c['h'] * frac[1]


def clip(c, p_from, p_to):
    """intersection of segment p_from(center of c)->p_to with c's border"""
    cx, cy = p_from
    dx, dy = p_to[0] - cx, p_to[1] - cy
    if dx == 0 and dy == 0:
        return p_from
    tx = (c['w'] / 2) / abs(dx) if dx else 1e9
    ty = (c['h'] / 2) / abs(dy) if dy else 1e9
    t = min(tx, ty, 1)
    return cx + dx * t, cy + dy * t


def endpoints(a):
    s, d = classes[a['s']], classes[a['d']]
    ps = anchor(s, a['sp']) if a['sp'] else None
    pd = anchor(d, a['dp']) if a['dp'] else None
    first = a['wps'][0] if a['wps'] else (pd or center(d))
    last = a['wps'][-1] if a['wps'] else (ps or center(s))
    if ps is None:
        ps = clip(s, center(s), first)
    if pd is None:
        pd = clip(d, center(d), last)
    return [ps] + a['wps'] + [pd]


def esc(s):
    return html.escape(s, quote=True)


def svg(path, W, H, title):
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Segoe UI, Arial, sans-serif" font-size="15">',
         f'<rect width="{W}" height="{H}" fill="#fff"/>',
         (f'<text x="40" y="48" font-size="26" font-weight="700">{esc(title)}</text>' if title else ''),
         '<defs><marker id="open" viewBox="0 0 12 12" refX="11" refY="6" markerWidth="12" markerHeight="12" orient="auto-start-reverse">'
         '<path d="M0,0 L11,6 L0,12" fill="none" stroke="#000" stroke-width="1.4"/></marker>'
         '<marker id="diam" viewBox="0 0 20 12" refX="19" refY="6" markerWidth="20" markerHeight="12" orient="auto-start-reverse">'
         '<path d="M0,6 L10,0 L19,6 L10,12 Z" fill="#000"/></marker>'
         '<marker id="tri" viewBox="0 0 14 14" refX="13" refY="7" markerWidth="14" markerHeight="14" orient="auto-start-reverse">'
         '<path d="M0,0 L13,7 L0,14 Z" fill="#fff" stroke="#000" stroke-width="1.3"/></marker></defs>']
    for g in groups:
        o.append(f'<rect x="{g["x"]:.0f}" y="{g["y"]:.0f}" width="{g["w"]:.0f}" height="{g["h"]:.0f}" rx="6" '
                 f'fill="#ffffff" stroke="#000000" stroke-width="1.4" stroke-dasharray="12,6"/>')
        o.append(f'<text x="{g["x"]+12:.0f}" y="{g["y"]+22:.0f}" font-size="18" font-weight="700" fill="#000000">{esc(g["title"])}</text>')
    for a in assocs:
        pts = endpoints(a)
        d = ' '.join(f'{x:.1f},{y:.1f}' for x, y in pts)
        if a['kind'] == 'nav':
            mk = 'marker-end="url(#open)"'
        elif a['kind'] == 'comp':
            mk = 'marker-end="url(#diam)"'
        elif a['kind'] == 'gen':
            mk = 'marker-end="url(#tri)"'
        elif a['kind'] == 'note':
            mk = 'stroke-dasharray="6,4"'
        else:
            mk = ''
        o.append(f'<polyline points="{d}" fill="none" stroke="#000" stroke-width="1.3" {mk}/>')
    for name, c in classes.items():
        if c.get('note'):
            continue
        x, y, w, h = c['x'], c['y'], c['w'], c['h']
        if c.get('ref'):
            o.append(f'<rect x="{x}" y="{y}" width="{w:.0f}" height="{h}" fill="{c["fill"]}" stroke="#000" stroke-width="1.2" stroke-dasharray="6,4"/>')
            o.append(f'<text x="{x+w/2:.0f}" y="{y+h/2+5:.0f}" text-anchor="middle" font-weight="700" font-size="18">{esc(name)}</text>')
            continue
        o.append(f'<rect x="{x}" y="{y}" width="{w:.0f}" height="{h}" fill="{c["fill"]}" stroke="#000" stroke-width="1.4"/>')
        hy = y + 21
        if c['stereo']:
            o.append(f'<text x="{x+w/2:.0f}" y="{y+16}" text-anchor="middle" font-size="14">«{esc(c["stereo"])}»</text>')
            hy += 14
        ital = ' font-style="italic"' if c['stereo'] == 'abstract' else ''
        o.append(f'<text x="{x+w/2:.0f}" y="{hy}" text-anchor="middle" font-weight="700" font-size="18"{ital}>{esc(name)}</text>')
        sep = hy + 9
        o.append(f'<line x1="{x}" y1="{sep}" x2="{x+w:.0f}" y2="{sep}" stroke="#000" stroke-width="1.2"/>')
        for i, at in enumerate(c['attrs']):
            o.append(f'<text x="{x+10}" y="{sep+17+i*LH}" font-family="Segoe UI, sans-serif" font-size="15">{esc(at)}</text>')
    for a in assocs:
        if a['kind'] in ('gen', 'note'):
            continue
        pts = endpoints(a)
        for (p, q, txt, side) in ((pts[0], pts[1], a['ms'], 1), (pts[-1], pts[-2], a['md'], -1)):
            if not txt:
                continue
            dx, dy = q[0] - p[0], q[1] - p[1]
            ln = math.hypot(dx, dy) or 1
            ux, uy = dx / ln, dy / ln
            lx, ly = p[0] + ux * 22 - uy * 12, p[1] + uy * 22 + ux * 12
            o.append(f'<text x="{lx:.1f}" y="{ly+4:.1f}" text-anchor="middle" font-weight="700" fill="#000000">{esc(txt)}</text>')
        if a.get('name'):
            i = (len(pts) - 1) // 2
            p, q = pts[i], pts[i + 1]
            t = a['label_pos']
            lx, ly = (1-t)*p[0] + t*q[0], (1-t)*p[1] + t*q[1]
            o.append(f'<text x="{lx:.1f}" y="{ly-6:.1f}" text-anchor="middle" font-size="15" fill="#000000" paint-order="stroke" stroke="#fff" stroke-width="4">{esc(a["name"])}</text>')
        if a['role']:
            p, q = pts[-1], pts[-2]
            dx, dy = q[0] - p[0], q[1] - p[1]
            ln = math.hypot(dx, dy) or 1
            ux, uy = dx / ln, dy / ln
            lx, ly = (p[0] + q[0]) / 2 + uy * 12, (p[1] + q[1]) / 2 - ux * 12
            if a['s'] == a['d']:
                lx, ly = p[0] - 45, p[1] + 26
            o.append(f'<text x="{lx:.1f}" y="{ly+4:.1f}" text-anchor="middle" font-style="italic" fill="#000000">{esc(a["role"])}</text>')
    for n in notes:
        x, y, w, h = n['x'], n['y'], n['w'], n['h']
        o.append(f'<path d="M{x},{y} h{w-16} l16,16 v{h-16} h{-w} z" fill="#ffffff" stroke="#000"/>')
        for i, line in enumerate(n['lines']):
            o.append(f'<text x="{x+10}" y="{y+22+i*18}" font-size="15">{esc(line)}</text>')
    o.append('</svg>')
    open(path, 'w', encoding='utf-8').write('\n'.join(o))


def drawio(path, W, H, title):
    c = ['<mxfile host="app.diagrams.net"><diagram name="Class diagram" id="cls">',
         f'<mxGraphModel grid="0" page="1" pageWidth="{W}" pageHeight="{H}"><root><mxCell id="0"/><mxCell id="1" parent="0"/>',
         (f'<mxCell id="title" value="{esc(title)}" style="text;html=1;fontSize=26;fontStyle=1;align=left;" vertex="1" parent="1"><mxGeometry x="40" y="20" width="1400" height="40" as="geometry"/></mxCell>' if title else '')]
    ids = {}
    for i, g in enumerate(groups):
        st = ('rounded=1;arcSize=2;dashed=1;dashPattern=8 5;fillColor=#ffffff;strokeColor=#000000;'
              'verticalAlign=top;align=left;spacingLeft=10;spacingTop=4;fontStyle=1;fontSize=15;fontColor=#000000;html=1;')
        c.append(f'<mxCell id="g{i}" value="{esc(g["title"])}" style="{st}" vertex="1" parent="1">'
                 f'<mxGeometry x="{g["x"]:.0f}" y="{g["y"]:.0f}" width="{g["w"]:.0f}" height="{g["h"]:.0f}" as="geometry"/></mxCell>')
    for i, (name, k) in enumerate(classes.items()):
        if k.get('note'):
            continue
        ids[name] = f'c{i}'
        if k.get('ref'):
            st = 'html=1;dashed=1;fillColor=#ffffff;strokeColor=#000000;fontColor=#000000;fontStyle=1;'
            c.append(f'<mxCell id="{ids[name]}" value="{esc(name)}" style="{st}" vertex="1" parent="1">'
                     f'<mxGeometry x="{k["x"]}" y="{k["y"]}" width="{k["w"]:.0f}" height="{k["h"]}" as="geometry"/></mxCell>')
            continue
        head = (f'<i>«{esc(k["stereo"])}»</i><br>' if k['stereo'] else '')
        nm = f'<i>{esc(name)}</i>' if k['stereo'] == 'abstract' else esc(name)
        body = '<br>'.join(esc(a) for a in k['attrs'])
        label = (f'<div style="text-align:center;padding-top:4px">{head}<b>{nm}</b></div><hr size="1">'
                 f'<div style="padding:0 8px;font-family:Consolas,monospace;font-size:12px">{body}</div>')
        st = f'verticalAlign=top;align=left;overflow=fill;html=1;whiteSpace=wrap;fillColor={k["fill"]};strokeColor=#000000;fontColor=#000000;'
        c.append(f'<mxCell id="{ids[name]}" value="{esc(label)}" style="{st}" vertex="1" parent="1">'
                 f'<mxGeometry x="{k["x"]}" y="{k["y"]}" width="{k["w"]:.0f}" height="{k["h"]}" as="geometry"/></mxCell>')
    for i, n in enumerate(notes):
        nid = f'note{i}'
        ids[n['id']] = nid
        c.append(f'<mxCell id="{nid}" value="{esc("<br>".join(esc(l) for l in n["lines"]))}" style="shape=note;size=16;whiteSpace=wrap;html=1;align=left;spacingLeft=8;fillColor=#ffffff;strokeColor=#000000;" vertex="1" parent="1">'
                 f'<mxGeometry x="{n["x"]}" y="{n["y"]}" width="{n["w"]}" height="{n["h"]}" as="geometry"/></mxCell>')
    for i, a in enumerate(assocs):
        eid = f'a{i}'
        st = 'html=1;rounded=0;strokeColor=#000000;endSize=10;'
        st += {'nav': 'endArrow=open;startArrow=none;',
               'comp': 'endArrow=diamondThin;endFill=1;startArrow=none;endSize=16;',
               'gen': 'endArrow=block;endFill=0;',
               'note': 'endArrow=none;dashed=1;'}.get(a['kind'], 'endArrow=none;')
        for key, frac in (('exit', a['sp']), ('entry', a['dp'])):
            if frac:
                st += f'{key}X={frac[0]};{key}Y={frac[1]};{key}Dx=0;{key}Dy=0;'
        pts = ''
        if a['wps']:
            pts = '<Array as="points">' + ''.join(f'<mxPoint x="{x:.0f}" y="{y:.0f}"/>' for x, y in a['wps']) + '</Array>'
        c.append(f'<mxCell id="{eid}" style="{st}" edge="1" parent="1" source="{ids[a["s"]]}" target="{ids[a["d"]]}"><mxGeometry relative="1" as="geometry">{pts}</mxGeometry></mxCell>')
        lab = 'edgeLabel;html=1;fontStyle=1;fontColor=#000000;labelBackgroundColor=#ffffff;fontSize=12;'
        if a['kind'] not in ('gen', 'note'):
            if a['ms']:
                c.append(f'<mxCell id="{eid}s" value="{esc(a["ms"])}" style="{lab}" vertex="1" connectable="0" parent="{eid}"><mxGeometry x="-0.85" relative="1" as="geometry"><mxPoint x="0" y="-10" as="offset"/></mxGeometry></mxCell>')
            if a['md']:
                c.append(f'<mxCell id="{eid}d" value="{esc(a["md"])}" style="{lab}" vertex="1" connectable="0" parent="{eid}"><mxGeometry x="0.85" relative="1" as="geometry"><mxPoint x="0" y="-10" as="offset"/></mxGeometry></mxCell>')
            if a.get('name'):
                c.append(f'<mxCell id="{eid}n" value="{esc(a["name"])}" style="edgeLabel;html=1;fontColor=#000000;labelBackgroundColor=#ffffff;fontSize=12;" vertex="1" connectable="0" parent="{eid}"><mxGeometry x="0" relative="1" as="geometry"><mxPoint as="offset"/></mxGeometry></mxCell>')
            if a['role']:
                c.append(f'<mxCell id="{eid}r" value="{esc(a["role"])}" style="edgeLabel;html=1;fontStyle=2;fontColor=#000000;labelBackgroundColor=#ffffff;fontSize=12;" vertex="1" connectable="0" parent="{eid}"><mxGeometry x="0.6" relative="1" as="geometry"><mxPoint x="0" y="12" as="offset"/></mxGeometry></mxCell>')
    c.append('</root></mxGraphModel></diagram></mxfile>')
    open(path, 'w', encoding='utf-8').write('\n'.join(c))
