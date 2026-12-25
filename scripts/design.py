"""Jetty rover control and power board: every part, value and net.

This file is the single source of truth. gen_sch.py turns it into the KiCad
schematic and build_pcb.py into the board. Pin keys are pin numbers or pin
names; a name that appears on several pins (GND) connects all of them.
Pins not listed get a no-connect flag.
"""

PROJECT = "jetty-control-board"
TITLE = "Jetty rover control and power board"
REV = "A"
DATE = "2026-12-25"

SHEETS = [
    ("power", "Power", "Battery input, protection, 5 V Jetson buck, 5 V logic buck, 3.3 V LDO"),
    ("motors", "Motors", "4 x DRV8874 H-bridge, encoder connectors"),
    ("mcu", "MCU and IO", "Arduino Mega 2560 headers, 5 V and 3.3 V IO, reset, user LEDs"),
    ("sensors", "IMU and links", "BMI088 IMU, I2C and UART level shifting, Qwiic, Jetson UART"),
]

FP = {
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
     S, "input", {"1": "VBAT_IN", "2": "GND"}, MPN="XT60-M")
part("F", "Device:Fuse", "15A mini blade", "Fuse:Fuseholder_Blade_Mini_Keystone_3568",
     S, "input", {"1": "VBAT_IN", "2": "VBAT_F"}, MPN="Keystone 3568 + 15 A ATM fuse")
part("D", "Device:D_Zener", "SMBJ20A", "Diode_SMD:D_SMB", S, "input", {"1": "VBAT", "2": "GND"}, MPN="SMBJ20A")
part("Q", "Transistor_FET:Q_PMOS_GDS", "AOD4185", "Package_TO_SOT_SMD:TO-252-2", S, "input",
     {"G": "Q1_G", "D": "VBAT_F", "S": "VBAT"}, MPN="AOD4185")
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
part("L", "Device:L", "6.8uH 7.8A", "Inductor_SMD:L_Bourns_SRR1260", S, B, {"1": "SW_JET", "2": "5V_JET"}, MPN="SRR1260-6R8Y")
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
part("D", "Device:D_Schottky", "SS34", "Diode_SMD:D_SMA", S, B, {"1": "MEGA_5V", "2": "5V_LOGIC"}, MPN="SS34")

B = "ldo"
part("U", "Regulator_Linear:AMS1117-3.3", "AMS1117-3.3", None, S, B, {"VI": "5V_LOGIC", "VO": "3V3", "GND": "GND"}, MPN="AMS1117-3.3")
C("10uF", "5V_LOGIC", "GND", S, B, fp=FP["C0805"])
C("22uF", "3V3", "GND", S, B, fp=FP["C1206"])
C("100nF", "3V3", "GND", S, B)
LED("green", "3V3", S, B, label="3V3")

for n in ["VBAT_IN", "VBAT_F", "VBAT", "VBAT_SENSE", "U1_EN", "5V_JET", "U2_PG", "5V_LOGIC", "MEGA_5V", "3V3"]:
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
    R("20k", p + "IMODE", "GND", S, B)
    R("1.8k 1%", p + "IPROPI", "GND", S, B)
    R("10k", p + "NFAULT", "MEGA_5V", S, B)
    part("J", "Connector_Generic:Conn_01x06", f"Motor {m} ({pos})", "Connector_JST:JST_XH_B6B-XH-A_1x06_P2.50mm_Vertical",
         S, B, {"1": p + "OUT1", "2": "GND", "3": f"ENC{m}_A", "4": f"ENC{m}_B", "5": "5V_LOGIC", "6": p + "OUT2"})
    R("10k", f"ENC{m}_A", "MEGA_5V", S, B)
    R("10k", f"ENC{m}_B", "MEGA_5V", S, B)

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
S = "mcu"
mega = {"5V1": "MEGA_5V", "5V2": "MEGA_5V", "5V3": "MEGA_5V", "5V4": "MEGA_5V",
        "GND1": "GND", "GND2": "GND", "GND3": "GND", "GND4": "GND", "GND5": "GND", "GND6": "GND",
        "RST1": "MEGA_RST", "A0": "VBAT_SENSE", "D26": "DRV_NSLEEP",
        "D20": "I2C_SDA_5V", "D21": "I2C_SCL_5V", "A12": "IMU_INT1_5V", "A13": "IMU_INT3_5V",
        "D14": "UART_TX_5V", "D15": "UART_RX_5V", "D27": "LED_USER1", "D28": "LED_USER2"}
for m, pos, in1, in2, ea, eb, nf, ip in MOTORS:
    mega.update({in1: f"M{m}_IN1", in2: f"M{m}_IN2", ea: f"ENC{m}_A", eb: f"ENC{m}_B", nf: f"M{m}_NFAULT", ip: f"M{m}_IPROPI"})
IO5 = ["D4", "D9", "D10", "D13", "D45", "A5", "A6", "A7", "A14", "A15"]
for pin in IO5:
    mega[pin] = f"IO_{pin}"
part("A", "rover:Arduino_Mega2560_Shield", "Arduino Mega 2560", "rover:Arduino_Mega2560_R3_Shield", S, "mega", mega)
part("SW", "Switch:SW_Push", "Reset", "Button_Switch_SMD:SW_SPST_TL3342", S, "misc", {"1": "MEGA_RST", "2": "GND"}, MPN="TL3342")
LED("blue", "LED_USER1", S, "misc", label="U1")
LED("blue", "LED_USER2", S, "misc", label="U2")
for pin in IO5:
    part("J", "Connector_Generic:Conn_01x03", f"5V IO {pin}", FP["HDR3"], S, "io5",
         {"1": "GND", "2": "5V_LOGIC", "3": f"IO_{pin}"})
part("J", "Connector_Generic:Conn_02x04_Odd_Even", "3V3 out x4", "Connector_PinHeader_2.54mm:PinHeader_2x04_P2.54mm_Vertical",
     S, "io3", {"1": "3V3", "3": "3V3", "5": "3V3", "7": "3V3", "2": "GND", "4": "GND", "6": "GND", "8": "GND"})
part("H", "Mechanical:MountingHole", "M3", "MountingHole:MountingHole_3.2mm_M3", S, "holes", {})
part("H", "Mechanical:MountingHole", "M3", "MountingHole:MountingHole_3.2mm_M3", S, "holes", {})
part("H", "Mechanical:MountingHole", "M3", "MountingHole:MountingHole_3.2mm_M3", S, "holes", {})
part("H", "Mechanical:MountingHole", "M3", "MountingHole:MountingHole_3.2mm_M3", S, "holes", {})
TP("MEGA_RST", S, "tp")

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
part("U", "Interface:PCA9306DC", "PCA9306", None, S, B,
     {"GND": "GND", "VREF1": "3V3", "SCL1": "I2C_SCL_3V3", "SDA1": "I2C_SDA_3V3",
      "SDA2": "I2C_SDA_5V", "SCL2": "I2C_SCL_5V", "VREF2": "PCA_VREF2", "EN": "PCA_VREF2"}, MPN="PCA9306DCUR")
R("200k", "MEGA_5V", "PCA_VREF2", S, B)
C("100nF", "PCA_VREF2", "GND", S, B)
R("4.7k", "I2C_SDA_3V3", "3V3", S, B)
R("4.7k", "I2C_SCL_3V3", "3V3", S, B)
R("4.7k", "I2C_SDA_5V", "MEGA_5V", S, B)
R("4.7k", "I2C_SCL_5V", "MEGA_5V", S, B)
part("J", "Connector_Generic:Conn_01x04", "Qwiic 3V3 I2C", "Connector_JST:JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal",
     S, B, {"1": "GND", "2": "3V3", "3": "I2C_SDA_3V3", "4": "I2C_SCL_3V3"})

B = "shift"
part("U", "Logic_LevelTranslator:TXS0102DCU", "TXS0102", None, S, B,
     {"VCCA": "3V3", "VCCB": "MEGA_5V", "GND": "GND", "OE": "3V3",
      "A1": "IMU_INT1", "B1": "IMU_INT1_5V", "A2": "IMU_INT3", "B2": "IMU_INT3_5V"}, MPN="TXS0102DCUR")
C("100nF", "3V3", "GND", S, B)
C("100nF", "MEGA_5V", "GND", S, B)
part("U", "Logic_LevelTranslator:TXS0102DCU", "TXS0102", None, S, B,
     {"VCCA": "3V3", "VCCB": "MEGA_5V", "GND": "GND", "OE": "3V3",
      "A1": "JET_RX", "B1": "UART_TX_5V", "A2": "JET_TX", "B2": "UART_RX_5V"}, MPN="TXS0102DCUR")
C("100nF", "3V3", "GND", S, B)
C("100nF", "MEGA_5V", "GND", S, B)
part("J", "Connector_Generic:Conn_01x03", "Jetson UART 3V3", FP["HDR3"], S, B,
     {"1": "GND", "2": "JET_TX", "3": "JET_RX"})

for n in ["I2C_SDA_5V", "I2C_SCL_5V", "I2C_SDA_3V3", "I2C_SCL_3V3", "IMU_INT1", "IMU_INT3", "JET_TX", "JET_RX"]:
    TP(n, S, "tp")
for _ in range(2):
    TP("GND", S, "tp")

# Rails that need a PWR_FLAG for ERC (driven only by passives or connectors)
PWR_FLAGS = {"power": ["VBAT_IN", "GND", "VBAT", "VBAT_F", "5V_JET", "5V_LOGIC", "MEGA_5V"], "sensors": ["PCA_VREF2"]}
