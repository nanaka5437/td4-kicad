#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Generate a KiCad 10 hierarchical schematic of the original TD4 4-bit CPU.

Source: https://xyama.sakura.ne.jp/hp/4bitCPU_TD4.html  (M. Yamamoto, 2011.08)
The netlist was traced from the published drawing 4bitCPU_TD4x.gif.

HISTORICAL: this script drew the first version of the schematic. The sheets
are now maintained in Eeschema, so running it would throw those edits away.
It refuses to write over sheets that KiCad has saved unless you pass --force,
and it is kept only as a record of how the drawing was derived.
Use tools/check_net.py to verify the schematic after editing.
"""
import os, sys, uuid, collections
import kisch
from kisch import Sheet, load_sym

FORCE = "--force" in sys.argv
ARGS = [a for a in sys.argv[1:] if not a.startswith("-")]
OUT = (ARGS[0] if ARGS
       else os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PROJ = "TR4org"


def refuse_if_hand_edited():
    """The sheets are maintained in KiCad now - never clobber them silently."""
    if FORCE:
        return
    import glob
    for f in sorted(glob.glob(os.path.join(OUT, "*.kicad_sch"))):
        try:
            head = open(f, encoding="utf-8").read(400)
        except OSError:
            continue
        if '(generator "eeschema")' in head:
            raise SystemExit(
                "refusing to overwrite %s\n"
                "  These sheets are maintained in Eeschema now; regenerating\n"
                "  would discard the layout work done there.\n"
                "  Edit the schematic in KiCad and run tools/check_net.py,\n"
                "  or pass --force if you really mean to start over."
                % os.path.basename(f))

S74, DEV, SWL = "74xx.kicad_sym", "Device.kicad_sym", "Switch.kicad_sym"
CON, CONG, PWRL = "Connector.kicad_sym", "Connector_Generic.kicad_sym", "power.kicad_sym"

HC161 = load_sym("TD4:74HC161", S74, "74LS161", "74HC161")
HC153 = load_sym("TD4:74HC153", S74, "74LS153", "74HC153")
HC283 = load_sym("TD4:74HC283", S74, "74LS283", "74HC283")
HC138 = load_sym("TD4:74HC138", S74, "74HC138")
HC00  = load_sym("TD4:74HC00",  S74, "74LS00",  "74HC00")
HC04  = load_sym("TD4:74HC04",  S74, "74LS04",  "74HC04")
HC32  = load_sym("TD4:74HC32",  S74, "74LS32",  "74HC32")
HC74  = load_sym("TD4:74HC74",  S74, "74LS74",  "74HC74")
HC14  = load_sym("TD4:74HC14",  S74, "74HC14")

R   = load_sym("Device:R", DEV, "R")
C   = load_sym("Device:C", DEV, "C")
CP  = load_sym("Device:C_Polarized", DEV, "C_Polarized")
LED = load_sym("Device:LED", DEV, "LED")
DIO = load_sym("Device:D", DEV, "D")
FUSE = load_sym("Device:Polyfuse", DEV, "Polyfuse")
BUZ = load_sym("Device:Buzzer", DEV, "Buzzer")
SWP = load_sym("Switch:SW_Push", SWL, "SW_Push")
SPDT = load_sym("Switch:SW_SPDT", SWL, "SW_SPDT")
SPST = load_sym("Switch:SW_SPST", SWL, "SW_SPST")
DIP4 = load_sym("Switch:SW_DIP_x04", SWL, "SW_DIP_x04")
JACK = load_sym("Connector:Barrel_Jack", CON, "Barrel_Jack")
HDR16 = load_sym("Connector_Generic:Conn_02x08_Odd_Even", CONG, "Conn_02x08_Odd_Even")
HDR15 = load_sym("Connector_Generic:Conn_01x15", CONG, "Conn_01x15")
P5V = load_sym("power:+5V", PWRL, "+5V")
PGND = load_sym("power:GND", PWRL, "GND")
PFLAG = load_sym("power:PWR_FLAG", PWRL, "PWR_FLAG")

FP = {
    "dip14": "Package_DIP:DIP-14_W7.62mm",
    "dip16": "Package_DIP:DIP-16_W7.62mm",
    "dip20": "Package_DIP:DIP-20_W7.62mm",
    "r": "Resistor_SMD:R_0603_1608Metric",
    "fuse": "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal",
    "c": "Capacitor_SMD:C_0603_1608Metric",
    "c0805": "Capacitor_SMD:C_0805_2012Metric",
    "cfilm": "Capacitor_THT:C_Rect_L7.2mm_W4.5mm_P5.00mm_FKS2_FKP2_MKS2_MKP2",
    "cp": "Capacitor_SMD:CP_Elec_6.3x5.4",
    "led": "LED_SMD:LED_0603_1608Metric",
    "d": "Diode_SMD:D_SOD-323",
    "hdr16": "Connector_PinHeader_2.54mm:PinHeader_2x08_P2.54mm_Vertical",
    "hdr15": "Connector_PinHeader_2.54mm:PinHeader_1x15_P2.54mm_Vertical",
    "sw_t": "Button_Switch_THT:SW_PUSH_6mm",
    "sw_tog": "Button_Switch_THT:SW_Tactile_SPST_Angled_PTS645Vx58-2LFS",
    "dip": "Button_Switch_THT:SW_DIP_SPSTx04_Slide_9.78x12.34mm_W7.62mm_P2.54mm",
    "jack": "Connector_BarrelJack:BarrelJack_Horizontal",
    "buz": "Buzzer_Beeper:Buzzer_12x9.5RM7.6",
}

# JLCPCB basic parts for the ceramics
CAPPART = {
    "100n": ("CC0603KRX7R9BB104", "C14663", "YAGEO"),
    "1n":   ("CL10B102KB8NNNC", "C1588", "Samsung Electro-Mechanics"),
    "10u":  ("CL21A106KAYNNNE", "C15850", "Samsung Electro-Mechanics"),
    "100u": ("RVT100UF16V67RV0016", "C2887276", "Honor Elec"),
}


def capfields(key):
    mpn, lcsc, mfr = CAPPART[key]
    return {"MPN": mpn, "LCSC": lcsc, "Manufacturer": mfr}


PWRN = [0]


class Page(Sheet):
    def gnd(self, x, y):
        PWRN[0] += 1
        self.place("#PWR%03d" % PWRN[0], PGND, x, y, hide_value=True, hide_ref=True,
                   value="GND", in_bom=False)

    def v5(self, x, y):
        PWRN[0] += 1
        self.place("#PWR%03d" % PWRN[0], P5V, x, y, hide_value=True, hide_ref=True,
                   value="+5V", in_bom=False)

    def stub(self, inst, pin, dx, dy, name, glob=False, shape="passive"):
        x, y = inst.pin(pin)
        self.wire(x, y, x + dx, y + dy)
        a = 180 if dx < 0 else (0 if dx > 0 else (90 if dy < 0 else 270))
        if glob:
            self.glabel(x + dx, y + dy, name, a, shape)
        else:
            self.label(x + dx, y + dy, name, a)
        return (x + dx, y + dy)

    def to_gnd(self, inst, pin, dx=-8, dy=0):
        x, y = inst.pin(pin)
        self.wire(x, y, x + dx, y + dy)
        self.gnd(x + dx, y + dy)

    def to_v5(self, inst, pin, dx=-8, dy=0):
        x, y = inst.pin(pin)
        self.wire(x, y, x + dx, y + dy)
        self.v5(x + dx, y + dy)


def ic_pwr(pg, inst, vpin, gpin, up=3.81, dn=3.81):
    vx, vy = inst.pin(vpin); pg.wire(vx, vy, vx, vy - up); pg.v5(vx, vy - up)
    gx, gy = inst.pin(gpin); pg.wire(gx, gy, gx, gy + dn); pg.gnd(gx, gy + dn)


def ic_pwr_dec(pg, inst, vpin, gpin, cref, up=7.62, right=7.62, cval="100n"):
    """VCC pin -> node carrying +5V, with the decoupling cap hung straight off
    that node (no free-floating capacitor next to the part)."""
    vx, vy = inst.pin(vpin)
    ny = vy - up
    pg.wire(vx, vy, vx, ny)
    pg.wire(vx, ny, vx, ny - 2.54); pg.v5(vx, ny - 2.54)
    c = pg.place(cref, C, vx + right + 3.81, ny, 90, value=cval,
                 footprint=FP["c"], fields=capfields("100n"))
    pg.wire(vx, ny, *c.pin(1))
    gx, gy = c.pin(2)
    pg.wire(gx, gy, gx + 3.81, gy); pg.gnd(gx + 3.81, gy)
    gpx, gpy = inst.pin(gpin)
    pg.wire(gpx, gpy, gpx, gpy + 3.81); pg.gnd(gpx, gpy + 3.81)
    return c


def pwr_unit_dec(pg, ref, s, x, y, unit, value, cref, up=7.62, right=7.62):
    u = pg.place(ref, s, x, y, unit=unit, value=value, footprint=FP["dip14"],
                 hide_value=True)
    ic_pwr_dec(pg, u, "14", "7", cref, up, right)
    return u


def pwr_unit(pg, ref, s, x, y, unit, value):
    u = pg.place(ref, s, x, y, unit=unit, value=value, footprint=FP["dip14"],
                 hide_value=True)
    ic_pwr(pg, u, "14", "7")
    return u


def decouple(pg, ref, x, y):
    c = pg.place(ref, C, x, y, value="100n", footprint=FP["c"],
                 fields=capfields("100n"))
    p1, p2 = c.pin(1), c.pin(2)
    pg.wire(p1[0], p1[1], p1[0], p1[1] - 2.54); pg.v5(p1[0], p1[1] - 2.54)
    pg.wire(p2[0], p2[1], p2[0], p2[1] + 2.54); pg.gnd(p2[0], p2[1] + 2.54)
    return c


# 0603 chip LEDs, one family so the panel brightness stays consistent.
# colour -> (MPN, LCSC code, manufacturer, typical Vf @ 20 mA)
LEDPART = {
    "red":    ("XL-1608SURC-06", "C965799", "XINGLIGHT", "2.3V"),
    "green":  ("XL-1608UGC-04",  "C965804", "XINGLIGHT", "3.0V"),
    "yellow": ("XL-1608UYC-06",  "C965802", "XINGLIGHT", "2.4V"),
}


def _led(pg, dref, x, y, dval, hide_val=False):
    colour = dval.split("(")[-1].rstrip(")").strip() if "(" in dval else "red"
    mpn, lcsc, mfr, vf = LEDPART.get(colour, ("", "", "", ""))
    return pg.place(dref, LED, x, y, 90, value=colour.capitalize(),
                    footprint=FP["led"], hide_value=hide_val,
                    fields={"MPN": mpn, "LCSC": lcsc, "Manufacturer": mfr,
                            "Vf": vf, "Function": dval.split(" (")[0]})


def led_pullup(pg, pg_x, y_top, y_bot, rref, dref, rval, dval):
    """+5V -- R -- LED(anode top) -- y_bot   (indicator for an active-low net)"""
    r = pg.place(rref, R, pg_x, y_top + 5, value=rval, footprint=FP["r"])
    d = _led(pg, dref, pg_x, y_top + 15, dval)
    pg.wire(pg_x, y_top, *r.pin(1)); pg.v5(pg_x, y_top)
    pg.wire(*r.pin(2), *d.pin(2))
    pg.wire(*d.pin(1), pg_x, y_bot)


def led_pulldown(pg, pg_x, y_top, y_bot, rref, dref, rval, dval, hide_val=False):
    """y_top -- R -- LED(anode top) -- GND   (indicator for an active-high net)"""
    r = pg.place(rref, R, pg_x, y_top + 5, value=rval, footprint=FP["r"])
    d = _led(pg, dref, pg_x, y_top + 15, dval, hide_val)
    pg.wire(pg_x, y_top, *r.pin(1))
    pg.wire(*r.pin(2), *d.pin(2))
    pg.wire(*d.pin(1), pg_x, y_bot); pg.gnd(pg_x, y_bot)


# =====================================================================
def sheet_clock(um):
    pg = Page("td4_1_clock.kicad_sch", "A3", "Power supply / clock generator / reset", um["clock"])
    T = pg.text

    T(20, 22, "POWER SUPPLY", 2.6)
    j = pg.place("J1", JACK, 45, 40, value="DC +5V", footprint=FP["jack"])
    sw1 = pg.place("SW1", SPST, 72.5, 37.46, value="POWER", footprint=FP["sw_tog"])
    f1 = pg.place("F1", FUSE, 95, 37.46, 90, value="RLD60P050X 0.5A",
                  footprint=FP["fuse"])
    pg.wire(*j.pin(1), *sw1.pin(1))
    pg.wire(*sw1.pin(2), *f1.pin(1))
    pg.wire(*f1.pin(2), 115, 37.46)
    pg.wire(115, 37.46, 115, 30); pg.v5(115, 30)
    pg.wire(*j.pin(2), 60, 42.54); pg.wire(60, 42.54, 60, 55); pg.gnd(60, 55)
    pg.place("#FLG01", PFLAG, 115, 24, value="PWR_FLAG", hide_value=True, hide_ref=True,
             in_bom=False)
    pg.wire(115, 24, 115, 30)
    pg.place("#FLG02", PFLAG, 68, 55, 180, value="PWR_FLAG", hide_value=True,
             hide_ref=True, in_bom=False)
    pg.wire(68, 55, 60, 55)

    for i, (ref, val, s) in enumerate((("C1", "100u/16V", CP), ("C2", "100n", C))):
        x = 127.5 + i * 15
        c = pg.place(ref, s, x, 45, value=val,
                     footprint=FP["cp"] if i == 0 else FP["c"],
                     fields=capfields("100u" if i == 0 else "100n"))
        pg.wire(x, 37.46, *c.pin(1))
        pg.wire(*c.pin(2), x, 55); pg.gnd(x, 55)
        if i:
            pg.junction(127.5, 37.46)
    pg.wire(115, 37.46, 142.5, 37.46)
    pg.junction(115, 37.46)
    led_pulldown(pg, 160, 37.46, 60, "R1", "D1", "1k", "POWER (green)")
    pg.wire(142.5, 37.46, 160, 37.46)
    pg.junction(142.5, 37.46)

    # ---------------------------------------------------------- reset
    T(20, 85, "RESET", 2.6)
    r2 = pg.place("R2", R, 35, 100, value="1k", footprint=FP["r"])
    pg.wire(35, 92.5, *r2.pin(1)); pg.v5(35, 92.5)
    sw2 = pg.place("SW2", SWP, 35, 122.5, 90, value="RESET (red button)", footprint=FP["sw_t"])
    pg.wire(*r2.pin(2), *sw2.pin(2))
    pg.wire(*sw2.pin(1), 35, 135); pg.gnd(35, 135)
    r3 = pg.place("R3", R, 50, 110, 90, value="100k", footprint=FP["r"])
    pg.wire(35, 110, *r3.pin(1)); pg.junction(35, 110)
    c3 = pg.place("C3", C, 65, 122.5, value="10u/25V",
                  footprint=FP["c0805"], fields=capfields("10u"))
    pg.wire(*r3.pin(2), 65, 110)
    pg.wire(65, 110, *c3.pin(1))
    pg.wire(*c3.pin(2), 65, 135); pg.gnd(65, 135)
    r4 = pg.place("R4", R, 80, 110, 90, value="100k", footprint=FP["r"])
    pg.wire(65, 110, *r4.pin(1)); pg.junction(65, 110)
    g1 = pg.place("U15", HC14, 102.5, 110, unit=1, value="74HC14", footprint=FP["dip14"])
    pg.wire(*r4.pin(2), *g1.pin(1))
    g2 = pg.place("U15", HC14, 127.5, 110, unit=2, value="74HC14", footprint=FP["dip14"], hide_value=True)
    pg.wire(*g1.pin(2), *g2.pin(3))
    pg.wire(*g2.pin(4), 155, 110)
    led_pullup(pg, 155, 90, 110, "R5", "D2", "1k", "RESET (red)")
    pg.junction(155, 110)
    pg.wire(155, 110, 180, 110)
    pg.glabel(180, 110, "~{RESET}", 0, "output")

    # ---------------------------------------------------- manual clock
    T(20, 160, "CLOCK   (CR astable 1 Hz / 10 Hz, or single-step)", 2.6)
    r6 = pg.place("R6", R, 35, 180, value="1k", footprint=FP["r"])
    pg.wire(35, 172.5, *r6.pin(1)); pg.v5(35, 172.5)
    sw3 = pg.place("SW3", SWP, 35, 202.5, 90, value="MANUAL CLOCK (green button)", footprint=FP["sw_t"])
    pg.wire(*r6.pin(2), *sw3.pin(2))
    pg.wire(*sw3.pin(1), 35, 215); pg.gnd(35, 215)
    r7 = pg.place("R7", R, 50, 190, 90, value="10k", footprint=FP["r"])
    pg.wire(35, 190, *r7.pin(1)); pg.junction(35, 190)
    c4 = pg.place("C4", C, 65, 202.5, value="10u/25V",
                  footprint=FP["c0805"], fields=capfields("10u"))
    pg.wire(*r7.pin(2), 65, 190)
    pg.wire(65, 190, *c4.pin(1))
    pg.wire(*c4.pin(2), 65, 215); pg.gnd(65, 215)
    r8 = pg.place("R8", R, 80, 190, 90, value="100k", footprint=FP["r"])
    pg.wire(65, 190, *r8.pin(1)); pg.junction(65, 190)
    g4 = pg.place("U15", HC14, 102.5, 190, unit=4, value="74HC14", footprint=FP["dip14"], hide_value=True)
    pg.wire(*r8.pin(2), *g4.pin(9))
    r9 = pg.place("R9", R, 125, 190, 90, value="100", footprint=FP["r"])
    pg.wire(*g4.pin(8), *r9.pin(1))
    T(88, 183, "U15D", 1.6)

    # ------------------------------------------------- CR oscillator
    NRC = 50.0                                   # RC summing node
    r10 = pg.place("R10", R, 63.5, 250, 90, value="1M", footprint=FP["r"])
    g6 = pg.place("U15", HC14, 85, 250, unit=6, value="74HC14", footprint=FP["dip14"], hide_value=True)
    g5 = pg.place("U15", HC14, 115, 250, unit=5, value="74HC14", footprint=FP["dip14"], hide_value=True)
    pg.wire(NRC, 250, *r10.pin(1))
    pg.wire(*r10.pin(2), *g6.pin(13))
    pg.wire(*g6.pin(12), *g5.pin(11))
    T(78, 240, "U15F", 1.6); T(108, 240, "U15E", 1.6)
    # timing resistor + range switch, tapped off the U15F output
    pg.wire(100, 250, 100, 216)
    r11 = pg.place("R11", R, 85, 216, 90, value="33k *2", footprint=FP["r"])
    r12 = pg.place("R12", R, 85, 236, 90, value="330k *1", footprint=FP["r"])
    pg.wire(*r11.pin(2), 100, 216)
    pg.wire(*r12.pin(2), 96, 236); pg.wire(96, 236, 96, 250)
    sw4 = pg.place("SW4", SPDT, 65, 226, value="1Hz / 10Hz", footprint=FP["sw_tog"])
    pg.wire(*sw4.pin(1), 74, sw4.pin(1)[1]); pg.wire(74, sw4.pin(1)[1], 74, 216)
    pg.wire(74, 216, *r11.pin(1))
    pg.wire(*sw4.pin(3), 78, sw4.pin(3)[1]); pg.wire(78, sw4.pin(3)[1], 78, 236)
    pg.wire(78, 236, *r12.pin(1))
    pg.wire(*sw4.pin(2), NRC, 226); pg.wire(NRC, 226, NRC, 250)
    # 10u BP from the second inverter output back to the RC node
    # the oscillator timing cap stays a film type: MLCCs lose 20-40 % of their
    # value to DC bias / temperature, which would pull the clock frequency
    c5 = pg.place("C5", C, 108, 204, 90, value="1u film",
                  footprint=FP["cfilm"],
                  fields={"MPN": "B32529C0105J289", "LCSC": "C125386",
                          "Manufacturer": "EPCOS / TDK",
                          "Description": "1uF 63V PET film, P=5mm"})
    pg.wire(NRC, 226, NRC, 204); pg.wire(NRC, 204, *c5.pin(1))
    pg.wire(*c5.pin(2), 130, 204); pg.wire(130, 204, 130, 250)
    pg.wire(*g5.pin(10), 130, 250)
    r13 = pg.place("R13", R, 145, 250, 90, value="100", footprint=FP["r"])
    pg.wire(130, 250, *r13.pin(1))
    T(40, 270, "*1 : 283k = 330k // 2M      *2 : 28.3k = 33k // 200k", 1.8)
    T(40, 276, "CR oscillator: 74HC14 pair U15F / U15E.", 1.8)
    T(40, 282, "C5 is 1uF film; R10 / R11 / R12 are 10x the original 10uF values, "
               "so the RC product is unchanged.", 1.8)

    # ------------------------------------------------ AUTO / MANUAL
    sw5 = pg.place("SW5", SPDT, 190, 215, 180, value="AUTO / MANUAL", footprint=FP["sw_tog"])
    p_man = sw5.pin(3)          # upper contact  <- single step
    p_auto = sw5.pin(1)         # lower contact  <- oscillator
    pg.wire(*r9.pin(2), 172, 190); pg.wire(172, 190, 172, p_man[1])
    pg.wire(172, p_man[1], *p_man)
    pg.wire(*r13.pin(2), 165, 250); pg.wire(165, 250, 165, p_auto[1])
    pg.wire(165, p_auto[1], *p_auto)
    T(176, 205, "MANUAL", 1.5); T(176, 228, "AUTO", 1.5)
    pg.wire(*sw5.pin(2), 210, 215)
    g3 = pg.place("U15", HC14, 232, 215, unit=3, value="74HC14", footprint=FP["dip14"], hide_value=True)
    pg.wire(210, 215, *g3.pin(5))
    led_pullup(pg, 258, 195, 215, "R14", "D3", "1k", "CLOCK (green)")
    pg.wire(*g3.pin(6), 258, 215)
    pg.wire(210, 215, 210, 240)
    pg.glabel(210, 240, "CLK", 270, "output")
    T(222, 206, "U15C", 1.6)
    T(150, 262, "CLK is taken ahead of the LED driver,", 1.6)
    T(150, 267, "exactly as in the original drawing.", 1.6)

    pwr_unit_dec(pg, "U15", HC14, 320, 48, 7, "74HC14", "C6")
    T(300, 22, "74HC14 supply", 1.8)
    T(20, 290, "Sheet 1/5   -   traced from 4bitCPU_TD4x.gif", 1.6)
    return pg


# =====================================================================
def sheet_regs(um):
    pg = Page("td4_2_registers.kicad_sch", "A3",
              "Registers A / B / OUT and the program counter", um["regs"])
    defs = [("U1", "Register A", "~{LD_A}", "REGA", "GND", 20, 4),
            ("U2", "Register B", "~{LD_B}", "REGB", "GND", 30, 9),
            ("U3", "Output port", "~{LD_OUT}", "OUT", "GND", 40, 14),
            ("U4", "Program counter", "~{LD_PC}", "PC", "+5V", 50, 19)]
    for k, (ref, nm, ld, out, ent, rn, dn) in enumerate(defs):
        y = 62 + k * 62
        u = pg.place(ref, HC161, 110, y, value="74HC161", footprint=FP["dip16"],
                     hide_value=True)
        pg.text(30, y - 30, "%s   %s   -   74HC161" % (ref, nm), 2.3)
        ic_pwr_dec(pg, u, "16", "8", "C%d" % (10 + k))
        pg.stub(u, 1, -22, 0, "~{RESET}", True, "input")
        pg.stub(u, 2, -22, 0, "CLK", True, "input")
        for i, p in enumerate((3, 4, 5, 6)):
            pg.stub(u, p, -22, 0, "S%d" % i, True, "input")
        # CEP (7) and CET (10) tied together
        x7, y7 = u.pin(7); x10, y10 = u.pin(10)
        pg.wire(x7, y7, x7 - 12, y7); pg.wire(x10, y10, x10 - 12, y10)
        pg.wire(x7 - 12, y7, x7 - 12, y10)
        if ent == "GND":
            pg.wire(x7 - 12, y7, x7 - 12, y7 + 6); pg.gnd(x7 - 12, y7 + 6)
        else:
            pg.wire(x7 - 12, y10, x7 - 12, y10 - 6); pg.v5(x7 - 12, y10 - 6)
        # /LOAD with its yellow indicator
        lx, ly = u.pin(9)
        pg.wire(lx, ly, lx - 60, ly)
        pg.glabel(lx - 60, ly, ld, 180, "input")
        led_pullup(pg, lx - 48, ly - 22, ly, "R%d" % rn, "D%d" % dn, "1k",
                   "%s (yellow)" % ref)
        pg.junction(lx - 48, ly)
        # outputs: all four run right to a common label column, the indicator
        # chains hang below the wire bundle so nothing sits on a wire
        LBLX = 252.0
        ytop = y + 2
        for i, p in enumerate((14, 13, 12, 11)):
            ox, oy = u.pin(p)
            bx = 160 + i * 26
            pg.wire(ox, oy, LBLX, oy)
            pg.glabel(LBLX, oy, "%s%d" % (out, i), 0, "output")
            pg.wire(bx, oy, bx, ytop)
            pg.junction(bx, oy)
            led_pulldown(pg, bx, ytop, ytop + 22, "R%d" % (rn + 1 + i),
                         "D%d" % (dn + 1 + i), "1k", "%s%d (red)" % (out, i))
        tx, ty = u.pin(15); pg.noconn(tx, ty)
    pg.text(20, 288, "Every register loads the adder result S0..S3.  Only the PC counts "
                     "(CEP/CET high); A, B and OUT hold (CEP/CET low).   Sheet 2/5", 1.7)
    return pg


# =====================================================================
def sheet_alu(um):
    pg = Page("td4_3_alu.kicad_sch", "A3",
              "ALU - 4-to-1 selector, adder, carry flag and input port", um["alu"])
    for k, (ref, lo, hi) in enumerate((("U5", 0, 1), ("U6", 2, 3))):
        y = 70 + k * 100
        u = pg.place(ref, HC153, 100, y, value="74HC153", footprint=FP["dip16"])
        pg.text(76, y - 42, "%s   selector bits %d / %d" % (ref, lo, hi), 2.3)
        ic_pwr_dec(pg, u, "16", "8", "C%d" % (20 + k))
        pg.stub(u, 14, -26, 0, "SEL_A", True, "input")
        pg.stub(u, 2, -26, 0, "SEL_B", True, "input")
        pg.to_gnd(u, 1, -8); pg.to_gnd(u, 15, -8)
        pg.stub(u, 6, -26, 0, "REGA%d" % lo, True, "input")
        pg.stub(u, 5, -26, 0, "REGB%d" % lo, True, "input")
        pg.stub(u, 4, -26, 0, "IN%d" % lo)
        pg.to_gnd(u, 3, -8)
        pg.stub(u, 10, -26, 0, "REGA%d" % hi, True, "input")
        pg.stub(u, 11, -26, 0, "REGB%d" % hi, True, "input")
        pg.stub(u, 12, -26, 0, "IN%d" % hi)
        pg.to_gnd(u, 13, -8)
        pg.stub(u, 7, 20, 0, "ALU_A%d" % lo)
        pg.stub(u, 9, 20, 0, "ALU_A%d" % hi)

    ua = pg.place("U7", HC283, 215, 95, value="74HC283", footprint=FP["dip16"])
    pg.text(192, 60, "U7   4-bit full adder", 2.3)
    ic_pwr_dec(pg, ua, "16", "8", "C22")
    for i, p in enumerate((5, 3, 14, 12)):
        pg.stub(ua, p, -22, 0, "ALU_A%d" % i)
    for i, p in enumerate((6, 2, 15, 11)):
        pg.stub(ua, p, -22, 0, "D%d" % i, True, "input")
    x, y = ua.pin(7); pg.wire(x, y, x - 10, y); pg.wire(x - 10, y, x - 10, y - 6)
    pg.gnd(x - 10, y - 6)
    for i, p in enumerate((4, 1, 13, 10)):
        pg.stub(ua, p, 22, 0, "S%d" % i, True, "output")
    pg.stub(ua, 9, 22, 0, "CARRY")

    uf = pg.place("U8", HC74, 305, 95, unit=1, value="74HC74", footprint=FP["dip14"])
    pg.text(285, 73, "U8A   carry flag", 2.3)
    pg.stub(uf, 2, -20, 0, "CARRY")
    pg.stub(uf, 3, -20, 0, "CLK", True, "input")
    x, y = uf.pin(1); pg.wire(x, y, x, y + 10); pg.glabel(x, y + 10, "~{RESET}", 270, "input")
    pg.to_v5(uf, 4, 0, -6)
    pg.noconn(*uf.pin(5))
    qx, qy = uf.pin(6)
    pg.wire(qx, qy, qx + 34, qy)
    pg.glabel(qx + 34, qy, "~{CF}", 0, "output")
    led_pullup(pg, qx + 18, qy - 22, qy, "R60", "D24", "1k", "C FLG (red)")
    pg.junction(qx + 18, qy)

    uf2 = pg.place("U8", HC74, 305, 175, unit=2, value="74HC74", footprint=FP["dip14"], hide_value=True)
    pg.text(268, 150, "U8B   unused - all inputs to GND (as drawn)", 1.7)
    # /S (10), C (11), D (12) and /R (13) all collect on one bus to a single GND
    xL = uf2.pin(12)[0] - 10.16
    for p in (12, 11):
        x, y = uf2.pin(p); pg.wire(x, y, xL, y)
    sx, sy = uf2.pin(10)
    ytop = sy - 7.62
    pg.wire(sx, sy, sx, ytop); pg.wire(sx, ytop, xL, ytop)
    rx, ry = uf2.pin(13)
    ybot = ry + 7.62
    pg.wire(rx, ry, rx, ybot); pg.wire(rx, ybot, xL, ybot)
    pg.wire(xL, ytop, xL, ybot)
    pg.wire(xL, ybot, xL, ybot + 6.35)
    pg.gnd(xL, ybot + 6.35)
    pg.noconn(*uf2.pin(8)); pg.noconn(*uf2.pin(9))
    pwr_unit_dec(pg, "U8", HC74, 370, 44, 3, "74HC74", "C23")

    pg.text(20, 228, "INPUT PORT", 2.6)
    sw = pg.place("SW6", DIP4, 75, 252, value="I PRT (DIP-SW x4)", footprint=FP["dip"])
    xc = sw.pin(1)[0] - 14
    for i in range(4):
        pl = 4 - i                       # bit0 -> pin4 (bottom) .. bit3 -> pin1
        x, y = sw.pin(pl)
        pg.wire(x, y, xc, y)
    pg.wire(xc, sw.pin(1)[1], xc, sw.pin(4)[1])
    pg.wire(xc, sw.pin(1)[1], xc, sw.pin(1)[1] - 8)
    pg.v5(xc, sw.pin(1)[1] - 8)
    for i in range(4):
        pr = 5 + i                       # bit0 -> pin5 .. bit3 -> pin8
        x, y = sw.pin(pr)
        bx = 115 + i * 26
        pg.wire(x, y, bx, y)
        pg.junction(bx, y)
        pg.wire(bx, y, bx, 228)
        pg.label(bx, 228, "IN%d" % i, 90)
        rr = pg.place("R%d" % (61 + i), R, bx, y + 10, value="1k", footprint=FP["r"])
        pg.wire(bx, y, *rr.pin(1))
        pg.wire(*rr.pin(2), bx, y + 18); pg.gnd(bx, y + 18)
    pg.text(20, 288, "Selector code (SEL_B,SEL_A):  0 = register A, 1 = register B, "
                     "2 = input port, 3 = zero.   Adder B input = ROM immediate D0..D3.   Sheet 3/5", 1.7)
    return pg


# =====================================================================
def sheet_dec(um):
    pg = Page("td4_4_decoder.kicad_sch", "A3",
              "Instruction decoder, selector code and buzzer", um["dec"])
    pg.text(20, 22, "LOAD DECODER            opcode = D7(c3) D6(c2) D5(c1) D4(c0)", 2.4)

    # Every signal enters the sheet once and is distributed by real wire:
    # four vertical rails on the left, plus the /D6 rail generated by U10A.
    RAIL = {"D7": 40.0, "D6": 52.0, "D4": 64.0, "~{CF}": 76.0}
    RAIL_TOP, ND6X = 30.0, 120.0
    GX, GIN, GOUT = 170.0, 162.38, 177.62      # gate column and its pin columns
    taps = {k: [] for k in RAIL}
    taps["nD6"] = []

    def feed(name, pin_xy):
        """run a wire from a rail to a gate input"""
        rx = RAIL.get(name, ND6X)
        pg.wire(rx, pin_xy[1], pin_xy[0], pin_xy[1])
        taps[name].append(pin_xy[1])

    # ---- U10A : /D6 --------------------------------------------------
    g10a = pg.place("U10", HC00, 110, 45, unit=1, value="74HC00", footprint=FP["dip14"])
    a, b = g10a.pin(1), g10a.pin(2)
    pg.wire(a[0], a[1], a[0] - 10, a[1]); pg.wire(b[0], b[1], b[0] - 10, b[1])
    pg.wire(a[0] - 10, a[1], a[0] - 10, b[1])
    feed("D6", (a[0] - 10, b[1]))
    o = g10a.pin(3)
    pg.wire(o[0], o[1], ND6X, o[1])
    pg.text(86, 28, "U10A :  /D6   (both inputs tied)", 1.7)

    # ---- the four OR / NAND gates that read the rails ----------------
    g32d = pg.place("U11", HC32, GX, 70, unit=4, value="74HC32", footprint=FP["dip14"])
    feed("D6", g32d.pin(12)); feed("D7", g32d.pin(13))
    pg.stub(g32d, 11, 26, 0, "~{LD_A}", True, "output")
    pg.text(GX - 24, 55, "U11D :  /LOAD A = D6 + D7", 1.7)

    g32c = pg.place("U11", HC32, GX, 100, unit=3, value="74HC32",
                    footprint=FP["dip14"], hide_value=True)
    feed("nD6", g32c.pin(9)); feed("D7", g32c.pin(10))
    pg.stub(g32c, 8, 26, 0, "~{LD_B}", True, "output")
    pg.text(GX - 24, 85, "U11C :  /LOAD B = /D6 + D7", 1.7)

    g10b = pg.place("U10", HC00, GX, 130, unit=2, value="74HC00",
                    footprint=FP["dip14"], hide_value=True)
    feed("D7", g10b.pin(4)); feed("nD6", g10b.pin(5))
    pg.stub(g10b, 6, 26, 0, "~{LD_OUT}", True, "output")
    pg.text(GX - 24, 115, "U10B :  /LOAD OUT = /(D7 . /D6)", 1.7)

    # ---- /LOAD PC : NAND -> inverter -> NAND -------------------------
    g10c = pg.place("U10", HC00, GX, 165, unit=3, value="74HC00",
                    footprint=FP["dip14"], hide_value=True)
    feed("D6", g10c.pin(9)); feed("D7", g10c.pin(10))
    pg.text(GX - 24, 150, "U10C :  /(D7 . D6)", 1.7)

    g9a = pg.place("U9", HC00, 222, 165, unit=1, value="74HC00",
                   footprint=FP["dip14"], hide_value=True)
    a, b = g9a.pin(1), g9a.pin(2)
    pg.wire(a[0], a[1], a[0] - 8, a[1]); pg.wire(b[0], b[1], b[0] - 8, b[1])
    pg.wire(a[0] - 8, a[1], a[0] - 8, b[1])
    pg.wire(*g10c.pin(8), a[0] - 8, g10c.pin(8)[1])
    pg.text(200, 150, "U9A :  D7 . D6", 1.7)

    g11b = pg.place("U11", HC32, 222, 210, unit=2, value="74HC32",
                    footprint=FP["dip14"], hide_value=True)
    feed("~{CF}", g11b.pin(4)); feed("D4", g11b.pin(5))
    pg.text(150, 195, "U11B :  JC = /C + D4   (JMP always jumps, JNC only when C = 0)", 1.7)

    g10d = pg.place("U10", HC00, 285, 165, unit=4, value="74HC00",
                    footprint=FP["dip14"], hide_value=True)
    i12, i13 = g10d.pin(12), g10d.pin(13)
    o9a, o11b = g9a.pin(3), g11b.pin(6)
    pg.wire(o9a[0], o9a[1], 252, o9a[1])          # D7.D6 into the upper input
    pg.wire(252, o9a[1], 252, i12[1]); pg.wire(252, i12[1], i12[0], i12[1])
    pg.wire(o11b[0], o11b[1], 262, o11b[1])       # JC into the lower input
    pg.wire(262, o11b[1], 262, i13[1]); pg.wire(262, i13[1], i13[0], i13[1])
    pg.stub(g10d, 11, 26, 0, "~{LD_PC}", True, "output")
    pg.text(261, 150, "U10D :  /LOAD PC = /(D7 . D6 . JC)", 1.7)

    # ---- selector code ------------------------------------------------
    pg.text(20, 240, "SELECTOR CODE", 2.4)
    g32a = pg.place("U11", HC32, 120, 250, unit=1, value="74HC32",
                    footprint=FP["dip14"], hide_value=True)
    feed("D7", g32a.pin(1)); feed("D4", g32a.pin(2))
    ox, oy = g32a.pin(3)
    pg.wire(ox, oy, ox + 34, oy)
    pg.glabel(ox + 34, oy, "SEL_A", 0, "output")
    led_pulldown(pg, ox + 18, oy, oy + 22, "R70", "D25", "1k", "SEL A (green)")
    pg.text(96, 237, "U11A :  SEL_A = D7 + D4", 1.7)

    pg.glabel(200, 250, "D5", 180, "input")
    pg.wire(200, 250, 250, 250)
    pg.glabel(250, 250, "SEL_B", 0, "output")
    led_pulldown(pg, 225, 250, 272, "R71", "D26", "1k", "SEL B (green)")
    pg.text(198, 237, "SEL_B = D5 (direct)", 1.7)

    # ---- draw the rails themselves, one global label each -------------
    for name, rx in RAIL.items():
        ys = taps[name]
        pg.wire(rx, RAIL_TOP, rx, max(ys))
        pg.glabel(rx, RAIL_TOP, name, 90, "input")
    pg.wire(ND6X, g10a.pin(3)[1], ND6X, max(taps["nD6"]))

    # ------------------------------------------------------- buzzer
    pg.text(250, 22, "BUZZER  (output-port bit 3)", 2.4)
    swb = pg.place("SW7", SPST, 272, 42, value="BUZZER ON/OFF", footprint=FP["sw_tog"])
    pg.glabel(252, 42, "OUT3", 180, "input")
    pg.wire(252, 42, *swb.pin(1))
    n1 = pg.place("U9", HC00, 300, 95, unit=4, value="74HC00", footprint=FP["dip14"])
    n2 = pg.place("U9", HC00, 340, 95, unit=3, value="74HC00", footprint=FP["dip14"], hide_value=True)
    p12 = n1.pin(12)
    pg.wire(*swb.pin(2), p12[0], 42)
    pg.wire(p12[0], 42, p12[0], p12[1])
    r72 = pg.place("R72", R, 288, 54, value="10k", footprint=FP["r"])
    pg.wire(288, 42, *r72.pin(1))
    pg.wire(*r72.pin(2), 288, 64); pg.gnd(288, 64)
    o1 = n1.pin(11); i9 = n2.pin(9); i10 = n2.pin(10)
    jx = o1[0] + 6
    pg.wire(o1[0], o1[1], jx, o1[1])
    pg.wire(jx, i9[1], jx, i10[1])
    pg.wire(jx, i9[1], i9[0], i9[1])
    pg.wire(jx, i10[1], i10[0], i10[1])
    o2 = n2.pin(8)
    p13 = n1.pin(13)
    r1m = pg.place("R73", R, p13[0] - 10, 114, value="1M", footprint=FP["r"])
    pg.wire(p13[0], p13[1], p13[0] - 10, p13[1])
    pg.wire(p13[0] - 10, p13[1], *r1m.pin(1))
    r100k = pg.place("R74", R, jx, 114, value="100k", footprint=FP["r"])
    pg.wire(jx, o1[1], *r100k.pin(1))
    yrail = 130
    pg.wire(*r1m.pin(2), r1m.pin(2)[0], yrail)
    pg.wire(*r100k.pin(2), jx, yrail)
    cx = o2[0] + 12
    pg.wire(r1m.pin(2)[0], yrail, cx, yrail)
    cb = pg.place("C30", C, cx, 118, value="1n", footprint=FP["c"],
                  fields=capfields("1n"))
    pg.wire(*cb.pin(2), cx, yrail)
    pg.wire(o2[0], o2[1], cx, o2[1])
    pg.wire(cx, o2[1], *cb.pin(1))
    r100 = pg.place("R75", R, cx + 16, 95, 90, value="100", footprint=FP["r"])
    pg.wire(cx, o2[1], *r100.pin(1))
    spk = pg.place("LS1", BUZ, cx + 32, 97.54, value="PKM13EPY", footprint=FP["buz"])
    pg.wire(*r100.pin(2), *spk.pin(1))
    pg.wire(*spk.pin(2), spk.pin(2)[0], 112); pg.gnd(spk.pin(2)[0], 112)
    pg.text(286, 80, "U9D", 1.6); pg.text(330, 80, "U9C", 1.6)

    g = pg.place("U9", HC00, 350, 175, unit=2, value="74HC00",
                 footprint=FP["dip14"], hide_value=True)
    a, b = g.pin(4), g.pin(5)
    pg.wire(a[0], a[1], a[0] - 12, a[1]); pg.wire(b[0], b[1], b[0] - 12, b[1])
    pg.wire(a[0] - 12, a[1], a[0] - 12, b[1])
    pg.wire(a[0] - 12, b[1], a[0] - 20, b[1]); pg.gnd(a[0] - 20, b[1])
    pg.noconn(*g.pin(6))
    pg.text(305, 160, "U9B unused - inputs tied to GND", 1.7)

    pg.text(265, 190, "IC supply pins and decoupling", 1.7)
    pwr_unit_dec(pg, "U9", HC00, 285, 222, 5, "74HC00", "C31")
    pwr_unit_dec(pg, "U10", HC00, 330, 222, 5, "74HC00", "C32")
    pwr_unit_dec(pg, "U11", HC32, 375, 222, 5, "74HC32", "C33")
    pg.text(20, 292, "Sheet 4/5", 1.6)
    return pg


# =====================================================================
def sheet_rom(um):
    pg = Page("td4_5_rom.kicad_sch", "A2",
              "ROM - 16 x 8 diode matrix, jumper programmed", um["rom"])
    pg.text(25, 20, "PROGRAM ROM   -   16 words x 8 bits.  A fitted jumper pulls that data "
                    "line LOW while the row is selected; the 74HC540 re-inverts, so "
                    "jumper fitted = '1'.", 2.0)
    BANKX = [55.0, 205.0]
    Y0, DY = 42.0, 33.0
    for row in range(16):
        bank, idx = row // 8, row % 8
        hx = BANKX[bank] + 30.0
        hy = Y0 + idx * DY
        rail = hx + 30.0
        ledx = hx + 44.0
        pg.text(hx - 26, hy - 13, "ROM ADDR %02X" % row, 2.0)
        hdr = pg.place("JP%d" % (row + 1), HDR16, hx, hy, value="ROM%02X" % row,
                       footprint=FP["hdr16"], hide_value=True)
        for b in range(8):
            po = hdr.pin(2 * b + 1)
            pe = hdr.pin(2 * b + 2)
            pg.wire(po[0], po[1], po[0] - 14, po[1])
            pg.label(po[0] - 14, po[1], "DR%d" % (7 - b), 180)
            d = pg.place("D%d" % (100 + row * 8 + b), DIO, pe[0] + 8, pe[1], 180,
                         value="1N4148WS", footprint=FP["d"],
                         fields={"MPN": "1N4148WS", "LCSC": "C2128",
                                 "Manufacturer": "Jiangsu Changjing Electronics"},
                         hide_value=True, hide_ref=True)
            pg.wire(pe[0], pe[1], *d.pin(2))
            pg.wire(*d.pin(1), rail, pe[1])
            if b:
                pg.junction(rail, pe[1])
        pg.wire(rail, hdr.pin(2)[1], rail, hdr.pin(16)[1])
        ybot = hdr.pin(16)[1] + 6
        pg.wire(rail, hdr.pin(16)[1], rail, ybot)
        pg.wire(rail, ybot, ledx, ybot)
        pg.label(rail - 12, ybot, "~{ROW%02X}" % row, 180)
        pg.wire(rail, ybot, rail - 12, ybot)
        led_pullup(pg, ledx, ybot - 22, ybot, "R%d" % (200 + row), "D%d" % (300 + row),
                   "1k", "ADDR%02X (yellow)" % row)
        pg.junction(rail, ybot)

    # ---- 3-to-8 decoders --------------------------------------------
    for k, ref in enumerate(("U12", "U13")):
        x, y = 400.0, 70.0 + k * 95
        u = pg.place(ref, HC138, x, y, value="74HC138", footprint=FP["dip16"])
        pg.text(x - 24, y - 32, "%s   ROM address %s" % (ref, "00-07" if k == 0 else "08-0F"), 2.2)
        ic_pwr_dec(pg, u, "16", "8", "C%d" % (40 + k))
        pg.stub(u, 1, -24, 0, "PC0", True, "input")
        pg.stub(u, 2, -24, 0, "PC1", True, "input")
        pg.stub(u, 3, -24, 0, "PC2", True, "input")
        e0, e1 = u.pin(4), u.pin(5)
        pg.wire(e0[0], e0[1], e0[0] - 14, e0[1])
        pg.wire(e1[0], e1[1], e1[0] - 14, e1[1])
        pg.wire(e0[0] - 14, e0[1], e0[0] - 14, e1[1])
        if k == 0:
            pg.wire(e0[0] - 14, e1[1], e0[0] - 24, e1[1])
            pg.glabel(e0[0] - 24, e1[1], "PC3", 180, "input")
            pg.to_v5(u, 6, -14, 0)
        else:
            pg.wire(e0[0] - 14, e1[1], e0[0] - 14, e1[1] + 7)
            pg.gnd(e0[0] - 14, e1[1] + 7)
            pg.stub(u, 6, -24, 0, "PC3", True, "input")
        for i, p in enumerate((15, 14, 13, 12, 11, 10, 9, 7)):
            pg.stub(u, p, 20, 0, "~{ROW%02X}" % (k * 8 + i))

    # ---- pull-ups + inverting buffer ---------------------------------
    ex = pg.place("J2", HDR15, 150, 355, value="EX CONN (external ROM)", footprint=FP["hdr15"])
    pg.text(112, 326, "EX CONN", 2.2)
    for pin, nm in ((1, "PC0"), (2, "PC1"), (3, "PC2"), (4, "PC3")):
        x, y = ex.pin(pin)
        pg.wire(x, y, x - 20, y)
        pg.glabel(x - 20, y, nm, 180, "input")
    pg.noconn(*ex.pin(5))
    for i in range(8):
        x, y = ex.pin(6 + i)
        pg.wire(x, y, x - 20, y)
        pg.label(x - 20, y, "DR%d" % i, 180)
    pg.to_v5(ex, 14, -10, 0)
    pg.to_gnd(ex, 15, -10, 0)
    pg.text(112, 332, "pin 5 = A4, unused on the 16-word original", 1.7)

    pg.text(300, 187, "ROM data bus:  pull-ups and inverting buffer "
                      "(74HC04 x 2, replacing the 74HC540)", 2.2)
    INVX, INVY0, INVDY = 455.0, 230.0, 12.7
    DRLBLX, LBLX = 312.0, 574.0
    RY, V5Y, YTOP = 210.0, 202.0, 342.0
    invs = []
    for i in range(8):
        ref, unit = ("U14", i + 1) if i < 6 else ("U16", i - 5)
        g = pg.place(ref, HC04, INVX, INVY0 + i * INVDY, unit=unit, value="74HC04",
                     footprint=FP["dip14"], hide_value=True)
        invs.append(g)
        ip = [p for p in g.sym.pins
              if g.sym.unit_of_pin[p] == unit and g.sym.pins[p][4] == "input"][0]
        op = [p for p in g.sym.pins
              if g.sym.unit_of_pin[p] == unit and g.sym.pins[p][4] == "output"][0]
        x, y = g.pin(ip)
        # input: ROM bus line, with its pull-up tapped off on the way
        pg.wire(x, y, DRLBLX, y)
        pg.label(DRLBLX, y, "DR%d" % i, 180)
        cx = 430.0 - i * 15.0
        rp = pg.place("R%d" % (150 + i), R, cx, RY, value="10k", footprint=FP["r"])
        pg.wire(cx, y, *rp.pin(2))
        pg.wire(*rp.pin(1), cx, V5Y); pg.v5(cx, V5Y)
        # output: true data, with its indicator LED hanging below
        x, y = g.pin(op)
        pg.wire(x, y, LBLX, y)
        pg.glabel(LBLX, y, "D%d" % i, 0, "output")
        lx = 569.0 - i * 13.0
        pg.wire(lx, y, lx, YTOP)
        led_pulldown(pg, lx, YTOP, YTOP + 22, "R%d" % (160 + i), "D%d" % (320 + i),
                     "1k", "D%d (green)" % i, hide_val=True)
    pg.text(300, 195, "ROM bus pull-ups (10k x 8)", 1.9)
    pg.text(492, 300, "ROM DATA indicators  (green)", 1.9)
    # the four inverters left over in U16
    pg.text(215, 310, "U16C..U16F unused - inputs tied to GND", 1.7)
    for k, unit in enumerate((3, 4, 5, 6)):
        g = pg.place("U16", HC04, 250, 320 + k * 14, unit=unit, value="74HC04",
                     footprint=FP["dip14"], hide_value=True)
        ip = [p for p in g.sym.pins
              if g.sym.unit_of_pin[p] == unit and g.sym.pins[p][4] == "input"][0]
        op = [p for p in g.sym.pins
              if g.sym.unit_of_pin[p] == unit and g.sym.pins[p][4] == "output"][0]
        x, y = g.pin(ip); pg.wire(x, y, x - 8, y); pg.gnd(x - 8, y)
        pg.noconn(*g.pin(op))
    pwr_unit_dec(pg, "U14", HC04, 500, 130, 7, "74HC04", "C42")
    pwr_unit_dec(pg, "U16", HC04, 550, 130, 7, "74HC04", "C43")
    pg.text(25, 405, "Sheet 5/5", 1.6)
    return pg


# =====================================================================
def render_root(um, built):
    L = []
    A = L.append
    A('(kicad_sch')
    A('\t(version 20260306)')
    A('\t(generator "eeschema")')
    A('\t(generator_version "10.0")')
    A('\t(uuid %s)' % um["root"])
    A('\t(paper "A4")')
    A('\t(title_block')
    A('\t\t(title "TD4 4-bit CPU - original circuit")')
    A('\t\t(date "2026-07-26")')
    A('\t\t(rev "A")')
    A('\t\t(company "traced from xyama.sakura.ne.jp/hp/4bitCPU_TD4.html (M. Yamamoto 2011.08)")')
    A('\t)')
    A('\t(lib_symbols)')
    for x, y, s, sz in [
        (20, 26, "TD4  -  4 bit CPU   (original circuit)", 3.4),
        (20, 34, "Traced from 4bitCPU_TD4x.gif   -   xyama.sakura.ne.jp/hp/4bitCPU_TD4.html", 1.9),
        (20, 39, "15 ICs, 16 x 8 diode-matrix ROM with jumper programming, 4 bit data path", 1.9),
        (20, 225, "opcode = D7..D4, immediate = D3..D0.   D7/D6 select which register is loaded.", 1.9),
        (20, 231, "Selector code:  bit1 = D5,  bit0 = D7 + D4;   0 = reg A, 1 = reg B, 2 = input port, 3 = zero.", 1.9),
        (20, 239, "ADD A,Im / MOV A,B / IN A / MOV A,Im / MOV B,A / ADD B,Im / IN B / MOV B,Im /", 1.9),
        (20, 245, "OUT B / OUT Im / JNC Im / JMP Im", 1.9),
    ]:
        A('\t(text "%s"' % s)
        A('\t\t(exclude_from_sim no) (at %g %g 0)' % (x, y))
        A('\t\t(effects (font (size %g %g)) (justify left bottom))' % (sz, sz))
        A('\t\t(uuid %s)' % kisch._uid())
        A('\t)')
    y = 55
    for i, (key, pg) in enumerate(built):
        A('\t(sheet')
        A('\t\t(at 25 %g)' % y)
        A('\t\t(size 165 20)')
        A('\t\t(exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no)')
        A('\t\t(stroke (width 0.1524) (type solid))')
        A('\t\t(fill (color 0 0 0 0.0000))')
        A('\t\t(uuid %s)' % um["s_" + key])
        A('\t\t(property "Sheetname" "%s"' % pg.title)
        A('\t\t\t(at 25 %g 0)' % (y - 1))
        A('\t\t\t(effects (font (size 1.6 1.6)) (justify left bottom))')
        A('\t\t)')
        A('\t\t(property "Sheetfile" "%s"' % pg.filename)
        A('\t\t\t(at 25 %g 0)' % (y + 22))
        A('\t\t\t(effects (font (size 1.27 1.27)) (justify left top))')
        A('\t\t)')
        A('\t\t(instances')
        A('\t\t\t(project "%s"' % PROJ)
        A('\t\t\t\t(path "/%s" (page "%d"))' % (um["root"], i + 2))
        A('\t\t\t)')
        A('\t\t)')
        A('\t)')
        y += 32
    A('\t(sheet_instances')
    A('\t\t(path "/" (page "1"))')
    A('\t)')
    A('\t(embedded_fonts no)')
    A(')')
    return "\n".join(L) + "\n"


def main():
    refuse_if_hand_edited()
    um = {k: str(uuid.uuid4()) for k in
          ("root", "clock", "regs", "alu", "dec", "rom",
           "s_clock", "s_regs", "s_alu", "s_dec", "s_rom")}
    built = [(k, f(um)) for k, f in (("clock", sheet_clock), ("regs", sheet_regs),
                                     ("alu", sheet_alu), ("dec", sheet_dec),
                                     ("rom", sheet_rom))]
    seen = set()
    for key, pg in built:
        for inst, p in pg.symbols:
            if inst.ref.startswith("#"):
                continue
            k = (inst.ref, inst.unit)
            if k in seen:
                raise SystemExit("duplicate %s unit %d" % k)
            seen.add(k)
    # project symbol library so the TD4:* lib_ids resolve
    tdsyms = [HC161, HC153, HC283, HC138, HC00, HC04, HC32, HC74, HC14]
    L = ['(kicad_symbol_lib', '\t(version 20251024)',
         '\t(generator "kicad_symbol_editor")', '\t(generator_version "10.0")']
    for s in tdsyms:
        L.append('\t' + s.text.replace('\n', '\n\t'))
    L.append(')')
    libdir = os.path.join(OUT, "lib")
    os.makedirs(libdir, exist_ok=True)
    open(os.path.join(libdir, "TD4.kicad_sym"), "w", encoding="utf-8").write(
        '\n'.join(L) + '\n')
    open(os.path.join(OUT, "sym-lib-table"), "w", encoding="utf-8").write(
        '(sym_lib_table\n\t(version 7)\n'
        '\t(lib (name "TD4")(type "KiCad")(uri "${KIPRJMOD}/lib/TD4.kicad_sym")'
        '(options "")(descr "TD4 project symbols - 74HC parts"))\n)\n')
    open(os.path.join(OUT, PROJ + ".kicad_sch"), "w", encoding="utf-8").write(
        render_root(um, built))
    for key, pg in built:
        path = "/%s/%s" % (um["root"], um["s_" + key])
        open(os.path.join(OUT, pg.filename), "w", encoding="utf-8").write(
            pg.render(PROJ, path, path))
    n = sum(len([1 for i, p in pg.symbols if not i.ref.startswith("#")]) for k, pg in built)
    print("wrote root + %d sheets, %d symbol instances" % (len(built), n))


if __name__ == "__main__":
    main()
