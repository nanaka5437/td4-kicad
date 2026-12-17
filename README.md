# TD4 — 4-bit CPU (original circuit) as a KiCad 10 project

A KiCad 10 hierarchical schematic of the **TD4**, the 4-bit CPU from the book
*CPUの創りかた* (“How to Build a CPU”), transcribed from the published drawing by
M. Yamamoto: [xyama.sakura.ne.jp / 4bitCPU_TD4](https://xyama.sakura.ne.jp/hp/4bitCPU_TD4.html).

- 15 ICs, an external-ROM interface, and a 4-bit data path
- The 74HC10 and 74HC540 of the original are replaced by more readily available
  parts, following [cuboktahedron's note](https://note.com/cuboktahedron/n/n673aa0075633):
  a 74HC00 (plus one spare NAND as the inverter) and two 74HC04s
- Traced pixel by pixel from `4bitCPU_TD4x.gif` — wires, junction dots, IC outlines and pin numbers
- ERC: 0 errors and one intentional `D5` / `SEL_B` net-label warning

## Sheets

| Page | File | Contents |
|---|---|---|
| 1 | `TR4org.kicad_sch` | Root sheet (sub-sheet index, instruction-set notes) |
| 2 | `td4_1_clock.kicad_sch` | Power supply, clock generator (1 Hz / 10 Hz / single step), reset |
| 3 | `td4_2_registers.kicad_sch` | Registers A / B, output port, program counter (4 × 74HC161) |
| 4 | `td4_3_alu.kicad_sch` | 4:1 selector (2 × 74HC153), adder (74HC283), carry flag (74HC74), input port |
| 5 | `td4_4_decoder.kicad_sch` | Instruction decoder (74HC00 × 2 / 74HC32), selector code, buzzer |

## Layout

```
.
├── TR4org.kicad_pro          project file
├── TR4org.kicad_sch          root sheet
├── td4_1_clock.kicad_sch     … td4_4_decoder.kicad_sch  sub-sheets
├── TR4org.kicad_pcb          PCB layout
├── sym-lib-table             points at lib/TD4.kicad_sym
├── lib/
│   └── TD4.kicad_sym         74HC00/04/32/74/138/153/161/283
│                             (renamed copies of the stock KiCad symbols)
├── docs/
│   └── TD4_schematic.pdf     all five sheets as PDF
├── manufacturing/
│   └── jlcpcb/
│       ├── gerber/            Gerber and drill files for fabrication
│       └── production_files/  JLCPCB BOM, CPL, and Gerber archive
└── tools/
    ├── check_net.py          netlist + ERC check - run this after editing
    ├── gen_td4.py            the original generator, kept for reference only
    └── kisch.py              minimal KiCad schematic writer used by it
```

## How the circuit works

- Instruction = `D7..D4` (opcode) + `D3..D0` (immediate)
- `D7` / `D6` select which register is loaded:
  - `/LOAD A = D6 + D7`, `/LOAD B = /D6 + D7`
  - `/LOAD OUT = /(D7 · /D6)`, `/LOAD PC = /(D7 · D6 · (/C + D4))`
- ALU input selector code: `bit1 = D5`, `bit0 = D7 + D4`
  - `0` = register A, `1` = register B, `2` = input port, `3` = zero
- The adder's B input is the ROM immediate `D0..D3`
- The ROM is a diode matrix. Selecting a row pulls every data line that has a
  jumper fitted LOW; the 74HC540 re-inverts, so **a fitted jumper means “1”**
- Instructions: `ADD A,Im` / `MOV A,B` / `IN A` / `MOV A,Im` / `MOV B,A` /
  `ADD B,Im` / `IN B` / `MOV B,Im` / `OUT B` / `OUT Im` / `JNC Im` / `JMP Im`

## Editing and checking the schematic

**The schematic is maintained in Eeschema.** Open `TR4org.kicad_pro`, edit the
sheets, save. There is no generation step in the normal workflow.

After an edit, run ERC:

```bash
kicad-cli sch erc -o erc.rpt TR4org.kicad_sch
```

The `D5` / `SEL_B` label warning is intentional and described below.
`tools/check_net.py` records the pre-external-ROM netlist and is retained for
historical reference; it is not valid for the current design.

Refresh the PDF when the drawing changes:

```bash
kicad-cli sch export pdf -o docs/TD4_schematic.pdf TR4org.kicad_sch
```

## Fabrication data

The JLCPCB fabrication package is kept under `manufacturing/jlcpcb/`. Before
placing an order, regenerate it from the current PCB after running ERC and DRC,
then review the BOM, CPL, and Gerber archive. The tool-local
`manufacturing/jlcpcb/project.db` is intentionally excluded from Git.

## External ROM board

`J2` is the 1 × 15, 2.54 mm external-ROM interface. It mates with the
corresponding `EX CONN (ROM)` socket on the standalone
[TR4org-ROM](https://github.com/nanaka5437/TR4org-ROM) board.

### About `tools/gen_td4.py`

That script drew the first version of these sheets from the traced netlist. It
is kept as a record of how the drawing was derived, **not** as part of the
workflow — running it would discard the layout work done in Eeschema, so it
refuses to overwrite sheets that KiCad has saved unless you pass `--force`.

## Known notes

- ERC reports one “multiple net names” warning for `D5` / `SEL_B`. This is
  intentional: in the original drawing the ROM's `D5` line drives the selector's
  B input directly, so the same net legitimately carries both names.
- Unconnected pins: `TC` on the four 74HC161s, the three unused outputs of the
  74HC74, `A4` on the expansion connector, and the outputs of the gates left
  spare by the part substitution (one 74HC00 NAND and four 74HC04 inverters).
  All spare inputs are tied to GND.
- The whole board is surface mount apart from the connectors, switches, the
  DC jack, the fuse and C5: the logic is TI 74HC in SOIC-14 / SOIC-16 with
  MPN and LCSC fields filled in.
- Passives are SMD: 0603 resistors and ceramics, 0805 for the 10 µF parts,
  SOD-323 for the 128 ROM diodes, 0603 chip LEDs. C5, the clock timing
  capacitor, deliberately stays a PET film box — an MLCC there loses 20-40 %
  of its value to DC bias and temperature and would pull the clock frequency.
- MPN and LCSC fields are filled in for every IC, LED, ROM diode and
  capacitor. Only the resistors are still generic.
- Watch the stock on the two scarce parts before ordering: SN74HC153DR
  (LCSC C484751) and CD74HC283M96 (C543032) are down to double digits.
- The current PCB layout and JLCPCB fabrication package are included in this
  repository.

## Credits and origin

- Circuit: **M. Yamamoto**, “[CPUの創りかた TD4](https://xyama.sakura.ne.jp/hp/4bitCPU_TD4.html)” (2011.08)
- Original design: the TD4 from the book ***CPUの創りかた*** by Iku Watanami
  (渡波郁), Mynavi Publishing

This repository contains only a KiCad transcription of that schematic. Neither the
original drawing nor any content from the book is included. **Copyright in the
circuit itself remains with its authors** — please check the original author's
terms before redistributing.
