"""Jetty rover control and power board: every part, value and net.

This file is the single source of truth. gen_sch.py turns it into the KiCad
schematic and build_pcb.py into the board. Pin keys are pin numbers or pin
names; a name that appears on several pins (GND) connects all of them.
Pins not listed get a no-connect flag.
"""

PROJECT = "jetty-control-board"
TITLE = "Jetty rover control and power board"
REV = "B"
DATE = "2026-12-26"

SHEETS = [
    ("power", "Power", "Battery input, protection, 5 V Jetson buck, 5 V logic buck, 3.3 V LDO"),
    ("motors", "Motors", "4 x DRV8874 H-bridge, encoder connectors"),
    ("mcu", "MCU and IO", "ATmega2560 at 16 MHz, reset, ISP header, 5 V and 3.3 V IO, user LEDs"),
    ("usb", "USB", "USB-C, ESD protection, CH340C USB-serial with auto-reset, USB power path"),
    ("sensors", "IMU and links", "BMI088 IMU, I2C and UART level shifting, Qwiic, Jetson UART"),
]

FP = {
    "DCU": "rover:VSSOP-8_2.3x2mm_P0.5mm_TI_DCU",   # TI DCU0008A land pattern (0.30 mm pads)
    "R": "Resistor_SMD:R_0603_1608Metric",
    "C": "Capacitor_SMD:C_0603_1608Metric",
    "C0805": "Capacitor_SMD:C_0805_2012Metric",
    "C1206": "Capacitor_SMD:C_1206_3216Metric",
    "C1210": "Capacitor_SMD:C_1210_3225Metric",
    "CP10": "Capacitor_SMD:CP_Elec_10x10.5",
    "LED": "LED_SMD:LED_0603_1608Metric",
    "TP": "TestPoint:TestPoint_Pad_D1.5mm",
    "HDR3": "Connector_PinHeader_2.54mm:PinHeader_1x03_P2.54mm_Vertical",
}

parts = []
_count = {}


def part(prefix, lib_id, value, fp, sheet, block, nets, **props):
    _count[prefix] = _count.get(prefix, 0) + 1
    p = dict(ref=f"{prefix}{_count[prefix]}", lib_id=lib_id, value=value, fp=fp,
             sheet=sheet, block=block, nets=nets, props=props)
    parts.append(p)
    return p


def R(value, a, b, sheet, block, fp=None, **kw):
    return part("R", "Device:R", value, fp or FP["R"], sheet, block, {"1": a, "2": b}, **kw)


def C(value, a, b, sheet, block, fp=None, **kw):
    return part("C", "Device:C", value, fp or FP["C"], sheet, block, {"1": a, "2": b}, **kw)


def LED(color, anode_net, sheet, block, res="1k", label=None):
    k = f"LED_{label}_A"
    R(res, anode_net, k, sheet, block)
    part("D", "Device:LED", color, FP["LED"], sheet, block, {"1": "GND", "2": k})


def TP(net, sheet, block):
    part("TP", "Connector:TestPoint", net, FP["TP"], sheet, block, {"1": net})


# ---------------------------------------------------------------- power
S = "power"
part("J", "Connector_Generic:Conn_01x02", "XT60 battery 4S", "Connector_AMASS:AMASS_XT60-M_1x02_P7.20mm_Vertical",
     S, "input", {"1": "GND", "2": "VBAT_IN"}, MPN="XT60-M")   # pin 1 = chamfered end = negative (XT60 convention: square end +)
part("F", "Device:Fuse", "15A mini blade", "Fuse:Fuseholder_Blade_Mini_Keystone_3568",
     S, "input", {"1": "VBAT_IN", "2": "VBAT_F"}, MPN="Keystone 3568 + 15 A ATM fuse")
part("D", "Device:D_Zener", "SMBJ20A", "Diode_SMD:D_SMB", S, "input", {"1": "VBAT", "2": "GND"}, MPN="SMBJ20A")
part("Q", "Transistor_FET:Q_PMOS_GDS", "IPD90P04P4L-04", "Package_TO_SOT_SMD:TO-252-2", S, "input",
     {"G": "Q1_G", "D": "VBAT_SH", "S": "VBAT"}, MPN="IPD90P04P4L-04")   # 4.3 mOhm (was AOD4185, 15 mOhm: too hot at 10 A+); review item 3: current shunt R57 sits between F1 and Q1
part("D", "Device:D_Zener", "BZT52C12", "Diode_SMD:D_SOD-123", S, "input", {"1": "VBAT", "2": "Q1_G"}, MPN="BZT52C12")
R("10k", "Q1_G", "GND", S, "input")
part("C", "Device:C_Polarized", "330uF 35V", FP["CP10"], S, "input", {"1": "VBAT", "2": "GND"})
part("C", "Device:C_Polarized", "330uF 35V", FP["CP10"], S, "input", {"1": "VBAT", "2": "GND"})
LED("red", "VBAT", S, "input", res="4.7k", label="VBAT")
R("100k", "VBAT", "VBAT_SENSE", S, "input")
R("22k", "VBAT_SENSE", "GND", S, "input")
C("100nF", "VBAT_SENSE", "GND", S, "input")

# Jetson 5 V / 5 A buck, values from TI TPS54560B datasheet design example (SLVSCN6)
B = "jetson"
part("U", "Regulator_Switching:TPS54560BDDA", "TPS54560B", "Package_SO:Texas_R-PDSO-G8_EP2.95x4.9mm_Mask2.4x3.1mm", S, B,
     {"VIN": "VBAT", "GND": "GND", "EN": "U1_EN", "RT/CLK": "U1_RT", "FB": "U1_FB",
      "COMP": "U1_COMP", "BOOT": "U1_BOOT", "SW": "SW_JET"}, MPN="TPS54560BDDAR")
C("4.7uF 50V", "VBAT", "GND", S, B, fp=FP["C1210"])
C("4.7uF 50V", "VBAT", "GND", S, B, fp=FP["C1210"])
C("100nF 50V", "VBAT", "GND", S, B)
R("294k 1%", "VBAT", "U1_EN", S, B)
R("33.2k 1%", "U1_EN", "GND", S, B)
R("243k 1%", "U1_RT", "GND", S, B)
C("100nF", "U1_BOOT", "SW_JET", S, B)
part("D", "Device:D_Schottky", "B560C", "Diode_SMD:D_SMC", S, B, {"1": "SW_JET", "2": "GND"}, MPN="B560C-13-F")
part("L", "Device:L", "6.8uH 11.5A", "rover:L_Bourns_SRP1265A", S, B, {"1": "SW_JET", "2": "5V_JET"}, MPN="SRP1265A-6R8M")
for _ in range(3):
    C("47uF 10V", "5V_JET", "GND", S, B, fp=FP["C1210"])
R("53.6k 1%", "5V_JET", "U1_FB", S, B)
R("10.2k 1%", "U1_FB", "GND", S, B)
R("16.9k", "U1_COMP", "U1_CZ", S, B)
C("4.7nF", "U1_CZ", "GND", S, B)
C("47pF", "U1_COMP", "GND", S, B)
part("J", "Connector_Generic:Conn_01x02", "Jetson 5V out",
     "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal",
     S, B, {"1": "5V_JET", "2": "GND"})
LED("green", "5V_JET", S, B, label="5VJ")

# Logic 5 V / 3 A buck, values from TI LMR33630 datasheet table 9-2 (400 kHz, 5 V)
B = "logic"
part("U", "Regulator_Switching:LMR33630ADDA", "LMR33630A", None, S, B,
     {"VIN": "VBAT", "GND": "GND", "EN": "U2_EN", "PG": "U2_PG", "FB": "U2_FB",
      "VCC": "U2_VCC", "BOOT": "U2_BOOT", "SW": "SW_LOG"}, MPN="LMR33630ADDAR")
C("10uF 50V", "VBAT", "GND", S, B, fp=FP["C1210"])
C("220nF 50V", "VBAT", "GND", S, B)
R("100k", "VBAT", "U2_EN", S, B)
R("12k", "U2_EN", "GND", S, B)
C("1uF", "U2_VCC", "GND", S, B)
C("100nF", "U2_BOOT", "SW_LOG", S, B)
part("L", "Device:L", "8.2uH 3.9A", "Inductor_SMD:L_Bourns-SRN8040_8x8.15mm", S, B, {"1": "SW_LOG", "2": "5V_LOGIC"}, MPN="SRN8040-8R2Y")
for _ in range(4):
    C("22uF 10V", "5V_LOGIC", "GND", S, B, fp=FP["C1206"])
R("100k 1%", "5V_LOGIC", "U2_FB", S, B)
R("24.9k 1%", "U2_FB", "GND", S, B)
R("100k", "5V_LOGIC", "U2_PG", S, B)
LED("green", "5V_LOGIC", S, B, label="5VL")
part("D", "Device:D_Schottky", "SS34", "Diode_SMD:D_SMA", S, B, {"1": "MCU_5V", "2": "5V_LOGIC"}, MPN="SS34")

B = "ldo"
part("U", "Regulator_Linear:AMS1117-3.3", "AMS1117-3.3", None, S, B, {"VI": "5V_LOGIC", "VO": "3V3", "GND": "GND"}, MPN="AMS1117-3.3")
C("10uF", "5V_LOGIC", "GND", S, B, fp=FP["C0805"])
C("22uF", "3V3", "GND", S, B, fp=FP["C1206"])
C("100nF", "3V3", "GND", S, B)
LED("green", "3V3", S, B, label="3V3")

for n in ["VBAT_IN", "VBAT_F", "VBAT", "VBAT_SENSE", "U1_EN", "5V_JET", "U2_PG", "5V_LOGIC", "MCU_5V", "3V3"]:
    TP(n, S, "tp")
for _ in range(4):
    TP("GND", S, "tp")

# ---------------------------------------------------------------- motors
S = "motors"
MOTORS = [("A", "BL", "D6", "D5", "D2", "A8", "D22", "A1"),
          ("B", "FL", "D8", "D7", "D3", "A9", "D23", "A2"),
          ("C", "FR", "D12", "D11", "D18", "A10", "D24", "A3"),
          ("D", "BR", "D46", "D44", "D19", "A11", "D25", "A4")]
for m, pos, *_ in MOTORS:
    B = f"m{m}"
    p = f"M{m}_"
    part("U", "rover:DRV8874PWP", "DRV8874", "Package_SO:HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP3.4x5mm_Mask2.46x2.31mm",
         S, B, {"1": p + "IN1", "2": p + "IN2", "3": "DRV_NSLEEP", "4": p + "NFAULT", "5": "DRV_VREF",
                "6": p + "IPROPI", "7": p + "IMODE", "8": p + "OUT1", "9": "GND", "10": p + "OUT2",
                "11": "VBAT", "12": p + "VCP", "13": p + "CPH", "14": p + "CPL", "15": "GND",
                "16": "5V_LOGIC", "17": "GND"}, MPN="DRV8874PWPR")
    C("100nF 50V", "VBAT", "GND", S, B)
    C("10uF 50V", "VBAT", "GND", S, B, fp=FP["C1210"])
    C("100nF 16V", p + "VCP", "VBAT", S, B)
    C("22nF 50V", p + "CPH", p + "CPL", S, B)
    R("0R", p + "IMODE", "GND", S, B)   # IMODE = GND: fixed off-time chopping, works at 100 % duty (review)
    R("1.8k 1%", p + "IPROPI", "GND", S, B)
    R("10k", p + "NFAULT", "MCU_5V", S, B)
    part("J", "Connector_Generic:Conn_01x06", f"Motor {m} ({pos})", "Connector_JST:JST_XH_B6B-XH-A_1x06_P2.50mm_Vertical",
         S, B, {"1": p + "OUT2", "2": "5V_LOGIC", "3": f"ENC{m}_A", "4": f"ENC{m}_B", "5": "GND", "6": p + "OUT1"})
    # rev B: OUT2 on pin 1 so the turned driver needs no crossover. Review item 7: pins 2 and 5 follow the
    # motor's cable as it arrives at the board (pin 2 encoder supply, pin 5 encoder GND; images/motor-encoder-pinout.png)
    R("10k", f"ENC{m}_A", "MCU_5V", S, B)
    R("10k", f"ENC{m}_B", "MCU_5V", S, B)

B = "shared"
R("10k 1%", "3V3", "DRV_VREF", S, B)
R("30k 1%", "DRV_VREF", "GND", S, B)
C("100nF", "DRV_VREF", "GND", S, B)
R("100k", "DRV_NSLEEP", "GND", S, B)
for n in ["DRV_VREF", "DRV_NSLEEP"]:
    TP(n, S, "tp")
for m, *_ in MOTORS:
    for s in ["IN1", "IN2", "OUT1", "OUT2", "IPROPI", "NFAULT"]:
        TP(f"M{m}_{s}", S, "tp")
    for s in ["A", "B"]:
        TP(f"ENC{m}_{s}", S, "tp")

# ---------------------------------------------------------------- MCU
# Rev B: the ATmega2560 is on the board. Every signal keeps the Arduino Mega pin it used on rev A,
# so the rover firmware and the Arduino IDE (board "Arduino Mega 2560") work unchanged.
ARDUINO = {f"D{i}": p for i, p in enumerate(
    ["PE0", "PE1", "PE4", "PE5", "PG5", "PE3", "PH3", "PH4", "PH5", "PH6", "PB4", "PB5", "PB6", "PB7",
     "PJ1", "PJ0", "PH1", "PH0", "PD3", "PD2", "PD1", "PD0",
     "PA0", "PA1", "PA2", "PA3", "PA4", "PA5", "PA6", "PA7",
     "PC7", "PC6", "PC5", "PC4", "PC3", "PC2", "PC1", "PC0", "PD7", "PG2", "PG1", "PG0",
     "PL7", "PL6", "PL5", "PL4", "PL3", "PL2", "PL1", "PL0", "PB3", "PB2", "PB1", "PB0"])}
ARDUINO.update({f"A{i}": f"PF{i}" for i in range(8)})
ARDUINO.update({f"A{i + 8}": f"PK{i}" for i in range(8)})

S = "mcu"
uses = {"A0": "VBAT_SENSE", "D26": "DRV_NSLEEP", "D20": "I2C_SDA_5V", "D21": "I2C_SCL_5V",
        "A12": "IMU_INT1_5V", "A13": "IMU_INT3_5V", "D14": "UART_TX_5V", "D15": "UART_RX_5V",
        "D27": "LED_USER1", "D28": "LED_USER2", "D0": "MCU_RXD0", "D1": "MCU_TXD0",
        "D50": "ISP_MISO", "D51": "ISP_MOSI", "D52": "ISP_SCK"}
for m, pos, in1, in2, ea, eb, nf, ip in MOTORS:
    uses.update({in1: f"M{m}_IN1", in2: f"M{m}_IN2", ea: f"ENC{m}_A", eb: f"ENC{m}_B", nf: f"M{m}_NFAULT", ip: f"M{m}_IPROPI"})
IO5 = ["A5", "A6", "D4", "D9", "D10", "D13", "D47", "D45", "D43", "D42"]   # rev B: ordered as they leave the MCU; D42 D43 D47 replace A7 A14 A15
for pin in IO5:
    uses[pin] = f"IO_{pin}"
# J22 order follows the pins around the chip (bottom edge left to right, then right edge bottom to top,
# then D53 from the left edge), so the tracks to the header run side by side instead of crossing
EXP_D = ["D49", "D48", "D38", "D41", "D40", "D37", "D36", "D35", "D34", "D33", "D32", "D31", "D30", "D39", "D29", "D53"]
EXP_A = ["A7", "A14", "A15"]
for pin in EXP_D + EXP_A:                 # review item 2: every spare pin reaches a header
    uses[pin] = f"EXP_{pin}"
uses.update({"D16": "SER2_TX", "D17": "SER2_RX"})
mcu_pins = {ARDUINO[k]: v for k, v in uses.items()}
mcu_pins.update({"VCC": "MCU_5V", "GND": "GND", "AVCC": "AVCC", "AREF": "AREF", "~{RESET}": "MCU_RST",
                 "XTAL1": "XTAL1", "XTAL2": "XTAL2"})
B = "mcu"
part("U", "MCU_Microchip_ATmega:ATmega2560-16A", "ATmega2560-16AU", "Package_QFP:TQFP-100_14x14mm_P0.5mm",
     S, B, mcu_pins, MPN="ATMEGA2560-16AU")
for _ in range(4):                      # one per VCC pin (10, 31, 61, 80)
    C("100nF", "MCU_5V", "GND", S, B)
C("10uF", "MCU_5V", "GND", S, B, fp=FP["C0805"])
part("FB", "Device:FerriteBead_Small", "600R@100MHz", "Inductor_SMD:L_0603_1608Metric", S, B,
     {"1": "MCU_5V", "2": "AVCC"}, MPN="BLM18PG601SN1D")
C("100nF", "AVCC", "GND", S, B)
C("100nF", "AREF", "GND", S, B)

B = "clock"
part("Y", "Device:Crystal_GND24", "16MHz", "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm", S, B,
     {"1": "XTAL1", "3": "XTAL2", "2": "GND", "4": "GND"}, MPN="16 MHz 3225 crystal, CL 12 pF, 20 ppm")
C("18pF", "XTAL1", "GND", S, B)   # CL 12 pF = 18 pF / 2 + about 3 pF stray
C("18pF", "XTAL2", "GND", S, B)

B = "reset"
R("10k", "MCU_RST", "MCU_5V", S, B)
part("D", "Diode:1N4148W", "1N4148W", "Diode_SMD:D_SOD-123", S, B, {"1": "MCU_5V", "2": "MCU_RST"}, MPN="1N4148W")
part("SW", "Switch:SW_Push", "Reset", "Button_Switch_SMD:SW_SPST_TL3342", S, B, {"1": "MCU_RST", "2": "GND"}, MPN="TL3342")
part("J", "Connector:AVR-ISP-6", "ISP", "Connector_PinHeader_2.54mm:PinHeader_2x03_P2.54mm_Vertical", S, B,
     {"MISO": "ISP_MISO", "VCC": "MCU_5V", "SCK": "ISP_SCK", "MOSI": "ISP_MOSI", "~{RST}": "MCU_RST", "GND": "GND"})

B = "misc"
LED("blue", "LED_USER1", S, B, label="U1")
LED("blue", "LED_USER2", S, B, label="U2")
for pin in IO5:
    part("J", "Connector_Generic:Conn_01x03", f"5V IO {pin}", FP["HDR3"], S, "io5",
         {"1": "GND", "2": "5V_LOGIC", "3": f"IO_{pin}"})
part("J", "Connector_Generic:Conn_02x04_Odd_Even", "3V3 out x4", "Connector_PinHeader_2.54mm:PinHeader_2x04_P2.54mm_Vertical",
     S, "io3", {"1": "3V3", "3": "3V3", "5": "3V3", "7": "3V3", "2": "GND", "4": "GND", "6": "GND", "8": "GND"})
for _ in range(4):
    part("H", "Mechanical:MountingHole", "M3", "MountingHole:MountingHole_3.2mm_M3", S, "holes", {})
for n in ["MCU_RST", "AVCC", "AREF"]:
    TP(n, S, "tp")

# ---------------------------------------------------------------- USB
S = "usb"
B = "usb"
part("J", "Connector:USB_C_Receptacle_USB2.0_16P", "USB-C", "Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal",
     S, B, {"VBUS": "VBUS", "GND": "GND", "SHIELD": "GND", "CC1": "USB_CC1", "CC2": "USB_CC2", "D+": "USB_DP", "D-": "USB_DM"},
     MPN="USB4105-GF-A")
R("5.1k", "USB_CC1", "GND", S, B)
R("5.1k", "USB_CC2", "GND", S, B)
part("U", "Power_Protection:USBLC6-2SC6", "USBLC6-2SC6", None, S, B,
     {"I/O1": "USB_DP", "I/O2": "USB_DM", "VBUS": "VBUS", "GND": "GND"}, MPN="USBLC6-2SC6")
part("F", "Device:Polyfuse", "500mA", "Fuse:Fuse_1206_3216Metric", S, B, {"1": "VBUS", "2": "VBUS_F"}, MPN="SMD1206P050TF")
part("D", "Device:D_Schottky", "SS14", "Diode_SMD:D_SMA", S, B, {"1": "MCU_5V", "2": "VBUS_F"}, MPN="SS14")
LED("green", "VBUS_F", S, B, label="USB")

B = "ch340"
part("U", "Interface_USB:CH340C", "CH340C", None, S, B,
     {"VCC": "MCU_5V", "GND": "GND", "V3": "CH_V3", "UD+": "USB_DP", "UD-": "USB_DM",
      "TXD": "CH_TXD", "RXD": "CH_RXD", "~{DTR}": "CH_DTR"}, MPN="CH340C")
C("100nF", "MCU_5V", "GND", S, B)
C("100nF", "CH_V3", "GND", S, B)
R("1k", "CH_TXD", "MCU_RXD0", S, B)
R("1k", "MCU_TXD0", "CH_RXD", S, B)
C("100nF", "CH_DTR", "MCU_RST", S, B)   # auto-reset: the IDE pulses DTR before each upload
for n in ["VBUS_F", "USB_DP", "USB_DM", "MCU_TXD0", "MCU_RXD0", "CH_DTR"]:
    TP(n, S, "tp")

# ---------------------------------------------------------------- sensors
S = "sensors"
B = "imu"
part("U", "Sensor_Motion:BMI088", "BMI088", None, S, B,
     {"VDD": "3V3", "VDDIO": "3V3", "GNDA": "GND", "GNDIO": "GND", "PS": "3V3", "~{CSB1}": "3V3",
      "SCK/SCL": "I2C_SCL_3V3", "SDI/SDA": "I2C_SDA_3V3", "SDO1": "IMU_SDO1", "SDO2": "IMU_SDO2",
      "INT1": "IMU_INT1", "INT3": "IMU_INT3"}, MPN="BMI088")
C("100nF", "3V3", "GND", S, B)
C("100nF", "3V3", "GND", S, B)
R("10k", "IMU_SDO1", "GND", S, B)
R("10k", "IMU_SDO2", "GND", S, B)

B = "i2c"
part("U", "Interface:PCA9306DC", "PCA9306", FP["DCU"], S, B,
     {"GND": "GND", "VREF1": "3V3", "SCL1": "I2C_SCL_3V3", "SDA1": "I2C_SDA_3V3",
      "SDA2": "I2C_SDA_5V", "SCL2": "I2C_SCL_5V", "VREF2": "PCA_VREF2", "EN": "PCA_VREF2"}, MPN="PCA9306DCUR")
R("200k", "MCU_5V", "PCA_VREF2", S, B)
C("100nF", "PCA_VREF2", "GND", S, B)
R("4.7k", "I2C_SDA_3V3", "3V3", S, B)
R("4.7k", "I2C_SCL_3V3", "3V3", S, B)
R("4.7k", "I2C_SDA_5V", "MCU_5V", S, B)
R("4.7k", "I2C_SCL_5V", "MCU_5V", S, B)
part("J", "Connector_Generic:Conn_01x04", "Qwiic 3V3 I2C", "Connector_JST:JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal",
     S, B, {"1": "GND", "2": "3V3", "3": "I2C_SDA_3V3", "4": "I2C_SCL_3V3"})

B = "shift"
part("U", "Logic_LevelTranslator:TXS0102DCU", "TXS0102", FP["DCU"], S, B,
     {"VCCA": "3V3", "VCCB": "MCU_5V", "GND": "GND", "OE": "3V3",
      "A1": "IMU_INT1", "B1": "IMU_INT1_5V", "A2": "IMU_INT3", "B2": "IMU_INT3_5V"}, MPN="TXS0102DCUR")
C("100nF", "3V3", "GND", S, B)
C("100nF", "MCU_5V", "GND", S, B)
part("U", "Logic_LevelTranslator:TXS0102DCU", "TXS0102", FP["DCU"], S, B,
     {"VCCA": "3V3", "VCCB": "MCU_5V", "GND": "GND", "OE": "3V3",
      "A1": "JET_RX", "B1": "UART_TX_5V", "A2": "JET_TX", "B2": "UART_RX_5V"}, MPN="TXS0102DCUR")
C("100nF", "3V3", "GND", S, B)
C("100nF", "MCU_5V", "GND", S, B)
part("J", "Connector_Generic:Conn_01x03", "Jetson UART 3V3", FP["HDR3"], S, B,
     {"1": "GND", "2": "JET_TX", "3": "JET_RX"})

for n in ["I2C_SDA_5V", "I2C_SCL_5V", "I2C_SDA_3V3", "I2C_SCL_3V3", "IMU_INT1", "IMU_INT3", "JET_TX", "JET_RX"]:
    TP(n, S, "tp")
for _ in range(2):
    TP("GND", S, "tp")

# ---------------------------------------------------------------- review changes (2026-12-26)
# Added at the end so every earlier reference designator keeps its number.

# Item 3: battery current monitor. INA226 on the 3.3 V I2C bus at 0x40 (A0 = A1 = GND), 2 milliohm shunt
# between the fuse and the reverse-polarity FET: 30 mV at the 15 A fuse rating (INA226 range 81.92 mV), 0.45 W.
S, B = "power", "imon"
R("2mR 1% 2W", "VBAT_F", "VBAT_SH", S, B, fp="Resistor_SMD:R_2512_6332Metric")
part("U", "Sensor_Energy:INA226", "INA226", "Package_SO:TSSOP-10_3x3mm_P0.5mm", S, B,
     {"1": "GND", "2": "GND", "4": "I2C_SDA_3V3", "5": "I2C_SCL_3V3", "6": "3V3", "7": "GND",
      "8": "VBAT_SH", "9": "VBAT_SH", "10": "VBAT_F"}, MPN="INA226AIDGSR")
C("100nF", "3V3", "GND", S, B)
TP("VBAT_SH", S, B)

# Item 2: expansion headers for the spare ATmega2560 pins, 5 V and GND beside the signals.
S, B = "mcu", "expansion"
exp = {"1": "5V_LOGIC", "2": "GND", "19": "5V_LOGIC", "20": "GND"}
exp.update({str(3 + i): f"EXP_{pin}" for i, pin in enumerate(EXP_D)})
part("J", "Connector_Generic:Conn_02x10_Odd_Even", "Expansion D29-D41 D48 D49 D53",
     "Connector_PinHeader_2.54mm:PinHeader_2x10_P2.54mm_Vertical", S, B, exp)
part("J", "Connector_Generic:Conn_01x04", "Serial2 5V", "Connector_PinHeader_2.54mm:PinHeader_1x04_P2.54mm_Vertical",
     S, B, {"1": "GND", "2": "5V_LOGIC", "3": "SER2_TX", "4": "SER2_RX"})
part("J", "Connector_Generic:Conn_01x05", "Analog A7 A14 A15", "Connector_PinHeader_2.54mm:PinHeader_1x05_P2.54mm_Vertical",
     S, B, {"1": "GND", "2": "5V_LOGIC", "3": "EXP_A7", "4": "EXP_A14", "5": "EXP_A15"})

# Item 4: two more Qwiic connectors in parallel with J20.
S, B = "sensors", "qwiic"
for _ in range(2):
    part("J", "Connector_Generic:Conn_01x04", "Qwiic 3V3 I2C", "Connector_JST:JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal",
         S, B, {"1": "GND", "2": "3V3", "3": "I2C_SDA_3V3", "4": "I2C_SCL_3V3"})

# Rails that need a PWR_FLAG for ERC (driven only by passives or connectors)
PWR_FLAGS = {"power": ["VBAT_IN", "GND", "VBAT", "VBAT_F", "VBAT_SH", "5V_JET", "5V_LOGIC", "MCU_5V"], "sensors": ["PCA_VREF2"],
             "mcu": ["AVCC"], "usb": ["VBUS", "VBUS_F"]}
