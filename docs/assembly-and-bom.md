# Fabrication, assembly and BOM notes

## Fabrication (JLCPCB standard 4-layer)

| Item | Value |
| --- | --- |
| Size | 130 x 95 mm, 3 mm corner radius (rev B) |
| Layers | 4: F.Cu signal + pours, In1.Cu solid GND, In2.Cu power (5V_LOGIC, MCU_5V, 3V3, VBAT regions), B.Cu signal + GND pour |
| Stackup | JLC04161H-7628 (1.6 mm) or equivalent |
| Copper | 2 oz (70 um) outer layers for the motor and battery currents, 0.5 oz inner |
| Thickness | 1.6 mm FR-4 |
| Min track / clearance | 0.25 mm signal tracks, 0.15 mm clearance (0.5-2.5 mm power tracks) |
| Min drill | 0.25 mm (two 0.55 mm GND vias at the BMI088); 0.3 mm / 0.6 mm everywhere else |
| Finish | ENIG recommended: flat pads for the 0.5 mm pitch ATmega2560 and VSSOP parts (HASL lead-free also works) |
| Solder mask / silk | green / white |

Files: `export/gerbers/` (Gerbers + Excellon drill, zipped as
`export/jetty-control-board-gerbers.zip`).

## Assembly

- SMT parts on the top side only: suitable for JLCPCB economic or standard
  PCBA. Files: `export/jetty-control-board-bom-jlc.csv` and
  `export/jetty-control-board-cpl-jlc.csv`.
- Through-hole parts are hand-soldered after SMT: XT60 J1, fuse holder F1,
  screw terminal J2, JST-XH J3-J6, pin headers J7, J8-J18, J21 and J22-J24.
- **Order the board assembled.** The ATmega2560 (TQFP-100, 0.5 mm pitch), the
  BMI088 (LGA) and the VSSOP parts are not practical to hand-solder. The USB-C
  receptacle J19 is SMT with through-hole shell tabs; let the assembler fit it.
- **First programming.** A new ATmega2560 has no bootloader. Burn it once
  through the ISP header J7 (test plan, stage E), then upload over USB-C.
- Fit the 15 A ATM mini blade fuse last, after ICT stage A.

## BOM notes

Part numbers are given as manufacturer part numbers (MPN). JLCPCB's BOM tool
matches MPNs to LCSC stock; confirm each match before ordering, especially:

| Ref | Part | Why this part | Check when ordering |
| --- | --- | --- | --- |
| U4-U7 | TI DRV8874PWPR | 37 V / 6 A peak H-bridge with built-in current mirror (no shunt resistors) and cycle-by-cycle limit | stock; HTSSOP-16 with exposed pad |
| U1 | TI TPS54560BDDAR | 60 V input headroom over a 16.8 V pack, 5 A for the Jetson, adjustable UVLO | HSOP-8 PowerPAD |
| U2 | TI LMR33630ADDAR | 3 A synchronous, 400 kHz, small external part count | "A" suffix = 400 kHz |
| U3 | AMS1117-3.3 | common, SOT-223, plenty for a light 3.3 V rail | JLC basic part |
| U8 | Microchip ATMEGA2560-16AU | the Arduino Mega's processor, so the firmware and IDE carry over | TQFP-100; check stock, it is often the long-lead item |
| Y1 | 16 MHz crystal, 3225, CL 12 pF | clock for 16 MHz and accurate UART baud rates | the load capacitors C48/C49 (18 pF) assume CL = 12 pF |
| U9 | ST USBLC6-2SC6 | ESD protection for USB D+/D- and VBUS | SOT-23-6 |
| U10 | WCH CH340C | USB-serial with internal clock, no crystal needed | SOIC-16, the "C" version |
| J19 | GCT USB4105-GF-A | USB-C receptacle, USB 2.0, top mount | any footprint-compatible 16-pin USB-C (check the pad pattern) |
| F2 | 500 mA PTC polyfuse, 1206 | limits current drawn from the laptop's USB port | |
| FB1 | Sunlord GZ1608D601TF (LCSC C1002) | ferrite bead for the analog supply AVCC, 600 ohm at 100 MHz | 0603; BLM18PG601SN1D not stocked |
| U11 | Bosch BMI088 | IMU designed for drones and robots with motor vibration | LGA-16, needs PCBA (not hand-solderable) |
| U12 | TI PCA9306DCUR | I2C level translation that keeps the open-drain behaviour | VSSOP-8 |
| U13, U14 | TI TXS0102DCUR | auto-direction translators for interrupts and UART | VSSOP-8 |
| Q1 | Infineon IPD90P04P4L-04 (LCSC C3289172, ATMA2 suffix) | 40 V P-FET, 4.3 mOhm max at VGS -10 V, DPAK | VGS max +/-16 V: D2 12 V zener keeps it below |
| L1 | Bourns SRP1265A-6R8M (LCSC C2041326) | 13.5 x 12.5 mm shielded, 6.8 uH, 9.5 mOhm | Isat 18 A (need >= 7 A). Replaced SRR1260-6R8Y, not stocked at JLCPCB |
| L2 | Bourns SRN8040-8R2Y | 8 x 8 mm, 8.2 uH | Isat >= 4 A |
| D4 | Diodes B560C-13-F | 60 V 5 A Schottky catch diode | SMC |
| D1 | SMBJ20A | 20 V stand-off TVS | unidirectional |
| C1, C2 | 330 uF 35 V electrolytic, 10 x 10.5 mm | bulk for motor PWM and braking | low ESR, 105 C |
| C4, C5, C13 | 4.7 uF / 10 uF 50 V X7R 1210 | buck input capacitors | 50 V rating keeps capacitance at 16.8 V |
| C8-C10 | 47 uF 10 V X5R 1210 | Jetson buck output | |
| F1 | Keystone 3568 holder + 15 A ATM mini blade fuse | replaceable, high current | |
| J1 | AMASS XT60-M (male, PCB) | matches the battery's female XT60 | |

Resistors 0603 1 % unless noted, capacitors 0603 X7R unless noted.
