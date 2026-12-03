#!/usr/bin/env python3
"""Generates KICK.amxd: a Max for Live instrument that hosts the KICK VST3 (vst~)
and provides its own panel UI. Every control is a Live parameter (automatable, saved with the set);
values are converted to the plugin's normalized 0..1 range (matching the VST3 knob tapers).

Usage: python3 m4l/make_amxd.py [output.amxd]
"""
import json, struct, sys

OUT = sys.argv[1] if len(sys.argv) > 1 else "KICK.amxd"
PLUGIN = "KICK.vst3"

# ------------------------------------------------------------------ palette (RGBA 0..1)
def hexc(h, a=1.0):
    h = h.lstrip("#")
    return [round(int(h[i:i+2], 16) / 255.0, 4) for i in (0, 2, 4)] + [a]

BG       = hexc("E9D8A3")   # warm beige
BODY     = hexc("ABABA6")   # panel grey
BORDER   = hexc("262626")
HEADER   = hexc("383838")
TITLE    = hexc("F3EEDF")
INK      = hexc("1C1C1C")
SLATE    = hexc("8FA3B6")
SLATE_HI = hexc("A9BACA")
ORANGE   = hexc("F4A24C")
DARKBTN  = hexc("454545")
KNOB     = hexc("151515")
KNOBRING = hexc("5C5C58")   # grey outline of the knob disc
NEEDLE   = hexc("F2F2F2")
LOGO     = hexc("A6372F")
NOFOCUS  = [0.0, 0.0, 0.0, 0.0]     # no focus frame when a control is clicked

FONT = "Ableton Sans Bold"

# ------------------------------------------------------------------ KICK parameters
# name (must match the VST3 parameter name), min, max, default, taper (0 lin, 1 log, >1 pow), kind, extra
KICKS = ["KICK 00", "KICK 01", "KICK 02", "KICK 03", "KICK 04", "KICK 05", "KICK 06", "KICK 07", "KICK 08"]
TRANS = ["TR 01", "TR 02", "TR 03", "TR 04", "TR 05", "TR 06", "TR 07", "TR 08"]
ROUTES = ["Pre Amp", "Pre Filter", "Post Filter"]
MODES = ["Off", "Low Pass", "Band Pass", "High Pass", "Notch", "Ladder LP", "Comb +", "Comb -", "Formant"]

# ------------------------------------------------------------------ patch building
boxes, lines = [], []
_id = [0]
def nid():
    _id[0] += 1
    return "obj-%d" % _id[0]

def add(box):
    box.setdefault("id", nid())
    boxes.append({"box": box})
    return box["id"]

def connect(src, so, dst, di):
    lines.append({"patchline": {"source": [src, so], "destination": [dst, di]}})

def newobj(text, x, y, w=120, ins=1, outs=1, outtype=None):
    return add({"maxclass": "newobj", "text": text, "patching_rect": [x, y, w, 22],
                "numinlets": ins, "numoutlets": outs, "outlettype": outtype or [""] * outs})

def message(text, x, y, w=120):
    return add({"maxclass": "message", "text": text, "patching_rect": [x, y, w, 22],
                "numinlets": 2, "numoutlets": 1, "outlettype": [""]})

def panel(rect, color, border=0, bordercolor=None, rounded=0):
    return add({"maxclass": "panel", "patching_rect": [10, 10, 20, 20], "presentation": 1,
                "presentation_rect": rect, "background": 1, "ignoreclick": 1,
                "numinlets": 1, "numoutlets": 0,
                "bgcolor": color, "bgfillcolor_type": "color", "bgfillcolor_color": color,
                "border": border, "bordercolor": bordercolor or BORDER, "rounded": rounded,
                "mode": 0})

def label(text, rect, size=9.5, color=INK, just=1, font=FONT):
    return add({"maxclass": "live.comment", "text": text, "patching_rect": [10, 10, 60, 18],
                "presentation": 1, "presentation_rect": rect, "ignoreclick": 1,
                "numinlets": 1, "numoutlets": 0, "fontname": font, "fontsize": size,
                "textcolor": color, "textjustification": just})

# patcher-side plumbing positions
PX = [20]
def px():
    PX[0] += 30
    return PX[0]

# central objects
VST = newobj("vst~ 2 2 %s" % PLUGIN, 700, 900, 200, ins=2, outs=8,
             outtype=["signal", "signal", "", "", "", "", "", ""])
OUTL = newobj("plugout~", 700, 960, 80, ins=2, outs=2, outtype=["signal", "signal"])
connect(VST, 0, OUTL, 0)
connect(VST, 1, OUTL, 1)

MIDIIN = newobj("midiin", 950, 760, 60, ins=1, outs=1, outtype=["int"])
MPARSE = newobj("midiparse", 950, 790, 90, ins=1, outs=8,
                outtype=["", "", "", "int", "int", "", "int", ""])
# midiparse's last outlet gives each message as "midievent b1 b2 b3" (notes, CCs...), passed on whole.
MEVT = newobj("route midievent", 950, 830, 100, ins=2, outs=2)
# events wait NOTE_DELAY ms before reaching the plugin, so a program change (preset) or automation that Live sends
# at the same moment as a note is always applied first. The device reports this delay to Live as its latency
# (below), so Delay Compensation keeps the kick on time.
NOTE_DELAY = 3                     # ms
NPIPE = newobj("pipe 0 0 0 %d" % NOTE_DELAY, 1110, 790, 90, ins=4, outs=3, outtype=["int", "int", "int"])
NPACK = newobj("pack 0 0 0", 1110, 815, 70, ins=3, outs=1)
NPRE = newobj("prepend midievent", 1110, 840, 110)
connect(MIDIIN, 0, MPARSE, 0)
connect(MPARSE, 7, MEVT, 0)
# program changes never reach the plugin: the device recalls its own presets (PRESETS below), and the plugin
# loading one of its own programs would leave it out of step with the device's controls
PCT = newobj("t l l", 950, 860, 50, ins=1, outs=2)
PCN = newobj("zl nth 1", 1010, 885, 60, ins=2, outs=2)
PCX = newobj("expr ($i1 & 240) != 192", 1010, 910, 150)
PCG = newobj("gate", 950, 935, 40, ins=2, outs=1)
connect(MEVT, 0, PCT, 0)
connect(PCT, 1, PCN, 0); connect(PCN, 0, PCX, 0); connect(PCX, 0, PCG, 0)
connect(PCT, 0, PCG, 1)
connect(PCG, 0, NPIPE, 0)
connect(NPIPE, 0, NPACK, 0); connect(NPIPE, 1, NPACK, 1); connect(NPIPE, 2, NPACK, 2)
connect(NPACK, 0, NPRE, 0)
connect(NPRE, 0, VST, 0)

# refresh: push every control value to the plugin when the device loads
THIS = newobj("live.thisdevice", 20, 760, 100, ins=1, outs=3, outtype=["bang", "int", "int"])
DEL = newobj("delay 300", 20, 790, 70, ins=2, outs=1, outtype=["bang"])
TRIG = newobj("t b b", 20, 820, 50, ins=1, outs=2, outtype=["bang", "bang"])
# Windows: vst~ may not find "KICK.vst3" by name, so if the plugin exists in the standard Windows
# VST3 folder, load it from there by full path (on a Mac the file isn't found and nothing happens)
WIN_VST3 = "C:/Program Files/Common Files/VST3/KICK.vst3"
LOADSEQ = newobj("t b b", 200, 760, 50, ins=1, outs=2, outtype=["bang", "bang"])
WINCHK = message('symbol "%s/Contents/x86_64-win/KICK.vst3"' % WIN_VST3, 200, 790, 420)
FDATE = newobj("filedate", 200, 820, 60, ins=1, outs=1)
WINPLUG = message('plug "%s"' % WIN_VST3, 200, 850, 360)
connect(THIS, 0, LOADSEQ, 0)
connect(LOADSEQ, 1, WINCHK, 0); connect(WINCHK, 0, FDATE, 0)
connect(FDATE, 0, WINPLUG, 0); connect(WINPLUG, 0, VST, 0)
connect(LOADSEQ, 0, TRIG, 0)                 # then push every control value to the plugin
connect(THIS, 0, DEL, 0)
connect(DEL, 0, TRIG, 0)
# report the note delay to Live as the device's latency (samples at the current rate) -> Delay Compensation
LDSP = newobj("dspstate~", 20, 860, 70, ins=1, outs=4, outtype=["int", "float", "int", "int"])
LEX = newobj("expr int(%d. * $f1 / 1000. + 0.5)" % NOTE_DELAY, 20, 885, 190)
LMS = newobj("prepend latency", 20, 910, 100)
LDF = newobj("deferlow", 20, 935, 60)
LTP = newobj("thispatcher", 20, 960, 80, ins=1, outs=2, outtype=["", ""])
connect(THIS, 0, LDSP, 0); connect(LDSP, 1, LEX, 0); connect(LEX, 0, LMS, 0); connect(LMS, 0, LDF, 0); connect(LDF, 0, LTP, 0)

# debug helpers (patcher view only)
for i, t in enumerate(["plug %s" % PLUGIN, "params", "open"]):
    m = message(t, 950 + i * 110, 900, 100)
    connect(m, 0, VST, 0)

# vst~ silently ignores plug-in parameter names longer than 12 characters, so the plugin's names are kept short
# and mapped here from the Live control names. tools/check_param_names.py checks every name sent exists.
VST_NAMES = {'Velocity Sens': 'Vel Sens', 'Pitch Key Track': 'Key Track', 'Transient Phase': 'Trans Phase',
             'Transient Level': 'Trans Level', 'Transient Tune': 'Trans Tune', 'Transient Insert': 'Trans Insert',
             'Filter Env Amount': 'Filter Env', 'Filter Velocity': 'Filter Vel', 'Filter Key Track': 'Filter Key',
             'Drive Position': 'Drive Pos', 'Amp Attack Curve': 'Amp A Curve', 'Amp Decay Curve': 'Amp D Curve',
             'Filter Attack': 'Flt Attack', 'Filter Decay': 'Flt Decay', 'Filter Attack Curve': 'Flt A Curve',
             'Filter Decay Curve': 'Flt D Curve', 'Pitch Attack': 'Pit Attack', 'Pitch Decay': 'Pit Decay',
             'Pitch Attack Curve': 'Pit A Curve', 'Pitch Decay Curve': 'Pit D Curve', 'Pitch Env Depth': 'Pitch Depth'}

CTRL_PATH = {}     # control id -> (its gate, its value -> plugin converter)

def wire_param(ui_id, vst_name, mn, mx, taper, x, y, refresh=True):
    """ui value (plain) -> normalized -> 'Name value' -> vst~"""
    vst_name = VST_NAMES.get(vst_name, vst_name)
    rng = mx - mn
    if taper == "gain":                       # plugin uses the amplitude taper: normalized = linear gain
        g0 = 10 ** (mn / 20.0); g1 = 10 ** (mx / 20.0)
        expr = "expr (max($f1\\, %g) - %g) / %g" % (g0, g0, g1 - g0)
    elif taper == "amp":
        expr = "expr (max(20. * log10(max($f1\\, 0.000001))\\, %g) - (%g)) / %g" % (mn, mn, rng)
    elif taper == 1:
        expr = "expr log(max($f1\\, %g) / %g) / log(%g / %g)" % (mn, mn, mx, mn)
    elif taper > 1:
        expr = "expr pow(max(0.\\, ($f1 - (%g)) / %g)\\, 1. / %g)" % (mn, rng, taper)
    else:
        expr = "expr ($f1 - (%g)) / %g" % (mn, rng)
    e = newobj(expr, x, y + 56, 250)
    p = newobj('prepend "%s"' % vst_name, x, y + 84, 200)
    # the control reaches the plugin through a gate: a program change sends the preset's values straight to the
    # converters (e) on the MIDI thread, then updates the controls on the main thread with these gates closed,
    # so that late UI update can't resend an older preset over a newer one (see PRESETS)
    g = newobj("gate 1 1", x + 260, y + 56, 60, ins=2, outs=1)
    connect(ui_id, 0, g, 1)
    connect(g, 0, e, 0)
    CTRL_PATH[ui_id] = (g, e)
    connect(e, 0, p, 0)
    connect(p, 0, VST, 0)
    if refresh:
        connect(TRIG, 0, ui_id, 0)   # re-send on load (not for live.text toggles: a bang would flip them)

PIDX = [0]
def pslot():
    i = PIDX[0]; PIDX[0] += 1
    return 20 + (i % 6) * 270, 40 + (i // 6) * 130

def saved(longname, shortname, ptype, mn, mx, init, unitstyle=1, units=None, exponent=1.0, enum=None):
    if unitstyle == 5 and ptype == 0:
        ptype = 1          # percent values as integers
    v = {"parameter_longname": longname, "parameter_shortname": shortname, "parameter_type": ptype,
         "parameter_mmin": mn, "parameter_mmax": mx, "parameter_initial": [init],
         "parameter_initial_enable": 1, "parameter_unitstyle": unitstyle}
    if units: v["parameter_units"] = units
    if exponent != 1.0: v["parameter_exponent"] = exponent
    if enum: v["parameter_enum"] = enum
    return {"valueof": v}

DISC = 29          # black knob disc drawn behind the (transparent) live.dial arc

def knob(vst_name, short, mn, mx, init, taper, rect, unitstyle, units=None, exponent=1.0, big=False, vrange=None):
    rx, ry, rw, rh = rect
    cx, cy = rx + rw / 2.0, ry + 12.5 * rw / 39.0
    dsz = DISC * rw / 39.0
    add({"maxclass": "panel", "patching_rect": [10, 10, 20, 20], "presentation": 1,
         "presentation_rect": [round(cx - dsz / 2, 1), round(cy - dsz / 2, 1), round(dsz, 1), round(dsz, 1)],
         "background": 1, "ignoreclick": 1, "numinlets": 1, "numoutlets": 0, "shape": 1, "mode": 0,
         "rounded": int(dsz), "border": 2, "bordercolor": KNOBRING,
         "bgcolor": KNOB, "bgfillcolor_type": "color", "bgfillcolor_color": KNOB})
    x, y = pslot()
    d = add({"maxclass": "live.dial", "varname": vst_name,
             "patching_rect": [x, y, 44, 48], "presentation": 1, "presentation_rect": rect,
             "numinlets": 1, "numoutlets": 2, "outlettype": ["", "float"], "parameter_enable": 1,
             "showname": 0, "shownumber": 0, "appearance": 0,
             "fontname": FONT, "fontsize": 9.0,
             "activedialcolor": [0.0, 0.0, 0.0, 0.0], "dialcolor": [0.0, 0.0, 0.0, 0.0],   # arc hidden: only the needle is drawn
             "activeneedlecolor": NEEDLE, "needlecolor": NEEDLE,
             "textcolor": INK, "focusbordercolor": NOFOCUS,
             "triangle": 0,
             "saved_attribute_attributes": saved(vst_name, short, 0, mn, mx, init, 1 if unitstyle == 99 else unitstyle, units, exponent)})
    vmn, vmx = vrange if vrange else (mn, mx)
    wire_param(d, vst_name, vmn, vmx, taper, x, y + 52)
    value_label(d, rx, ry, rw, unitstyle, units, x + 130, y)
    return d

def value_label(dial, rx, ry, rw, unitstyle, units, px_, py_):
    """value text under a knob, placed by us (Live's own number sits ~2 px too close to the disc).
    Max's sprintf ignores %.1f precision and has no %%, so numbers are built from integers."""
    lab = label("", [rx - 10, ry + 25.2, rw + 20, 13], size=9.0)
    P = [px_, py_]
    def o(text, outs=1, ins=1, w=110):
        P[1] += 24
        return newobj(text, P[0], P[1], w, ins=ins, outs=outs)
    def dec1_pos(src, suffix):                 # x.y for x >= 0
        t10 = o("expr int($f1 * 10. + 0.5)")
        ti = o("t i i", outs=2)
        whole = o("expr $i1 / 10"); frac = o("expr $i1 % 10")
        sp = o("sprintf set %d.%d " + suffix, ins=2)
        connect(src, 0, t10, 0); connect(t10, 0, ti, 0)
        connect(ti, 1, frac, 0); connect(frac, 0, sp, 1)
        connect(ti, 0, whole, 0); connect(whole, 0, sp, 0)
        connect(sp, 0, lab, 0)
    def dec1_signed(src, suffix):              # -x.y / x.y
        tf = o("t f f", outs=2)
        A = o("expr int(abs($f1) * 10. + 0.5)")
        S = o("expr ($f1 < 0.) && (int(abs($f1) * 10. + 0.5) > 0)")
        pk = o("pack 0 0", ins=2)              # A S
        tl = o("t l l l", outs=3)
        ws = o("expr $i1 / 10 + 0 * $i2", ins=2); fr = o("expr $i1 % 10 + 0 * $i2", ins=2); sg = o("expr $i2 + 0 * $i1", ins=2)
        p3 = o("pack 0 0 0", ins=3)            # S whole frac
        rt = o("route 0 1", outs=3, ins=2)
        spp = o("sprintf set %d.%d " + suffix, ins=2); spn = o("sprintf set -%d.%d " + suffix, ins=2)
        connect(src, 0, tf, 0)
        connect(tf, 1, S, 0); connect(S, 0, pk, 1)
        connect(tf, 0, A, 0); connect(A, 0, pk, 0)
        connect(pk, 0, tl, 0)
        connect(tl, 2, fr, 0); connect(fr, 0, p3, 2)
        connect(tl, 1, ws, 0); connect(ws, 0, p3, 1)
        connect(tl, 0, sg, 0); connect(sg, 0, p3, 0)
        connect(p3, 0, rt, 0)
        connect(rt, 0, spp, 0); connect(rt, 1, spn, 0)
        connect(spp, 0, lab, 0); connect(spn, 0, lab, 0)
    def integer(src, suffix, appendsym=None):
        r = o("expr int($f1 + 0.5 * (($f1 >= 0.) * 2 - 1))")
        if appendsym == "%":                   # no literal % in the patch: feed ASCII 37 into %c
            sp = o("sprintf set %d %c", ins=2)
            tc = o("t i 37", outs=2)
            connect(src, 0, r, 0); connect(r, 0, tc, 0)
            connect(tc, 1, sp, 1); connect(tc, 0, sp, 0)
            connect(sp, 0, lab, 0)
            return
        sp = o("sprintf set %d" + (" " + suffix if suffix else ""))
        connect(src, 0, r, 0); connect(r, 0, sp, 0)
        if appendsym:
            ap = o("append " + appendsym)
            connect(sp, 0, ap, 0); connect(ap, 0, lab, 0)
        else:
            connect(sp, 0, lab, 0)

    if unitstyle == 99:                        # linear amplitude 0..2 -> dB, 0 = silence
        sp = o("split 0. 0.00001", outs=2, ins=3)
        inf = o("t b"); msg = message("set -inf dB", P[0] + 120, P[1], 90)
        db = o("expr 20. * log10($f1)")
        connect(dial, 0, sp, 0)
        connect(sp, 0, inf, 0); connect(inf, 0, msg, 0); connect(msg, 0, lab, 0)
        connect(sp, 1, db, 0)
        dec1_signed(db, "dB")
        return lab
    if unitstyle == 3:                         # Hz below 1 kHz, kHz above
        sp = o("split 0. 999.4999", outs=2, ins=3)
        connect(dial, 0, sp, 0)
        integer(sp, "Hz")                      # uses outlet 0 of split
        k = o("/ 1000.", ins=2)
        connect(sp, 1, k, 0)
        dec1_pos(k, "kHz")
    elif unitstyle == 4:
        dec1_signed(dial, "dB")
    elif unitstyle == 5:
        integer(dial, "", appendsym="%")
    elif unitstyle == 7:
        integer(dial, "st")
    elif units and "ms" in units:              # < 10 ms: 0.5 ms / < 1 s: 335 ms / from 1 s: 3.7 s
        s1 = o("split 0. 9.94999", outs=2, ins=3)
        s2 = o("split 9.95 999.4999", outs=2, ins=3)
        sec = o("/ 1000.", ins=2)
        connect(dial, 0, s1, 0)
        dec1_pos(s1, "ms")
        connect(s1, 1, s2, 0)
        integer(s2, "ms")
        connect(s2, 1, sec, 0)
        dec1_pos(sec, "s")
    else:                                      # samples etc.
        integer(dial, (units or "").replace("%.0f", "").strip())
    return lab

def menu(vst_name, short, items, init, rect, fontsize=10.0):
    x, y = pslot()
    m = add({"maxclass": "live.menu", "varname": vst_name,
             "patching_rect": [x, y, 100, 15], "presentation": 1, "presentation_rect": rect,
             "numinlets": 1, "numoutlets": 3, "outlettype": ["", "", "float"], "parameter_enable": 1,
             "fontname": FONT, "fontsize": fontsize,
             "bgcolor": SLATE, "activebgcolor": SLATE, "bgfillcolor_type": "color",
             "bgfillcolor_color": SLATE, "textcolor": INK, "activetextcolor": INK,
             "tricolor": INK, "arrowcolor": INK, "bordercolor": BORDER, "focusbordercolor": NOFOCUS,
             "saved_attribute_attributes": saved(vst_name, short, 2, 0, len(items) - 1, init, 0, enum=items)})
    wire_param(m, vst_name, 0, len(items) - 1, 0, x, y + 52)
    return m

def tab(vst_name, short, items, init, rect):
    x, y = pslot()
    t = add({"maxclass": "live.tab", "varname": vst_name, "num_lines_patching": 1, "num_lines_presentation": 1,
             "patching_rect": [x, y, 80, 18], "presentation": 1, "presentation_rect": rect,
             "numinlets": 1, "numoutlets": 3, "outlettype": ["", "", "float"], "parameter_enable": 1,
             "fontname": FONT, "fontsize": 10.0,
             "bgcolor": DARKBTN, "activebgcolor": DARKBTN, "bgoncolor": ORANGE, "activebgoncolor": ORANGE,
             "textcolor": TITLE, "textoncolor": INK, "bordercolor": BORDER, "focusbordercolor": NOFOCUS,
             "rounded": 0, "spacing_x": 2,
             "saved_attribute_attributes": saved(vst_name, short, 2, 0, len(items) - 1, init, 0, enum=items)})
    wire_param(t, vst_name, 0, len(items) - 1, 0, x, y + 52)
    return t

def toggle(vst_name, short, text, init, rect, size=10.0, oncolor=None, ontext=None, offcolor=None):
    x, y = pslot()
    t = add({"maxclass": "live.text", "varname": vst_name, "mode": 1, "text": text, "texton": text,
             "patching_rect": [x, y, 60, 18], "presentation": 1, "presentation_rect": rect,
             "numinlets": 1, "numoutlets": 2, "outlettype": ["", ""], "parameter_enable": 1,
             "fontname": FONT, "fontsize": size,
             "bgcolor": offcolor or DARKBTN, "activebgcolor": offcolor or DARKBTN, "bgoncolor": oncolor or ORANGE, "activebgoncolor": oncolor or ORANGE,
             "textcolor": ontext or INK, "textoffcolor": TITLE, "activetextcolor": ontext or INK, "activetextoncolor": ontext or INK,
             "bordercolor": BORDER, "focusbordercolor": NOFOCUS, "rounded": 0,
             "saved_attribute_attributes": saved(vst_name, short, 2, 0, 1, init, 0, enum=["off", "on"])})
    wire_param(t, vst_name, 0, 1, 0, x, y + 52, refresh=False)
    return t

# ------------------------------------------------------------------ curve boxes
def numbox(vst_name, short, mn, mx, init, rect, units):
    x, y = pslot()
    n = add({"maxclass": "live.numbox", "varname": vst_name,
             "patching_rect": [x, y, 44, 15], "presentation": 1, "presentation_rect": rect,
             "numinlets": 1, "numoutlets": 2, "outlettype": ["", "float"], "parameter_enable": 1,
             "fontname": FONT, "fontsize": 9.0, "textjustification": 1,
             "bgcolor": DARKBTN, "activebgcolor": DARKBTN, "textcolor": TITLE, "activetextcolor": ORANGE,
             "tricolor": TITLE, "bordercolor": BORDER, "focusbordercolor": NOFOCUS, "triangle": 0,
             "saved_attribute_attributes": saved(vst_name, short, 0, mn, mx, init, 5)})
    wire_param(n, vst_name, mn, mx, 0, x, y)
    return n, x, y

def curve_box(vst_name, short, init, rect, is_decay):
    """Box with the drawn curve: click/drag pulls the curve towards the mouse.
    The value (-100..100 %) lives in a live.numbox below the box (automatable)."""
    bx, by, W, Hh = rect
    P = 3                      # inner padding (px)
    N = 24                     # line segments
    R = Hh - 2 * P
    XW = W - 2 * P
    panel([bx - 1, by - 1, W + 2, Hh + 2], BORDER)
    n, x, y = numbox(vst_name, short, -100, 100, init, [bx - 3, by + Hh + 3, W + 6, 14], None)
    lx, ly = x + 120, y
    lcd = add({"maxclass": "lcd", "patching_rect": [lx, ly + 110, W, Hh], "presentation": 1,
               "presentation_rect": [bx, by, W, Hh], "numinlets": 1, "numoutlets": 4,
               "outlettype": ["list", "list", "int", ""], "local": 0, "idle": 0, "border": 0,
               "bgcolor": SLATE})
    # mouse -> value
    unp = newobj("unpack 0 0", lx, ly + 140, 70, ins=1, outs=2, outtype=["int", "int"])
    sign = -1.0 if is_decay else 1.0
    mexpr = newobj("expr max(-100.\\, min(100.\\, %g * (%g - $f1) / %g * 100.))" % (sign, Hh / 2.0, Hh / 2.0 - P),
                   lx, ly + 165, 250)
    connect(lcd, 0, unp, 0)
    connect(unp, 1, mexpr, 0)
    connect(mexpr, 0, n, 0)
    # value -> drawing
    K = "($f2 * 0.09 + 0.002 * (($f2 >= 0) * 2 - 1))"
    g = "((1. - exp(-%s * $i1 / %d.)) / (1. - exp(-%s)))" % (K, N, K)
    yv = ("(1. - %s)" % g) if is_decay else g
    yexpr = newobj("expr %d + (1. - %s) * %d" % (P, yv, R), x, y + 200, 250)
    xexpr = newobj("expr %d + $i1 * %g" % (P, XW / float(N)), x + 260, y + 200, 120)
    tf = newobj("t b f", x, y + 120, 40, ins=1, outs=2, outtype=["bang", "float"])
    tbb = newobj("t b b", x, y + 145, 40, ins=1, outs=2, outtype=["bang", "bang"])
    start_y = P if is_decay else Hh - P
    setup = message("brgb %d %d %d, clear, frgb 22 22 22, pensize 2 2, moveto %d %d"
                    % (int(SLATE[0] * 255), int(SLATE[1] * 255), int(SLATE[2] * 255), P, start_y),
                    x + 60, y + 145, 300)
    uzi = newobj("uzi %d" % N, x, y + 172, 50, ins=2, outs=3, outtype=["bang", "bang", "int"])
    ti = newobj("t i i", x, y + 230, 40, ins=1, outs=2, outtype=["int", "int"])
    pk = newobj("pack 0 0", x, y + 260, 60, ins=2, outs=1)
    pre = newobj("prepend lineto", x, y + 285, 90)
    connect(n, 0, tf, 0)
    connect(tf, 1, yexpr, 1)
    connect(tf, 0, tbb, 0)
    connect(tbb, 1, setup, 0)
    connect(setup, 0, lcd, 0)
    connect(tbb, 0, uzi, 0)
    connect(uzi, 2, ti, 0)
    connect(ti, 1, yexpr, 0)
    connect(yexpr, 0, pk, 1)
    connect(ti, 0, xexpr, 0)
    connect(xexpr, 0, pk, 0)
    connect(pk, 0, pre, 0)
    connect(pre, 0, lcd, 0)


# ── ◀ ▶ stepper buttons next to a menu (wrap around)
SPX = [1300]
def stepper(menu_id, count, rect_prev, rect_next):
    px_, py_ = SPX[0], 700; SPX[0] += 240
    for k, (txt, rect, expr) in enumerate((("◀", rect_prev, "expr ($i1 + %d) %% %d" % (count - 1, count)),
                                          ("▶", rect_next, "expr ($i1 + 1) %% %d" % count))):
        b = add({"maxclass": "live.text", "mode": 0, "text": txt, "texton": txt,
                 "patching_rect": [px_ + k * 110, py_, 30, 18], "presentation": 1, "presentation_rect": rect,
                 "numinlets": 1, "numoutlets": 2, "outlettype": ["", ""], "parameter_enable": 0,
                 "fontname": FONT, "fontsize": 8.0, "bgcolor": SLATE, "activebgcolor": SLATE,
                 "bgoncolor": ORANGE, "activebgoncolor": ORANGE, "textcolor": INK, "textoffcolor": INK,
                 "activetextcolor": INK, "activetextoncolor": INK, "bordercolor": BORDER, "rounded": 0})
        r = newobj("route bang", px_ + k * 110, py_ + 25, 70, ins=2, outs=2, outtype=["", ""])
        sl = newobj("sel 1", px_ + k * 110 + 75, py_ + 25, 40, ins=2, outs=2, outtype=["bang", ""])
        st = newobj("i", px_ + k * 110, py_ + 90, 40, ins=2, outs=1, outtype=["int"])
        e = newobj(expr, px_ + k * 110, py_ + 115, 100)
        connect(menu_id, 0, st, 1)
        connect(b, 0, r, 0); connect(r, 0, st, 0); connect(r, 1, sl, 0); connect(sl, 0, st, 0)
        connect(st, 0, e, 0)
        connect(e, 0, menu_id, 0)



VPITCH, VGLYPH, VPAD = 9.0, 6.5, 3.7
def vbar_height(n):
    return round((n - 1) * VPITCH + VGLYPH + 10)
def vletters(text, bx, by, bh, keep=False):
    """stack the letters of text inside a bar (bx, by, 12, bh); returns the label ids"""
    n = len(text)
    top = by + (bh - ((n - 1) * VPITCH + VGLYPH)) / 2.0 - VPAD
    return [label(ch, [bx - 2, round(top + i * VPITCH, 1), 12, 12], size=8.0) for i, ch in enumerate(text)]   # -2: measured in Live

def phase_button(vst_name, short, bx, by):
    # measured in Live: title caps span y 11.0..22.4; live.text draws its box ~1.5 px inside its rect
    toggle(vst_name, short, "", 0, [bx, 7.5, 18, 15.5], size=9.0, oncolor=hexc("E5483A"), ontext=hexc("FFFFFF"), offcolor=LOGO)
    label("Ø", [bx, 7.75, 18, 13], size=9.0, color=TITLE)

# ------------------------------------------------------------------ layout
H = 169
TOP, PANEL_H, HEAD_H = 3, 163, 21
K = 39            # knob box size
STEP = 41

def section(title, x, w):
    panel([x, TOP, w, PANEL_H], BODY, border=2, bordercolor=BORDER, rounded=4)
    panel([x + 2, TOP + 2, w - 4, HEAD_H], HEADER)
    label(title, [x + 6, TOP + 1, w - 10, HEAD_H + 2], size=15.0, color=TITLE, just=0)

def knob_at(x, y, name, short, mn, mx, init, taper, caption, unitstyle, units=None, exponent=1.0, size=K, vrange=None, capsize=8.5):
    knob(name, short, mn, mx, init, taper, [x, y, size, size + 13], unitstyle, units, exponent, vrange=vrange)   # value text ~4 px under the disc   # taller box: value text sits below the disc
    label(caption, [x - 10, y + size - 5, size + 20, 13], size=capsize)   # just under the value text

MS = "%.1f ms"
LEVEL_EXP = 0.26303          # -60..+12 dB level knob with 0 dB at the centre
PCT = None

def env_column(x, title, prefix, a_def, d_def, ac_def, dc_def, d_max, depth=False):
    label(title, [x + 5, 34, 80, 13], size=10.0, just=0)
    panel([x + 50, 40, (2 * STEP - 4) - 50 if not depth else (3 * STEP - 2) - 50, 1], BORDER)
    knob_at(x + 2, 50, prefix + " Attack", "Attack", 0, 2000, a_def, 3, "ATTACK", 9, MS, 3.0)
    knob_at(x + 2 + STEP, 50, prefix + " Decay",  "Decay", 1, d_max, d_def, 3, "DECAY", 9, MS, 3.0)
    curve_box(prefix + " Attack Curve", "A Crv", ac_def, [x + 6, 113, 30, 22], False)
    curve_box(prefix + " Decay Curve",  "D Crv", dc_def, [x + 6 + STEP, 113, 30, 22], True)

# background
WIDTH = 908
ROW1_Y, ROW2_Y = 50, 105
CAP2 = ROW2_Y + K - 5           # y of the second-row captions (same as knob captions)
panel([0, 0, WIDTH, H], BG)

# 1 ── KICK: LEVEL / TUNE over START / VEL, vertical KEYTRK on the right
x = 4; w = 94
section("KICK", x, w)
km = menu("Kick", "Kick", KICKS, 0, [x + 6, 29, w - 42, 17], fontsize=9.0)
stepper(km, len(KICKS), [x + w - 34, 29, 14, 17], [x + w - 19, 29, 14, 17])
knob_at(x + 7,        ROW1_Y, "Kick Level",    "Level", 0, 2, 1, "gain", "LEVEL", 99, vrange=(-60, 6.0206))   # silence .. 0 dB (centre) .. +6 dB
knob_at(x + 7 + STEP, ROW1_Y, "Kick Start",    "Start", 0, 6000, 0, 2, "START", 9, "%.0f smp", 2.0)
knob_at(x + 7,        ROW2_Y, "Tune",          "Tune", -24, 24, 0, 0, "TUNE", 7)
knob_at(x + 7 + STEP, ROW2_Y, "Velocity Sens", "Vel", 0, 100, 50, 0,  "VEL", 5)
# KEY (pitch key track): small horizontal toggle under TUNE / VEL; orange = on
KEY_Y = CAP2 + 12
KEY_ON_X = x + (w - 40) / 2.0                 # KEY on: centred alone
KEY_OFF_X = x + (w - 73) / 2.0                # KEY off: KEY + trigger-note box side by side
kt = toggle("Pitch Key Track", "KeyTrk", "KEY", 1, [KEY_ON_X, KEY_Y, 40, 12], size=8.0, offcolor=SLATE)
for bx_ in boxes:
    if bx_["box"]["id"] == kt:
        bx_["box"]["varname"] = "keybtn"      # scripting name (moved when KEY toggles)
# trigger note: only shown when KEY is off; Live shows MIDI note names (60 = C3)
tnx, tny = pslot()
tn = add({"maxclass": "live.numbox", "varname": "trignote", "hidden": 1,
          "patching_rect": [tnx, tny, 44, 15], "presentation": 1, "presentation_rect": [KEY_OFF_X + 43, KEY_Y, 30, 12],
          "numinlets": 1, "numoutlets": 2, "outlettype": ["", "float"], "parameter_enable": 1,
          "fontname": FONT, "fontsize": 8.0, "textjustification": 1,
          "bgcolor": SLATE, "activebgcolor": SLATE, "textcolor": INK, "activetextcolor": INK,
          "tricolor": INK, "bordercolor": BORDER, "focusbordercolor": NOFOCUS, "triangle": 0,
          "saved_attribute_attributes": saved("Trigger Note", "TrigNote", 1, 0, 127, 60, 8)})
wire_param(tn, "Trigger Note", 0, 127, 0, tnx, tny + 52)
# show / hide + move KEY whenever KEY changes, and once when the device loads
TP = newobj("thispatcher", 3300, 900, 80, ins=1, outs=2)
kst = newobj("i", 3300, 760, 40, ins=2, outs=1, outtype=["int"])
ksel = newobj("sel 0 1", 3300, 790, 60, ins=1, outs=3, outtype=["bang", "bang", ""])
connect(kt, 0, kst, 1); connect(kt, 0, ksel, 0)
connect(THIS, 0, kst, 0); connect(kst, 0, ksel, 0)
for i_, (msgs) in enumerate([
        ["script show trignote", "script sendbox keybtn presentation_rect %g %g 40 12" % (KEY_OFF_X, KEY_Y)],
        ["script hide trignote", "script sendbox keybtn presentation_rect %g %g 40 12" % (KEY_ON_X, KEY_Y)]]):
    for j_, mtxt in enumerate(msgs):
        mm = message(mtxt, 3300 + i_ * 320, 830 + j_ * 25, 300)
        connect(ksel, i_, mm, 0); connect(mm, 0, TP, 0)
phase_button("Kick Phase", "KPhase", x + w - 24, 9.5)

# 2 ── TRANSIENT: like KICK; insert point = small box under the knobs (click cycles)
x = 102; w = 86
section("TRANS", x, w)
TK_X = round(x + (w - K) / 2.0, 1)                # knobs centred in the module
tm = menu("Transient", "Trans", TRANS, 0, [x + 6, 29, w - 42, 17], fontsize=9.0)
stepper(tm, len(TRANS), [x + w - 34, 29, 14, 17], [x + w - 19, 29, 14, 17])
knob_at(TK_X, ROW1_Y, "Transient Level", "TrLevel", 0, 1, 0, "gain", "LEVEL", 99, vrange=(-60, 0))   # silence .. -6 dB (centre) .. 0 dB
knob_at(TK_X, ROW2_Y, "Transient Tune",  "TrTune", -24, 24, 0, 0,   "TUNE", 7)
phase_button("Transient Phase", "TPhase", x + w - 22, 9.5)

# the parameter itself stays a live.menu (automatable), kept out of the panel
INS = ["PRE AMP", "PRE FLT", "POST FLT"]
im_ = menu("Transient Insert", "TrInsert", ["Pre Amp", "Pre Flt", "Post Flt"], 1, [0, 0, 60, 16], fontsize=9.0)
for bx_ in boxes:
    if bx_["box"]["id"] == im_:
        bx_["box"]["presentation"] = 0
        del bx_["box"]["presentation_rect"]
IB_W, IB_H = 52, 12
IB_X, IB_Y = x + (w - IB_W) / 2.0, CAP2 + 12                    # under the knobs, same spot as KICK's KEY
ibar = add({"maxclass": "live.text", "mode": 1, "text": "", "texton": "",
            "patching_rect": [2300, 700, 20, 60], "presentation": 1, "presentation_rect": [IB_X, IB_Y, IB_W, IB_H],
            "numinlets": 1, "numoutlets": 2, "outlettype": ["", ""], "parameter_enable": 0,
            "fontname": FONT, "fontsize": 8.0, "bgcolor": SLATE, "activebgcolor": SLATE,
            "bgoncolor": SLATE, "activebgoncolor": SLATE, "bordercolor": BORDER, "rounded": 0})
itb = newobj("t b", 2300, 770, 30, ins=1, outs=1, outtype=["bang"])   # every click toggles -> any output = next option
ist = newobj("i", 2300, 800, 40, ins=2, outs=1, outtype=["int"])
iex = newobj("expr ($i1 + 1) % 3", 2300, 830, 110)
connect(im_, 0, ist, 1)
connect(ibar, 0, itb, 0); connect(itb, 0, ist, 0)
connect(ist, 0, iex, 0); connect(iex, 0, im_, 0)
# horizontal text on the box (click-through), rewritten whenever the insert point changes
ilab = label(INS[1], [IB_X, IB_Y - 2, IB_W, 14], size=8.0)
isl = newobj("sel 0 1 2", 2450, 770, 70, ins=1, outs=4, outtype=["bang", "bang", "bang", ""])
connect(im_, 0, isl, 0)
for opt in range(3):
    mm = message("set %s" % INS[opt], 2450, 800 + opt * 25, 80)
    connect(isl, opt, mm, 0); connect(mm, 0, ilab, 0)

# 3 ── FILTER: type+slope in one menu
x = 192; w = 132
C0, C1, C2 = x + 6, x + 6 + STEP, x + 6 + 2 * STEP          # same spacing as KICK
section("FILTER", x, w)

# one menu = filter mode + slope  ->  two plugin parameters ("Filter Mode", "Filter Slope")
FTYPES = ["Off", "LP 12", "LP 24", "BP 12", "BP 24", "HP 12", "HP 24", "Notch 12", "Notch 24",
          "Ladder 12", "Ladder 24", "Comb+ 12", "Comb+ 24", "Comb- 12", "Comb- 24", "Formant 12", "Formant 24"]
fx, fy = pslot()
ft = add({"maxclass": "live.menu", "varname": "Filter Type",
          "patching_rect": [fx, fy, 100, 15], "presentation": 1, "presentation_rect": [x + 6, 29, w - 42, 17],
          "numinlets": 1, "numoutlets": 3, "outlettype": ["", "", "float"], "parameter_enable": 1,
          "fontname": FONT, "fontsize": 10.0,
          "bgcolor": SLATE, "activebgcolor": SLATE, "bgfillcolor_type": "color", "bgfillcolor_color": SLATE,
          "textcolor": INK, "activetextcolor": INK, "tricolor": INK, "arrowcolor": INK,
          "bordercolor": BORDER, "focusbordercolor": NOFOCUS,
          "saved_attribute_attributes": saved("Filter Type", "Filter", 2, 0, len(FTYPES) - 1, 0, 0, enum=FTYPES)})
ftt = newobj("t i i", fx, fy + 56, 40, ins=1, outs=2, outtype=["int", "int"])
fmode = newobj("expr (($i1 + 1) / 2) / 8.", fx, fy + 84, 160)          # 0 Off, 1 LP .. 8 Formant  (plugin range 0..8)
fslope = newobj("expr ($i1 + 1) % 2", fx + 170, fy + 84, 110)         # 0 = 12 dB, 1 = 24 dB
pmode = newobj('prepend "Filter Mode"', fx, fy + 112, 150)
pslope = newobj('prepend "Filter Slope"', fx + 170, fy + 112, 150)
ftg = newobj("gate 1 1", fx + 300, fy + 56, 60, ins=2, outs=1)
connect(ft, 0, ftg, 1); connect(ftg, 0, ftt, 0)
CTRL_PATH[ft] = (ftg, ftt)
connect(ftt, 1, fslope, 0); connect(fslope, 0, pslope, 0); connect(pslope, 0, VST, 0)
connect(ftt, 0, fmode, 0);  connect(fmode, 0, pmode, 0);   connect(pmode, 0, VST, 0)
connect(TRIG, 0, ft, 0)
stepper(ft, len(FTYPES), [x + w - 34, 29, 14, 17], [x + w - 19, 29, 14, 17])

knob_at(C0, ROW1_Y, "Cutoff",            "Cutoff", 20, 20000, 20000, 1, "CUTOFF", 3, None, 4.0)
knob_at(C1, ROW1_Y, "Resonance",         "Res", 0, 100, 0, 0,          "RES", 5)
knob_at(C0, ROW2_Y, "Filter Env Amount", "Env", 0, 96, 0, 0,           "ENV", 7)
knob_at(C2, ROW1_Y, "Filter Drive",      "FDrive", 0, 24, 0, 0,        "DRIVE", 4)
knob_at(C1, ROW2_Y, "Filter Velocity",   "Vel", 0, 100, 0, 0,          "VEL", 5)
knob_at(C2, ROW2_Y, "Filter Key Track",  "KeyTrk", 0, 100, 0, 0,      "KEYTRK", 5)

# 3b ── DRIVE (own module): knob on top, type and position menus below
x = 328; w = 86
section("DRIVE", x, w)
dt = menu("Drive Type", "DrvType", ["Tanh", "Diode", "Tube", "Tape", "Fuzz", "Scream", "Trafo", "Hard", "Fold", "Rect"], 0, [x + 6, 29, w - 42, 17], fontsize=9.0)
stepper(dt, 10, [x + w - 34, 29, 14, 17], [x + w - 19, 29, 14, 17])
knob_at(x + (w - K) / 2.0, ROW1_Y, "Drive", "Drive", 0, 36, 0, 0, "DRIVE", 4)
knob_at(x + (w - K) / 2.0, ROW2_Y, "Drive Tone", "Tone", -100, 100, 0, 0, "TONE", 5)   # darker .. flat (centre) .. brighter
# drive position: click-to-cycle box like TRANS's insert point (parameter = hidden live.menu)
dm_ = menu("Drive Position", "DrvPos", ["Pre Amp", "Pre Flt", "Post Flt"], 0, [0, 0, 60, 16], fontsize=9.0)
for bx_ in boxes:
    if bx_["box"]["id"] == dm_:
        bx_["box"]["presentation"] = 0
        del bx_["box"]["presentation_rect"]
DB_W, DB_H = 52, 12
DB_X, DB_Y = x + (w - DB_W) / 2.0, CAP2 + 12          # bottom of the module, like KEY / TRANS insert
dbar = add({"maxclass": "live.text", "mode": 1, "text": "", "texton": "",
            "patching_rect": [2900, 700, 20, 60], "presentation": 1, "presentation_rect": [DB_X, DB_Y, DB_W, DB_H],
            "numinlets": 1, "numoutlets": 2, "outlettype": ["", ""], "parameter_enable": 0,
            "fontname": FONT, "fontsize": 8.0, "bgcolor": SLATE, "activebgcolor": SLATE,
            "bgoncolor": SLATE, "activebgoncolor": SLATE, "bordercolor": BORDER, "rounded": 0})
dtb = newobj("t b", 2900, 770, 30, ins=1, outs=1, outtype=["bang"])
dst = newobj("i", 2900, 800, 40, ins=2, outs=1, outtype=["int"])
dex = newobj("expr ($i1 + 1) % 3", 2900, 830, 110)
connect(dm_, 0, dst, 1)
connect(dbar, 0, dtb, 0); connect(dtb, 0, dst, 0)
connect(dst, 0, dex, 0); connect(dex, 0, dm_, 0)
DPOS = ["PRE AMP", "PRE FLT", "POST FLT"]
dlab = label(DPOS[0], [DB_X, DB_Y - 2, DB_W, 14], size=8.0)
dsl = newobj("sel 0 1 2", 3050, 770, 70, ins=1, outs=4, outtype=["bang", "bang", "bang", ""])
connect(dm_, 0, dsl, 0)
for opt in range(3):
    mm = message("set %s" % DPOS[opt], 3050, 800 + opt * 25, 80)
    connect(dsl, opt, mm, 0); connect(mm, 0, dlab, 0)

# 5 ── OUT module: VOL over REMOVE MUD, phase next to VOL, ENV fold in the header
x = 522; w = 68
OK_ = x + 8                                   # knob column
section("OUT", x, w)
knob_at(OK_, ROW1_Y, "Output", "Vol", -24, 12, 0, 0, "VOL", 4)
phase_button("Output Phase", "OPhase", x + 45, 9.5)
# bell fixed at the plugin defaults (300 Hz, Q 1); only the cut depth is exposed
knob_at(OK_, ROW2_Y, "Bell Gain", "Mud", -24, 0, 0, 0, "MUD", 4)

# ── fold handle: hides / shows the ENVELOPES box by resizing the device (live.thisdevice setwidth)
COLLAPSED_W = 594
fold = add({"maxclass": "live.text", "varname": "Envelopes Open", "mode": 1, "text": "", "texton": "",
            "patching_rect": [20, 700, 30, 40], "presentation": 1, "presentation_rect": [522 + 51, 91 - vbar_height(3) / 2.0, 12, vbar_height(3)],
            "numinlets": 1, "numoutlets": 2, "outlettype": ["", ""], "parameter_enable": 1,
            "fontname": FONT, "fontsize": 13.0,
            "bgcolor": SLATE, "activebgcolor": SLATE, "bgoncolor": ORANGE, "activebgoncolor": ORANGE,   # orange = envelopes open
            "textcolor": INK, "textoffcolor": INK, "activetextcolor": INK, "activetextoncolor": INK,
            "bordercolor": BORDER, "focusbordercolor": NOFOCUS, "rounded": 0,
            "saved_attribute_attributes": {"valueof": {"parameter_longname": "Envelopes Open", "parameter_shortname": "Env Open",
                "parameter_type": 2, "parameter_mmin": 0, "parameter_mmax": 1, "parameter_enum": ["closed", "open"],
                "parameter_initial": [0], "parameter_initial_enable": 1, "parameter_invisible": 1}}})   # envelopes closed by default
fexpr = newobj("expr $i1 * %d + %d" % (WIDTH - COLLAPSED_W, COLLAPSED_W), 20, 750, 140)
fpre = newobj("prepend setwidth", 20, 778, 110)
connect(fold, 0, fexpr, 0)
connect(fexpr, 0, fpre, 0)
connect(fpre, 0, THIS, 0)
# no bang into the fold toggle on load: a bang flips a live.text toggle (that caused the open-then-close flash).
# Live outputs the stored value itself when the device loads, which sets the width.
vletters("ENV", 522 + 51, 91 - vbar_height(3) / 2.0, vbar_height(3))

# 4 ── ENVELOPES (amp / filter / pitch)
x = 594; w = 310
section("ENVELOPES", x, w)
env_column(x + 6,                "AMP",    "Amp",    0.5, 200, 0, -50, 10000)
env_column(x + 6 + 2 * STEP,     "FILTER", "Filter", 0.5, 200, 0, 50, 10000)
env_column(x + 6 + 4 * STEP,     "PITCH",  "Pitch",  0,   150,  0, 60, 5000, depth=True)
knob_at(x + 8 + 6 * STEP, 50, "Pitch Env Depth", "Depth", -48, 48, 0, 0, "DEPTH", 7)
for sx in (x + 8 + 2 * STEP - 1.5, x + 8 + 4 * STEP - 1.5):
    panel([sx, 28, 1, 132], hexc("8A8A85"))


def _restyle(bid, **kw):
    for bx_ in boxes:
        if bx_["box"]["id"] == bid:
            bx_["box"].update(kw)

# 6 ── PRESET module (between DRIVE and OUT): 32 named presets kept inside the device.
#   * the top menu lists them ("01 Init" … "32 Init"); choosing one loads it
#   * NAME: the name the next save uses (shows the loaded preset's name)
#   * SAVE TO menu: choosing a preset stores the current sound there under NAME
#   * a status line confirms each load / save for a moment
#   * MIDI program change 0..31 loads preset 1..32: the sound changes at once on the MIDI thread, the UI follows
# Storage is explicit (no pattrstorage/autopattr binding): a coll holds the 32 presets as
# "name v1 … vN" (one value per sound control, fixed order), and a pattr in parameter mode (blob) keeps a flat
# copy of the coll, so the presets are saved with the Live Set and in device presets. All 32 start as "Init" (the
# default sound). Loading sends each value straight into its control on Max's main thread, exactly like a click.
PRESET_SLOTS = 32
NOT_IN_PRESETS = ["Envelopes Open", "Preset Slot"]   # device controls, not part of the sound
INT_CLASSES = ("live.menu", "live.tab", "live.text")
_ctrls = []                                    # (box id, default, is_int) of every sound control, in patch order
for _b in boxes:
    _bb = _b["box"]
    _v = _bb.get("saved_attribute_attributes", {}).get("valueof", {})
    if _bb.get("parameter_enable") and _bb.get("varname") and _bb["varname"] not in NOT_IN_PRESETS:
        _ctrls.append((_bb["id"], _v["parameter_initial"][0], _bb["maxclass"] in INT_CLASSES))
NV = len(_ctrls)
SLOT_ATOMS = NV + 1                            # name + values
def _fmt(v, is_int):
    return "%d" % int(round(v)) if is_int else repr(float(v))
DEFAULT_VALUES = " ".join(_fmt(v, i) for _, v, i in _ctrls)

PX0, PY0 = 4200, 700                           # patcher-side area
def pobj(text, dx, dy, w=110, ins=1, outs=1, outtype=None):
    return newobj(text, PX0 + dx, PY0 + dy, w, ins=ins, outs=outs, outtype=outtype)
def pmsg(text, dx, dy, w=110):
    return message(text, PX0 + dx, PY0 + dy, w)

# -- storage
COLL = pobj("coll ---kickpresets", 0, 0, 130, ins=1, outs=4, outtype=["", "", "", "bang"])
PDATA = pobj("pattr presetdata", 0, 400, 120, ins=1, outs=3)
_restyle(PDATA, parameter_enable=1,
         saved_object_attributes={"parameter_enable": 1, "parameter_mappable": 0},
         saved_attribute_attributes={"valueof": {"parameter_longname": "Preset Data", "parameter_shortname": "Presets",
                                                 "parameter_type": 3, "parameter_invisible": 1,
                                                 "parameter_initial_enable": 0}})
# current values of every sound control (each control's output keeps its inlet up to date)
PAKV = pobj("pak " + DEFAULT_VALUES, 0, 40, 600, ins=NV, outs=1)
for k, (bid, _, _) in enumerate(_ctrls):
    connect(bid, 0, PAKV, k)
# values -> controls (recall)
UNPV = pobj("unpack " + " ".join("0" if i else "0." for _, _, i in _ctrls), 0, 70, 600, ins=1, outs=NV)
# every value goes through a [change] that knows the control's current value, so loading a preset only touches
# the controls that actually differ (each Live parameter change costs UI work, undo, redraws)
for k, (bid, _, isint) in enumerate(_ctrls):
    ch = pobj("change -99999" + ("" if isint else "."), 2000 + (k % 8) * 140, 900 + (k // 8) * 60, 100, ins=1, outs=3)
    st = pobj("prepend set", 2000 + (k % 8) * 140, 925 + (k // 8) * 60, 80)
    connect(UNPV, k, ch, 0); connect(ch, 0, bid, 0)
    connect(bid, 0, st, 0); connect(st, 0, ch, 0)

# -- current preset number (1..32): a hidden Live parameter, so the menu shows it again when the set is reopened
_cx, _cy = PX0 + 700, PY0
CUR = add({"maxclass": "live.numbox", "varname": "Preset Slot",
           "patching_rect": [_cx, _cy, 44, 15], "presentation": 0, "presentation_rect": [0, 0, 30, 12],
           "numinlets": 1, "numoutlets": 2, "outlettype": ["", "float"], "parameter_enable": 1,
           "fontname": FONT, "fontsize": 8.0,
           "saved_attribute_attributes": saved("Preset Slot", "Preset", 1, 1, PRESET_SLOTS, 1, 0)})
CURI = pobj("i 1", 700, 30, 40, ins=2, outs=1, outtype=["int"])
connect(CUR, 0, CURI, 1)

# -- UI
x = 418; w = 100
section("PRESET", x, w)
MENU_STYLE = {"fontname": FONT, "fontsize": 9.0, "bgcolor": SLATE, "bgfillcolor_type": "color",
              "bgfillcolor_color": SLATE, "textcolor": INK, "color": INK, "elementcolor": SLATE_HI,
              "arrow": 1, "rounded": 0, "pattrmode": 0}
PMENU = add(dict({"maxclass": "umenu", "patching_rect": [PX0 + 200, PY0 + 500, 120, 22], "presentation": 1,
                  "presentation_rect": [x + 6, 29, w - 12, 17], "numinlets": 1, "numoutlets": 3,
                  "outlettype": ["int", "", ""], "parameter_enable": 0, "items": []}, **MENU_STYLE))
label("NAME", [x + 6, 49, w - 12, 13], size=8.0, just=0)
NAMEF = add({"maxclass": "textedit", "patching_rect": [PX0 + 350, PY0 + 500, 120, 22], "presentation": 1,
             "presentation_rect": [x + 6, 62, w - 12, 17], "numinlets": 1, "numoutlets": 4,
             "outlettype": ["", "int", "", ""], "parameter_enable": 0, "lines": 1, "keymode": 1, "wordwrap": 0,
             "fontname": FONT, "fontsize": 9.0, "bgcolor": TITLE, "textcolor": INK, "bordercolor": BORDER,
             "border": 1, "rounded": 0, "text": "Init", "tabmode": 0})
SAVEM = add(dict({"maxclass": "umenu", "patching_rect": [PX0 + 500, PY0 + 500, 120, 22], "presentation": 1,
                  "presentation_rect": [x + 6, 88, w - 12, 17], "numinlets": 1, "numoutlets": 3,
                  "outlettype": ["int", "", ""], "parameter_enable": 0, "items": []}, **MENU_STYLE))
_restyle(SAVEM, bgcolor=ORANGE, bgfillcolor_color=ORANGE, elementcolor=ORANGE, items=["SAVE", "TO", "…"])
STATUS = label("", [x + 4, 110, w - 8, 13], size=8.5)
label("PRG CHG 0–31", [x + 4, 140, w - 8, 13], size=7.5, color=hexc("5A5A56"))

# status line: "set …" then cleared after 1.5 s
STDEL = pobj("delay 1500", 900, 100, 70, ins=2, outs=1, outtype=["bang"])
STCLR = pmsg("set", 900, 125, 40)
STT = pobj("t l b", 900, 75, 50, ins=1, outs=2, outtype=["", "bang"])
connect(STT, 1, STDEL, 0); connect(STT, 0, STATUS, 0)
connect(STDEL, 0, STCLR, 0); connect(STCLR, 0, STATUS, 0)

# -- refresh both menus from the coll ("clear", then "append NN name" for 1..32), then show the current preset
RF = pobj("t b b b", 0, 120, 60, ins=1, outs=3, outtype=["bang"] * 3)
RFCLR = pmsg("clear", 80, 145, 40)
RFUZI = pobj("uzi %d" % PRESET_SLOTS, 0, 145, 60, ins=2, outs=3, outtype=["bang", "bang", "int"])
RFTI = pobj("t i i", 0, 170, 40, ins=1, outs=2, outtype=["int", "int"])
RFCOLL = COLL
RFSL = pobj("zl slice 1", 120, 195, 70, ins=2, outs=2)
RFSYM = pobj("tosymbol", 120, 220, 60)
RFPK = pobj("pack 0 s", 0, 245, 60, ins=2, outs=1)
RFSP = pobj("sprintf append %02d %s", 0, 270, 150, ins=2, outs=1)
RFCHK = pobj("t i", 0, 195, 30)                      # index into the coll (int -> that entry's data)
SMHEAD = pmsg("clear, append SAVE TO …", 80, 120, 150)               # item 0 of the SAVE TO menu is its title
connect(RF, 2, RFCLR, 0); connect(RFCLR, 0, PMENU, 0)
connect(RF, 2, SMHEAD, 0); connect(SMHEAD, 0, SAVEM, 0)
connect(RF, 1, RFUZI, 0)
connect(RFUZI, 2, RFTI, 0)
connect(RFTI, 1, RFCHK, 0)
RFGATE = pobj("gate 1 0", 120, 170, 60, ins=2, outs=1)    # coll output goes to the menu builder only while refreshing
RFON = pmsg("1", 200, 120, 30); RFOFF = pmsg("0", 240, 120, 30)
connect(RF, 2, RFON, 0); connect(RFON, 0, RFGATE, 0)
connect(RFCHK, 0, COLL, 0)
connect(RFGATE, 0, RFSL, 0)
connect(RFSL, 0, RFSYM, 0); connect(RFSYM, 0, RFPK, 1)
connect(RFTI, 0, RFPK, 0)
connect(RFPK, 0, RFSP, 0); connect(RFSP, 0, PMENU, 0); connect(RFSP, 0, SAVEM, 0)
RFSHOW = pobj("t b b", 0, 300, 40, ins=1, outs=2, outtype=["bang", "bang"])
connect(RF, 0, RFSHOW, 0)
connect(RFSHOW, 1, RFOFF, 0); connect(RFOFF, 0, RFGATE, 0)
# show the current preset in the top menu (no output); the SAVE TO menu shows its title (item 0)
SHOWM = pobj("- 1", 60, 325, 40, ins=2, outs=1)
SHOWS = pobj("prepend set", 60, 350, 80)
SAVECLR = pmsg("set 0", 160, 325, 50)
connect(RFSHOW, 0, CURI, 0); connect(CURI, 0, SHOWM, 0); connect(SHOWM, 0, SHOWS, 0); connect(SHOWS, 0, PMENU, 0)
connect(RFSHOW, 0, SAVECLR, 0); connect(SAVECLR, 0, SAVEM, 0)

# coll output (left outlet) feeds: the menu builder (RFGATE), the recall (RCGATE) and the persist builder (PSGATE);
# each is opened only while its job runs, so one coll serves all three.
connect(COLL, 0, RFGATE, 1)

# -- persist: flat copy of the coll -> pattr (blob). The pattr's own output is gated off while we write it.
PS = pobj("t b b b b", 300, 120, 70, ins=1, outs=4, outtype=["bang"] * 4)
PSUZI = pobj("uzi %d" % PRESET_SLOTS, 300, 145, 60, ins=2, outs=3, outtype=["bang", "bang", "int"])
PSGRP = pobj("zl group 256 @zlmaxsize %d" % (PRESET_SLOTS * SLOT_ATOMS + 64), 300, 195, 200, ins=2, outs=2)
# the group size can only go above 256 once zlmaxsize is set, so it is sent after loading; one more than the data,
# so it never outputs by itself: only the flush bang (after the last slot) outputs the whole list
PSLB = pobj("loadbang", 520, 170, 60, ins=1, outs=1, outtype=["bang"])
PSSZ = pmsg("%d" % (PRESET_SLOTS * SLOT_ATOMS + 1), 520, 195, 50)
PSGATE = pobj("gate 1 0", 420, 170, 60, ins=2, outs=1)
PSON = pmsg("1", 500, 120, 30); PSOFF = pmsg("0", 540, 120, 30)
PSOUTOFF = pmsg("0", 580, 145, 30); PSOUTON = pmsg("1", 620, 145, 30)
PSFLUSH = pobj("t b", 300, 170, 30, outtype=["bang"])
connect(PS, 3, PSON, 0); connect(PSON, 0, PSGATE, 0)
connect(PS, 3, PSOUTOFF, 0)
connect(PS, 2, PSUZI, 0); connect(PSUZI, 2, COLL, 0)
connect(COLL, 0, PSGATE, 1); connect(PSGATE, 0, PSGRP, 0)
connect(PS, 1, PSFLUSH, 0); connect(PSFLUSH, 0, PSGRP, 0)           # bang: output what was collected
connect(PSGRP, 0, PDATA, 0)
connect(PSLB, 0, PSSZ, 0); connect(PSSZ, 0, PSGRP, 1)
connect(PS, 0, PSOFF, 0); connect(PSOFF, 0, PSGATE, 0)
connect(PS, 0, PSOUTON, 0)
# the gate on the pattr's output (open except while we write)
PDGATE = pobj("gate 1 1", 0, 430, 60, ins=2, outs=1)
connect(PSOUTOFF, 0, PDGATE, 0); connect(PSOUTON, 0, PDGATE, 0)
connect(PDATA, 0, PDGATE, 1)

# -- restore: pattr blob (32 x SLOT_ATOMS atoms) -> coll. Anything of another length is ignored.
RSFLAG = pobj("i 0", 200, 460, 40, ins=2, outs=1, outtype=["int"])
RST = pobj("t l l", 0, 460, 50, ins=1, outs=2)
RSLEN = pobj("zl len @zlmaxsize %d" % (PRESET_SLOTS * SLOT_ATOMS + 64), 60, 485, 150, ins=2, outs=2)
RSOK = pobj("expr $i1 == %d" % (PRESET_SLOTS * SLOT_ATOMS), 60, 510, 120)
RSG = pobj("gate", 0, 535, 40, ins=2, outs=1)
RSGO = pobj("t b l b", 0, 560, 60, ins=1, outs=3, outtype=["bang", "", "bang"])
RSONE = pmsg("1", 200, 585, 30)
RSZERO = pmsg("0", 260, 585, 30)
RSITER = pobj("zl iter %d @zlmaxsize %d" % (SLOT_ATOMS, PRESET_SLOTS * SLOT_ATOMS + 64), 60, 585, 160, ins=2, outs=2)
RSCH = pobj("t b l", 60, 610, 50, ins=1, outs=2, outtype=["bang", ""])
RSACC = pobj("i 0", 60, 635, 40, ins=2, outs=1, outtype=["int"])
RSINC = pobj("+ 1", 60, 660, 40, ins=2, outs=1)
RSJOIN = pobj("zl join", 60, 685, 60, ins=2, outs=2)
connect(PDGATE, 0, RST, 0)
connect(RST, 1, RSLEN, 0); connect(RSLEN, 0, RSOK, 0); connect(RSOK, 0, RSG, 0)
connect(RST, 0, RSG, 1)
connect(RSG, 0, RSGO, 0)
connect(RSGO, 2, RSONE, 0); connect(RSONE, 0, RSFLAG, 1)             # restored: no defaults needed
connect(RSGO, 2, RSZERO, 0); connect(RSZERO, 0, RSACC, 1)            # slot counter from 0
connect(RSGO, 1, RSITER, 0)
connect(RSITER, 0, RSCH, 0)
connect(RSCH, 1, RSJOIN, 1)
connect(RSCH, 0, RSACC, 0); connect(RSACC, 0, RSINC, 0); connect(RSINC, 0, RSACC, 1); connect(RSINC, 0, RSJOIN, 0)
connect(RSJOIN, 0, COLL, 0)                                          # "n name v…" stores entry n
connect(RSGO, 0, RF, 0)                                              # then rebuild the menus

# -- on device load: ask the pattr for its data; if nothing valid came back, fill all 32 with the default sound
LD = pobj("delay 300", 700, 400, 70, ins=2, outs=1, outtype=["bang"])
LDT = pobj("t b b b", 700, 425, 60, ins=1, outs=3, outtype=["bang"] * 3)
LDZ = pmsg("0", 780, 450, 30)
LDSEL = pobj("sel 0", 700, 475, 40, ins=2, outs=2, outtype=["bang", ""])
DEFU = pobj("uzi %d" % PRESET_SLOTS, 700, 500, 60, ins=2, outs=3, outtype=["bang", "bang", "int"])
DEFM = pmsg("$1 Init " + DEFAULT_VALUES, 700, 525, 600)
DEFT = pobj("t b b", 640, 500, 40, ins=1, outs=2, outtype=["bang", "bang"])
connect(THIS, 0, LD, 0); connect(LD, 0, LDT, 0)
connect(LDT, 2, LDZ, 0); connect(LDZ, 0, RSFLAG, 1)
connect(LDT, 1, PDATA, 0)                                            # bang: the pattr outputs its data -> restore
connect(LDT, 0, RSFLAG, 0); connect(RSFLAG, 0, LDSEL, 0)
connect(LDSEL, 0, DEFT, 0)
connect(DEFT, 1, DEFU, 0); connect(DEFU, 2, DEFM, 0); connect(DEFM, 0, COLL, 0)
connect(DEFT, 0, PS, 0); connect(DEFT, 0, RF, 0)                     # keep them, show them

# -- recall n (1..32), always on the main thread: coll entry -> name field + every control
RC = pobj("t i i i b", 1000, 400, 80, ins=1, outs=4, outtype=["int", "int", "int", "bang"])
RCON = pmsg("1", 1100, 425, 30); RCOFF = pmsg("0", 1140, 425, 30)
RCGATE = pobj("gate 1 0", 1000, 450, 60, ins=2, outs=1)
RCSL = pobj("zl slice 1", 1000, 475, 70, ins=2, outs=2)
RCNAME = pobj("prepend set", 1000, 500, 80)
RCPOST = pobj("t i i b", 1000, 550, 60, ins=1, outs=3, outtype=["int", "int", "bang"])
RCSTAT = pobj("sprintf set LOADED %02d", 1000, 575, 140, ins=1, outs=1)
connect(RC, 3, RCON, 0); connect(RCON, 0, RCGATE, 0)
connect(RC, 2, COLL, 0)
connect(COLL, 0, RCGATE, 1); connect(RCGATE, 0, RCSL, 0)
connect(RCSL, 1, UNPV, 0)                                            # values -> controls
connect(RCSL, 0, RCNAME, 0); connect(RCNAME, 0, NAMEF, 0)            # name -> NAME field
connect(RC, 1, RCOFF, 0); connect(RCOFF, 0, RCGATE, 0)
connect(RC, 0, RCPOST, 0)
connect(RCPOST, 1, CUR, 0)                                           # current preset (also kept with the set)
connect(RCPOST, 0, RCSTAT, 0); connect(RCSTAT, 0, STT, 0)
RCSHOW = pobj("- 1", 1080, 575, 40, ins=2, outs=1)
RCSHOWS = pobj("prepend set", 1080, 600, 80)
connect(RCPOST, 1, RCSHOW, 0); connect(RCSHOW, 0, RCSHOWS, 0); connect(RCSHOWS, 0, PMENU, 0)

# choosing in the top menu loads (menu index 0..31 -> preset 1..32)
PMADD = pobj("+ 1", 200, 560, 40, ins=2, outs=1)
connect(PMENU, 0, PMADD, 0); connect(PMADD, 0, RC, 0)

# -- save to n: entry "n name v…" from NAME and the current control values
SV = pobj("t i i i b b", 1300, 400, 100, ins=1, outs=5, outtype=["int", "int", "int", "bang", "bang"])
SVJ0 = pobj("zl join", 1300, 450, 60, ins=2, outs=2)                 # name + values
SVJ1 = pobj("zl join", 1300, 475, 60, ins=2, outs=2)                 # n + name + values
SVTXT = pobj("route text", 1420, 425, 70, ins=2, outs=2)
SVEMPTY = pobj("route bang", 1420, 450, 70, ins=2, outs=2)
SVUNT = pmsg("symbol Untitled", 1500, 475, 100)
SVSYM = pobj("tosymbol", 1420, 475, 60)
connect(SV, 4, PAKV, 0)                                              # bang: current values
connect(PAKV, 0, SVJ0, 1)
connect(SV, 3, NAMEF, 0)                                             # bang: textedit outputs its text
connect(NAMEF, 0, SVTXT, 0)
connect(SVTXT, 0, SVEMPTY, 0); connect(SVTXT, 1, SVEMPTY, 0)
connect(SVEMPTY, 0, SVUNT, 0); connect(SVUNT, 0, SVJ0, 0)
connect(SVEMPTY, 1, SVSYM, 0); connect(SVSYM, 0, SVJ0, 0)
connect(SVJ0, 0, SVJ1, 1)
connect(SV, 2, SVJ1, 0); connect(SVJ1, 0, COLL, 0)
SVDONE = pobj("t i b b", 1300, 525, 60, ins=1, outs=3, outtype=["int", "bang", "bang"])
SVSTAT = pobj("sprintf set SAVED %02d", 1300, 575, 140, ins=1, outs=1)
connect(SV, 1, SVDONE, 0)
connect(SVDONE, 2, PS, 0)                                            # keep (pattr)
connect(SVDONE, 1, RF, 0)                                            # menus show the new name
SVCUR = pobj("t i i", 1300, 550, 40, ins=1, outs=2, outtype=["int", "int"])
connect(SVDONE, 0, SVCUR, 0)
connect(SVCUR, 1, CUR, 0)                                            # the saved preset becomes the current one
connect(SVCUR, 0, SVSTAT, 0); connect(SVSTAT, 0, STT, 0)
SVSHOW = pobj("- 1", 1400, 575, 40, ins=2, outs=1)
SVSHOWS = pobj("prepend set", 1400, 600, 80)
connect(SVCUR, 1, SVSHOW, 0); connect(SVSHOW, 0, SVSHOWS, 0); connect(SVSHOWS, 0, PMENU, 0)
# SAVE TO menu: item 0 is the title, items 1..32 save to that preset; then the menu shows its title again
SMADD = pobj("sel 0", 500, 560, 40, ins=2, outs=2, outtype=["bang", ""])
SMT = pobj("t b i", 500, 585, 40, ins=1, outs=2, outtype=["bang", "int"])
SMCLR = pmsg("set 0", 560, 610, 50)
connect(SAVEM, 0, SMADD, 0); connect(SMADD, 1, SMT, 0)
connect(SMT, 1, SV, 0)
connect(SMT, 0, SMCLR, 0); connect(SMCLR, 0, SAVEM, 0)

# -- MIDI program change, parsed from the raw MIDI bytes: status 0xC0..0xCF, then one data byte = program 0..127
PCSPL = pobj("split 192 207", 1600, 400, 90, ins=3, outs=2)
PCDAT = pobj("split 0 127", 1700, 430, 80, ins=3, outs=2)
PCON = pmsg("1", 1600, 430, 30); PCOFF = pmsg("0", 1780, 460, 30)
PCGATE = pobj("gate", 1600, 490, 40, ins=2, outs=1)
PCTB = pobj("t i b", 1600, 515, 50, ins=1, outs=2, outtype=["int", "bang"])
PCOFF2 = pmsg("0", 1660, 540, 30)
PCRNG = pobj("split 0 %d" % (PRESET_SLOTS - 1), 1600, 540, 80, ins=3, outs=2)
PCADD = pobj("+ 1", 1600, 565, 40, ins=2, outs=1)
connect(MIDIIN, 0, PCSPL, 0)
connect(PCSPL, 0, PCON, 0); connect(PCON, 0, PCGATE, 0)              # program change status: open for one byte
connect(PCSPL, 1, PCDAT, 0)
connect(PCDAT, 1, PCOFF, 0); connect(PCOFF, 0, PCGATE, 0)            # any other status byte: close
connect(PCDAT, 0, PCGATE, 1)                                         # data bytes pass only after 0xCn
connect(PCGATE, 0, PCTB, 0)
connect(PCTB, 1, PCOFF2, 0); connect(PCOFF2, 0, PCGATE, 0)
# Sound first, on the MIDI thread, so it is in place before the note (notes wait 3 ms): the preset's values go
# from a second view of the same coll straight into each control's converter -> plugin. The knobs, menus, NAME
# and menu follow on the main thread (deferlow), with the control -> plugin gates closed, so that update never
# resends anything to the plugin (a newer program change may already have played).
PCT = pobj("t i i", 1600, 590, 50, ins=1, outs=2, outtype=["int", "int"])
HPCOLL = pobj("coll ---kickpresets", 1700, 615, 130, ins=1, outs=4, outtype=["", "", "", "bang"])
HPSL = pobj("zl slice 1", 1700, 640, 70, ins=2, outs=2)
HPUNP = pobj("unpack " + " ".join("0" if i else "0." for _, _, i in _ctrls), 1700, 665, 600, ins=1, outs=NV)
connect(PCTB, 0, PCRNG, 0); connect(PCRNG, 0, PCADD, 0); connect(PCADD, 0, PCT, 0)
connect(PCT, 1, HPCOLL, 0); connect(HPCOLL, 0, HPSL, 0); connect(HPSL, 1, HPUNP, 0)
# only values that differ from what the plugin has now are sent ([change] per control, kept in step with
# everything that reaches the plugin through the control's gate)
for k, (bid, _, isint) in enumerate(_ctrls):
    g, e = CTRL_PATH[bid]
    ch = pobj("change -99999" + ("" if isint else "."), 2000 + (k % 8) * 140, 1500 + (k // 8) * 60, 100, ins=1, outs=3)
    st = pobj("prepend set", 2000 + (k % 8) * 140, 1525 + (k // 8) * 60, 80)
    connect(HPUNP, k, ch, 0); connect(ch, 0, e, 0)
    connect(g, 0, st, 0); connect(st, 0, ch, 0)
PCDEF = pobj("qlim 40", 1600, 615, 60, ins=2, outs=1)   # main thread, at most every 40 ms, latest preset only
UIT = pobj("t b i b", 1600, 700, 60, ins=1, outs=3, outtype=["bang", "int", "bang"])
UICLOSE = pmsg("0", 1660, 725, 30); UIOPEN = pmsg("1", 1600, 725, 30)
connect(PCT, 0, PCDEF, 0); connect(PCDEF, 0, UIT, 0)
connect(UIT, 2, UICLOSE, 0)
connect(UIT, 1, RC, 0)
connect(UIT, 0, UIOPEN, 0)
for bid, (g, _) in CTRL_PATH.items():
    if bid in [c[0] for c in _ctrls]:
        connect(UICLOSE, 0, g, 0); connect(UIOPEN, 0, g, 0)

patcher = {
    "patcher": {
        "fileversion": 1,
        "appversion": {"major": 8, "minor": 6, "revision": 0, "architecture": "x64", "modernui": 1},
        "classnamespace": "box",
        "rect": [80.0, 80.0, 1400.0, 1000.0],
        "openrect": [0.0, 0.0, float(COLLAPSED_W), 169.0],
        "bglocked": 0, "openinpresentation": 1,
        "default_fontsize": 10.0, "default_fontface": 0, "default_fontname": "Arial Bold",
        "gridonopen": 1, "gridsize": [8.0, 8.0], "gridsnaponopen": 1, "objectsnaponopen": 1,
        "statusbarvisible": 2, "toolbarvisible": 1, "lefttoolbarpinned": 0, "toptoolbarpinned": 0,
        "righttoolbarpinned": 0, "bottomtoolbarpinned": 0, "toolbars_unpinned_last_save": 0,
        "tallnewobj": 0, "boxanimatetime": 200, "enablehscroll": 1, "enablevscroll": 1,
        "devicewidth": float(COLLAPSED_W),   # opens collapsed; live.thisdevice setwidth widens it when ENV is open
        "description": "KICK sampler (hosts KICK.vst3)",
        "digest": "", "tags": "", "style": "", "subpatcher_template": "",
        "assistshowspatchername": 0,
        "boxes": list(reversed(boxes)), "lines": lines,
        "dependency_cache": [], "latency": int(NOTE_DELAY * 48), "is_mpe": 0,   # latency reset for the current rate on load
        "minimum_live_version": "", "minimum_max_version": "", "platform_compatibility": 0,
        "autosave": 0,
    }
}

body = json.dumps(patcher, indent=1, ensure_ascii=False).encode("utf-8") + b"\n\x00"
data = (b"ampf" + struct.pack("<I", 4) + b"iiii" +
        b"meta" + struct.pack("<I", 4) + b"\x00\x00\x00\x00" +
        b"ptch" + struct.pack("<I", len(body)) + body)
open(OUT, "wb").write(data)
print("wrote", OUT, len(data), "bytes,", len(boxes), "boxes,", len(lines), "lines")
