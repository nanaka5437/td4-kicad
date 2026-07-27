"""Minimal KiCad 10 schematic writer + symbol library helper."""
import os, re, uuid, math

def _find_kicad_symbols():
    """Locate the stock KiCad symbol libraries.

    Override with the KICAD_SYMBOL_DIR environment variable.
    """
    env = os.environ.get("KICAD_SYMBOL_DIR")
    if env and os.path.isdir(env):
        return env
    candidates = [
        r"C:\Program Files\KiCad\10.0\share\kicad\symbols",
        r"C:\Program Files\KiCad\9.0\share\kicad\symbols",
        "/usr/share/kicad/symbols",
        "/usr/local/share/kicad/symbols",
        "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols",
    ]
    for c in candidates:
        if os.path.isdir(c):
            return c
    raise SystemExit("KiCad symbol libraries not found - set KICAD_SYMBOL_DIR")


KICAD_SYM_DIR = _find_kicad_symbols()


def _uid(seed=None):
    return str(uuid.uuid4())


def extract_symbol_text(libfile, name):
    """Return the raw '(symbol "name" ...)' text block from a .kicad_sym file."""
    path = os.path.join(KICAD_SYM_DIR, libfile)
    txt = open(path, encoding="utf-8").read()
    marker = '(symbol "%s"' % name
    i = txt.find("\n\t" + marker)
    if i < 0:
        i = txt.find(marker)
        if i < 0:
            raise KeyError("%s not in %s" % (name, libfile))
    else:
        i += 2
    depth = 0
    j = i
    instr = False
    while j < len(txt):
        c = txt[j]
        if instr:
            if c == "\\":
                j += 2
                continue
            if c == '"':
                instr = False
        else:
            if c == '"':
                instr = True
            elif c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    return txt[i:j + 1]
        j += 1
    raise ValueError("unbalanced")


def _tokenize(s):
    out, i, n = [], 0, len(s)
    while i < n:
        c = s[i]
        if c in "()":
            out.append(c); i += 1
        elif c.isspace():
            i += 1
        elif c == '"':
            j = i + 1; buf = []
            while s[j] != '"':
                if s[j] == "\\":
                    buf.append(s[j + 1]); j += 2
                else:
                    buf.append(s[j]); j += 1
            out.append(('str', "".join(buf))); i = j + 1
        else:
            j = i
            while j < n and not s[j].isspace() and s[j] not in "()":
                j += 1
            out.append(('atom', s[i:j])); i = j
    return out


def parse(s):
    toks = _tokenize(s)
    pos = [0]

    def rd():
        t = toks[pos[0]]; pos[0] += 1
        if t == "(":
            lst = []
            while toks[pos[0]] != ")":
                lst.append(rd())
            pos[0] += 1
            return lst
        return t[1]
    return rd()


class SymDef:
    def __init__(self, libid, text):
        self.libid = libid
        self.text = text
        tree = parse(text)
        self.pins = {}          # number -> (x, y, angle, name, etype)
        self.unit_of_pin = {}
        self.units = set()
        for sub in tree[2:]:
            if isinstance(sub, list) and sub and sub[0] == "symbol":
                m = re.match(r".*_(\d+)_(\d+)$", sub[1])
                unit = int(m.group(1)) if m else 1
                self.units.add(unit)
                for e in sub[2:]:
                    if isinstance(e, list) and e and e[0] == "pin":
                        etype = e[1]
                        num = name = None
                        at = None
                        for f in e:
                            if isinstance(f, list):
                                if f[0] == "at":
                                    at = (float(f[1]), float(f[2]),
                                          float(f[3]) if len(f) > 3 else 0.0)
                                elif f[0] == "name":
                                    name = f[1]
                                elif f[0] == "number":
                                    num = f[1]
                        if num is not None and at is not None:
                            self.pins[num] = (at[0], at[1], at[2], name, etype)
                            self.unit_of_pin[num] = unit
        self.unit_count = max(self.units) if self.units else 1


_libcache = {}


def load_sym(libid, libfile, name, rename=None):
    """Load a symbol; optionally rename it (returns SymDef with new libid)."""
    key = (libfile, name, rename)
    if key in _libcache:
        return _libcache[key]
    txt = extract_symbol_text(libfile, name)
    if rename:
        txt = txt.replace('"%s"' % name, '"%s"' % rename, 1)
        txt = re.sub(r'"%s_(\d+_\d+)"' % re.escape(name),
                     lambda m: '"%s_%s"' % (rename, m.group(1)), txt)
        # update the Value property default
        txt = re.sub(r'(\(property "Value" ")[^"]*(")',
                     lambda m: m.group(1) + rename + m.group(2), txt, count=1)
    sd = SymDef(libid, txt)
    _libcache[key] = sd
    return sd


def xform(px, py, angle, mirror=None):
    if mirror == "x":
        py = -py
    elif mirror == "y":
        px = -px
    a = angle % 360
    if a == 0:
        return (px, -py)
    if a == 90:
        return (-py, -px)
    if a == 180:
        return (-px, py)
    if a == 270:
        return (py, px)
    raise ValueError(angle)


class Inst:
    def __init__(self, ref, sym, x, y, angle, mirror, unit):
        self.ref, self.sym = ref, sym
        self.x, self.y, self.angle, self.mirror, self.unit = x, y, angle, mirror, unit

    def pin(self, num):
        px, py, _, _, _ = self.sym.pins[str(num)]
        dx, dy = xform(px, py, self.angle, self.mirror)
        return (round(self.x + dx, 4), round(self.y + dy, 4))


GRID = 1.27


def snap(v):
    return round(round(v / GRID) * GRID, 4)


class Sheet:
    def __init__(self, filename, paper="A3", title="", uid=None):
        self.filename = filename
        self.paper = paper
        self.title = title
        self.uuid = uid or _uid()
        self.symbols = []     # (Inst, props)
        self.wires = []
        self.junctions = []
        self.labels = []      # (x,y,text,angle,kind,shape)
        self.texts = []
        self.nc = []
        self.libs = {}        # libid -> SymDef
        self.polys = []

    # ---- placement -------------------------------------------------
    def place(self, ref, sym, x, y, angle=0, mirror=None, unit=1,
              value=None, footprint="", fields=None, hide_value=False,
              hide_ref=False, dnp=False, in_bom=True):
        self.libs[sym.libid] = sym
        inst = Inst(ref, sym, snap(x), snap(y), angle, mirror, unit)
        props = {
            "value": value if value is not None else "",
            "footprint": footprint,
            "fields": fields or {},
            "hide_value": hide_value,
            "hide_ref": hide_ref,
            "in_bom": in_bom,
        }
        self.symbols.append((inst, props))
        return inst

    def wire(self, x1, y1, x2, y2):
        self.wires.append((snap(x1), snap(y1), snap(x2), snap(y2)))

    def poly(self, pts):
        self.wires.extend(
            (pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1]) for i in range(len(pts) - 1))

    def junction(self, x, y):
        self.junctions.append((snap(x), snap(y)))

    def label(self, x, y, text, angle=0):
        self.labels.append((snap(x), snap(y), text, angle, "label", None))

    def glabel(self, x, y, text, angle=0, shape="bidirectional"):
        self.labels.append((snap(x), snap(y), text, angle, "global_label", shape))

    def text(self, x, y, s, size=1.6, angle=0):
        self.texts.append((snap(x), snap(y), s, size, angle))

    def noconn(self, x, y):
        self.nc.append((snap(x), snap(y)))

    # ---- automatic junctions ---------------------------------------
    def autojunction(self):
        """Add a junction wherever a wire endpoint (or a symbol pin) lands in
        the interior of another wire segment - KiCad does not connect those
        implicitly."""
        segs = []
        for (x1, y1, x2, y2) in self.wires:
            if abs(x1 - x2) < 1e-6 or abs(y1 - y2) < 1e-6:
                segs.append((x1, y1, x2, y2))
        pts = set()
        for (x1, y1, x2, y2) in self.wires:
            pts.add((x1, y1)); pts.add((x2, y2))
        for inst, _ in self.symbols:
            for num in inst.sym.pins:
                if inst.sym.unit_of_pin.get(num, 1) in (inst.unit, 0):
                    pts.add(inst.pin(num))
        have = set(self.junctions)
        eps = 1e-6

        def interior(px, py, s):
            x1, y1, x2, y2 = s
            if abs(x1 - x2) < eps:      # vertical
                if abs(px - x1) > eps:
                    return False
                lo, hi = sorted((y1, y2))
                return lo + eps < py < hi - eps
            else:                        # horizontal
                if abs(py - y1) > eps:
                    return False
                lo, hi = sorted((x1, x2))
                return lo + eps < px < hi - eps

        # three or more wire ends meeting at one point: KiCad connects them,
        # but the drawing convention still wants a dot there
        endcount = {}
        for (x1, y1, x2, y2) in segs:
            endcount[(x1, y1)] = endcount.get((x1, y1), 0) + 1
            endcount[(x2, y2)] = endcount.get((x2, y2), 0) + 1
        for pt, n in endcount.items():
            if n >= 3 and pt not in have:
                self.junctions.append(pt)
                have.add(pt)

        for (px, py) in pts:
            hits = sum(1 for s in segs if interior(px, py, s))
            if not hits:
                continue
            # count how many wire ends terminate here as well
            ends = sum(1 for (x1, y1, x2, y2) in segs
                       if (abs(x1 - px) < eps and abs(y1 - py) < eps)
                       or (abs(x2 - px) < eps and abs(y2 - py) < eps))
            if ends or hits > 1:
                if (round(px, 4), round(py, 4)) not in have:
                    self.junctions.append((round(px, 4), round(py, 4)))
                    have.add((round(px, 4), round(py, 4)))
        # de-duplicate
        self.junctions = sorted(set(self.junctions))

    # ---- output ----------------------------------------------------
    def render(self, project, sheetpath, sheet_uuid_path):
        self.autojunction()
        L = []
        A = L.append
        A('(kicad_sch')
        A('\t(version 20260306)')
        A('\t(generator "eeschema")')
        A('\t(generator_version "10.0")')
        A('\t(uuid %s)' % self.uuid)
        A('\t(paper "%s")' % self.paper)
        A('\t(title_block')
        A('\t\t(title "TD4 4bit CPU  (CPUの創りかた / original circuit)")')
        A('\t\t(date "2026-07-26")')
        A('\t\t(rev "A")')
        A('\t\t(company "reproduced from xyama.sakura.ne.jp 4bitCPU_TD4 (M. Yamamoto, 2011.08)")')
        A('\t\t(comment 1 "%s")' % self.title)
        A('\t)')
        A('\t(lib_symbols')
        for libid in sorted(self.libs):
            body = self.libs[libid].text
            # re-key the symbol name to the full lib id
            nm = re.match(r'\(symbol "([^"]+)"', body).group(1)
            body = body.replace('(symbol "%s"' % nm, '(symbol "%s"' % libid, 1)
            A("\t\t" + body.replace("\n", "\n\t"))
        A('\t)')
        for (x1, y1, x2, y2) in self.wires:
            A('\t(wire (pts (xy %g %g) (xy %g %g))' % (x1, y1, x2, y2))
            A('\t\t(stroke (width 0) (type default))')
            A('\t\t(uuid %s)' % _uid())
            A('\t)')
        for (x, y) in self.junctions:
            A('\t(junction (at %g %g) (diameter 0) (color 0 0 0 0) (uuid %s))' % (x, y, _uid()))
        for (x, y) in self.nc:
            A('\t(no_connect (at %g %g) (uuid %s))' % (x, y, _uid()))
        for (x, y, s, size, angle) in self.texts:
            A('\t(text "%s"' % s)
            A('\t\t(exclude_from_sim no)')
            A('\t\t(at %g %g %g)' % (x, y, angle))
            A('\t\t(effects (font (size %g %g)) (justify left bottom))' % (size, size))
            A('\t\t(uuid %s)' % _uid())
            A('\t)')
        for (x, y, text, angle, kind, shape) in self.labels:
            just = "left" if angle in (0, 90) else "right"
            A('\t(%s "%s"' % (kind, text))
            if kind == "global_label":
                A('\t\t(shape %s)' % shape)
            A('\t\t(at %g %g %g)' % (x, y, angle))
            A('\t\t(effects (font (size 1.27 1.27)) (justify %s bottom))' % just)
            A('\t\t(uuid %s)' % _uid())
            if kind == "global_label":
                A('\t\t(property "Intersheetrefs" "${INTERSHEET_REFS}"')
                A('\t\t\t(at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes))')
                A('\t\t)')
            A('\t)')
        for inst, p in self.symbols:
            A('\t(symbol')
            A('\t\t(lib_id "%s")' % inst.sym.libid)
            A('\t\t(at %g %g %g)' % (inst.x, inst.y, inst.angle))
            if inst.mirror:
                A('\t\t(mirror %s)' % inst.mirror)
            A('\t\t(unit %d)' % inst.unit)
            A('\t\t(exclude_from_sim no)')
            A('\t\t(in_bom %s)' % ("yes" if p["in_bom"] else "no"))
            A('\t\t(on_board yes)')
            A('\t\t(dnp no)')
            A('\t\t(uuid %s)' % _uid())
            dx = dy = 0.0
            npins = 0
            for num, (px, py, _a, _n, _e) in inst.sym.pins.items():
                if inst.sym.unit_of_pin.get(num, 1) in (inst.unit, 0):
                    npins += 1
                    tx, ty = xform(px, py, inst.angle, inst.mirror)
                    dx = max(dx, abs(tx)); dy = max(dy, abs(ty))
            if npins <= 2 and dy > dx:
                # tall 2-pin part (R / C / LED / D drawn vertically):
                # reference on the left, value on the right, text horizontal
                if inst.angle in (90, 270):
                    # the symbol is rotated, so justification rotates with it -
                    # keep the text centred and push it further out instead
                    off = max(dx, 1.27) + 6.35
                    rjust = vjust = None
                else:
                    off = max(dx, 1.27) + 1.27
                    rjust, vjust = "right", "left"
                rx, ry = inst.x - off, inst.y
                vx, vy = inst.x + off, inst.y
            else:
                ext = max(dx, dy, 3.81) + 2.54
                rx, ry, rjust = inst.x, inst.y - ext, None
                vx, vy, vjust = inst.x, inst.y + ext, None
            rj = (" (justify %s)" % rjust) if rjust else ""
            vj = (" (justify %s)" % vjust) if vjust else ""
            # KiCad rotates field text with the symbol; compensate so that
            # text on rotated parts still reads horizontally
            pa = 90 if inst.angle in (90, 270) else 0
            A('\t\t(property "Reference" "%s"' % inst.ref)
            A('\t\t\t(at %g %g %d)' % (rx, ry, pa))
            A('\t\t\t(effects (font (size 1.27 1.27))%s%s)'
              % (rj, " (hide yes)" if p["hide_ref"] else ""))
            A('\t\t)')
            A('\t\t(property "Value" "%s"' % p["value"])
            A('\t\t\t(at %g %g %d)' % (vx, vy, pa))
            A('\t\t\t(effects (font (size 1.27 1.27))%s%s)'
              % (vj, " (hide yes)" if p["hide_value"] else ""))
            A('\t\t)')
            A('\t\t(property "Footprint" "%s"' % p["footprint"])
            A('\t\t\t(at %g %g 0)' % (inst.x, inst.y))
            A('\t\t\t(effects (font (size 1.27 1.27)) (hide yes))')
            A('\t\t)')
            for k, v in p["fields"].items():
                A('\t\t(property "%s" "%s"' % (k, v))
                A('\t\t\t(at %g %g 0)' % (inst.x, inst.y))
                A('\t\t\t(effects (font (size 1.27 1.27)) (hide yes))')
                A('\t\t)')
            for num in sorted(inst.sym.pins, key=lambda s: (len(s), s)):
                if inst.sym.unit_of_pin.get(num, 1) in (inst.unit, 0):
                    A('\t\t(pin "%s" (uuid %s))' % (num, _uid()))
            A('\t\t(instances')
            A('\t\t\t(project "%s"' % project)
            A('\t\t\t\t(path "%s"' % sheet_uuid_path)
            A('\t\t\t\t\t(reference "%s") (unit %d)' % (inst.ref, inst.unit))
            A('\t\t\t\t)')
            A('\t\t\t)')
            A('\t\t)')
            A('\t)')
        A('\t(sheet_instances')
        A('\t\t(path "/" (page "1"))')
        A('\t)')
        A('\t(embedded_fonts no)')
        A(')')
        return "\n".join(L) + "\n"
