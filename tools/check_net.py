#!/usr/bin/env python
"""Check the schematic against the netlist traced from the original TD4 drawing.

Run it after editing the sheets in Eeschema:

    python tools/check_net.py            # exports a netlist itself, then checks
    python tools/check_net.py some.xml   # check an already exported netlist

It also runs ERC and reports the counts, so one command tells you whether an
edit changed any connection.
"""
import os, re, sys, glob, subprocess, tempfile, collections

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCH = os.path.join(ROOT, "TR4org.kicad_sch")


def find_kicad_cli():
    env = os.environ.get("KICAD_CLI")
    if env and os.path.exists(env):
        return env
    for c in ("C:/Program Files/KiCad/10.0/bin/kicad-cli.exe",
              "C:/Program Files/KiCad/9.0/bin/kicad-cli.exe",
              "/usr/bin/kicad-cli", "/usr/local/bin/kicad-cli",
              "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"):
        if os.path.exists(c):
            return c
    from shutil import which
    return which("kicad-cli")


def export_and_erc():
    """Export a netlist and run ERC; returns (xml_path, erc_counts)."""
    cli = find_kicad_cli()
    if not cli:
        raise SystemExit("kicad-cli not found - set KICAD_CLI or pass a netlist")
    tmp = tempfile.mkdtemp(prefix="td4check")
    xml = os.path.join(tmp, "netlist.xml")
    rpt = os.path.join(tmp, "erc.rpt")
    subprocess.run([cli, "sch", "export", "netlist", "--format", "kicadxml",
                    "-o", xml, SCH], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run([cli, "sch", "erc", "--severity-error", "--severity-warning",
                    "--format", "report", "-o", rpt, SCH],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    counts = collections.Counter()
    if os.path.exists(rpt):
        with open(rpt, encoding="utf-8", errors="replace") as f:
            counts = collections.Counter(re.findall(r"\[([a-z_]+)\]", f.read()))
    return xml, counts


ERC = None
if len(sys.argv) > 1:
    XML = sys.argv[1]
else:
    XML, ERC = export_and_erc()

E = {}
E["CLK"] = "U1.2 U2.2 U3.2 U4.2 U8.3 SW5.2 U15.5"
E["~{RESET}"] = "U1.1 U2.1 U3.1 U4.1 U8.1 U15.4 D2.1"
for i, p in enumerate((4, 1, 13, 10)):
    E["S%d" % i] = "U1.%d U2.%d U3.%d U4.%d U7.%d" % (3 + i, 3 + i, 3 + i, 3 + i, p)
E["~{LD_A}"] = "U1.9 U11.11 D4.1"
E["~{LD_B}"] = "U2.9 U11.8 D9.1"
E["~{LD_OUT}"] = "U3.9 U10.6 D14.1"
E["~{LD_PC}"] = "U4.9 U10.11 D19.1"
for i, (q, m5, m6) in enumerate(((14, 6, None), (13, 10, None), (12, None, 6), (11, None, 10))):
    mux = "U5.%d" % m5 if m5 else "U6.%d" % m6
    E["REGA%d" % i] = "U1.%d %s R%d.1" % (q, mux, 21 + i)
for i, (q, m5, m6) in enumerate(((14, 5, None), (13, 11, None), (12, None, 5), (11, None, 11))):
    mux = "U5.%d" % m5 if m5 else "U6.%d" % m6
    E["REGB%d" % i] = "U2.%d %s R%d.1" % (q, mux, 31 + i)
for i, q in enumerate((14, 13, 12, 11)):
    E["OUT%d" % i] = "U3.%d R%d.1" % (q, 41 + i) + (" SW7.1" if i == 3 else "")
for i, q in enumerate((14, 13, 12, 11)):
    extra = "U12.4 U12.5 U13.6" if i == 3 else "U12.%d U13.%d" % (i + 1, i + 1)
    E["PC%d" % i] = "U4.%d %s J2.%d R%d.1" % (q, extra, i + 1, 51 + i)
for i, (mux, sw) in enumerate((("U5.4", 5), ("U5.12", 6), ("U6.4", 7), ("U6.12", 8))):
    E["IN%d" % i] = "%s SW6.%d R%d.1" % (mux, sw, 61 + i)
for i, (mo, ai) in enumerate((("U5.7", 5), ("U5.9", 3), ("U6.7", 14), ("U6.9", 12))):
    E["ALU_A%d" % i] = "%s U7.%d" % (mo, ai)
E["SEL_A"] = "U5.14 U6.14 U11.3 R70.1"
E["CARRY"] = "U7.9 U8.2"
E["~{CF}"] = "U8.6 U11.4 D24.1"
dat = {0: "U7.6", 1: "U7.2", 2: "U7.15", 3: "U7.11",
       4: "U11.2 U11.5", 5: "U5.2 U6.2 R71.1",
       6: "U10.1 U10.2 U10.9 U11.12",
       7: "U10.4 U10.10 U11.1 U11.10 U11.13"}
# 74HC04 replacements for the 74HC540: U14 carries bits 0..5, U16 bits 6..7
BUF_IN = ["U14.1", "U14.3", "U14.5", "U14.9", "U14.11", "U14.13", "U16.1", "U16.3"]
BUF_OUT = ["U14.2", "U14.4", "U14.6", "U14.8", "U14.10", "U14.12", "U16.2", "U16.4"]
for i in range(8):
    E["D%d" % i] = "%s R%d.1 %s" % (BUF_OUT[i], 160 + i, dat[i])
E["nD6"] = "U10.3 U10.5 U11.9"
E["nD67"] = "U10.8 U9.1 U9.2"
E["D67"] = "U9.3 U10.12"
E["JC"] = "U11.6 U10.13"
for i in range(8):
    m = [BUF_IN[i], "R%d.2" % (150 + i), "J2.%d" % (6 + i)]
    for row in range(16):
        m.append("JP%d.%d" % (row + 1, 2 * (7 - i) + 1))
    E["DR%d" % i] = " ".join(m)
for row in range(16):
    ic, y = ("U12", (15, 14, 13, 12, 11, 10, 9, 7)[row]) if row < 8 else ("U13", (15, 14, 13, 12, 11, 10, 9, 7)[row - 8])
    m = ["%s.%d" % (ic, y), "D%d.1" % (300 + row)]
    for b in range(8):
        m.append("D%d.1" % (100 + row * 8 + b))
    E["~{ROW%02X}" % row] = " ".join(m)


# ---- clock / reset / power sub-circuits (sheet 1) -------------------
E["_mclk_raw"] = "R6.2 SW3.2 R7.1"
E["_mclk_filt"] = "R7.2 C4.1 R8.1"
E["_mclk_in"] = "R8.2 U15.9"
E["_mclk_out"] = "U15.8 R9.1"
E["_mclk_sw"] = "R9.2 SW5.3"
E["_osc_rc"] = "R10.1 SW4.2 C5.1"
E["_osc_in"] = "R10.2 U15.13"
E["_osc_mid"] = "U15.12 U15.11 R11.2 R12.2"
E["_osc_10hz"] = "SW4.1 R11.1"
E["_osc_1hz"] = "SW4.3 R12.1"
E["_osc_out"] = "U15.10 C5.2 R13.1"
E["_osc_sw"] = "R13.2 SW5.1"
E["_rst_raw"] = "R2.2 SW2.2 R3.1"
E["_rst_filt"] = "R3.2 C3.1 R4.1"
E["_rst_in"] = "R4.2 U15.1"
E["_rst_mid"] = "U15.2 U15.3"
E["_clk_led"] = "U15.6 D3.1"
E["_pwr_sw"] = "J1.1 SW1.1"
E["_pwr_fuse"] = "SW1.2 F1.1"
# ---- buzzer oscillator (sheet 4) -----------------------------------
E["_bz_en"] = "SW7.2 R72.1 U9.12"
E["_bz_osc_in"] = "U9.13 R73.1"
E["_bz_mid"] = "U9.11 U9.9 U9.10 R74.1"
E["_bz_rc"] = "R73.2 R74.2 C30.2"
E["_bz_out"] = "U9.8 C30.1 R75.1"
E["_bz_spk"] = "R75.2 LS1.1"

t = open(XML, encoding="utf-8").read()
nets = {}
for m in re.finditer(r'<net code="\d+" name="([^"]+)"[^>]*>(.*?)</net>', t, re.S):
    nm = m.group(1).split("/")[-1]
    nodes = set("%s.%s" % (a, b) for a, b in
                re.findall(r'ref="([^"]+)"\s+pin="([^"]+)"', m.group(2)))
    nets[nm] = nodes

# map pin -> netname for lookups
pin2net = {}
for nm, nd in nets.items():
    for p in nd:
        pin2net[p] = nm

bad = 0
for nm, expect in sorted(E.items()):
    want = set(expect.split())
    got = None
    # find the net that contains the first expected pin
    probe = sorted(want)[0]
    realnet = pin2net.get(probe)
    if realnet is None:
        print("MISSING net %-12s (%s not in any net)" % (nm, probe)); bad += 1; continue
    got = nets[realnet]
    missing = want - got
    extra = got - want
    if missing or extra:
        bad += 1
        print("NET %-12s (kicad: %s)" % (nm, realnet))
        if missing:
            print("    missing: %s" % " ".join(sorted(missing)))
        if extra:
            print("    extra  : %s" % " ".join(sorted(extra)))
print("---")
print("%d of %d expected nets differ" % (bad, len(E)))
if ERC is not None:
    print("ERC: %s" % (dict(ERC) or "clean"))
# sanity: nothing else huge
for nm, nd in nets.items():
    if len(nd) > 60 and nm not in ("GND", "+5V"):
        print("SUSPICIOUS big net", nm, len(nd))
sys.exit(1 if bad else 0)
