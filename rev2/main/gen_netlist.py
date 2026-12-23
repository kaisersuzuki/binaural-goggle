"""Generate rev2/main/netlist.csv, the single source of truth for the main board.

usage: python3 rev2/main/gen_netlist.py [out.csv]   (default: netlist.csv next to this file)

Do not edit netlist.csv by hand: tools/check_netlist.py fails if it differs from this script's output.

Every pin of every part has a row. An empty net means no connect. Pin numbers
and names come from the datasheet page in the `datasheet` column (files in
rev2/datasheets/); stock and C-numbers were read from JLCPCB's parts library on
2026-11-29. The design reasoning is in rev2/design_spec.md, section 5.
"""
import csv
import os

HERE = os.path.dirname(os.path.abspath(__file__))

R0402 = "Resistor_SMD:R_0402_1005Metric"
C0402 = "Capacitor_SMD:C_0402_1005Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0805 = "Capacitor_SMD:C_0805_2012Metric"

# Part types: value, footprint, LCSC C-number, MPN, datasheet reference.
T = {
    # passives (JLC basic unless noted)
    "R10k":    ("10k", R0402, "C25744", "0402WGF1002TCE", ""),
    "R100k":   ("100k", R0402, "C25741", "0402WGF1003TCE", ""),
    "R4k7":    ("4.7k", R0402, "C25900", "0402WGF4701TCE", ""),
    "R39k":    ("39k", R0402, "C137995", "RC0402FR-0739KL", ""),
    "R5k1":    ("5.1k", R0402, "C25905", "0402WGF5101TCE", ""),
    "R1k":     ("1k", R0402, "C11702", "0402WGF1001TCE", ""),
    "R33":     ("33R", R0402, "C25105", "0402WGF330JTCE", ""),
    "R2k2":    ("2.2k", R0402, "C25879", "0402WGF2201TCE", ""),
    "R453k":   ("453k", R0402, "C27009", "0402WGF4533TCE", ""),
    "R2k74":   ("2.74k", R0402, "C185430", "RC0402FR-072K74L", ""),
    "R1k33":   ("1.33k", R0402, "C423242", "0402WGF1331TCE", ""),
    "R34k8P":  ("34.8k 0.1%", R0402, "C2692902", "PTFR0402B34K8P9", ""),
    "R10k1P":  ("10.1k 0.1%", "Resistor_SMD:R_0603_1608Metric", "C4353204", "TNPW060310K1BEEA", ""),
    "C100n":   ("100nF", C0402, "C1525", "CL05B104KO5NNNC", ""),
    "C1u":     ("1uF", C0402, "C52923", "CL05A105KA5NQNC", ""),
    "C2u2":    ("2.2uF", C0402, "C12530", "CL05A225MQ5NSNC", ""),
    "C2u2_25": ("2.2uF 25V", C0603, "C57895", "CL10A225KA8NNNC", ""),
    "C10u":    ("10uF", C0805, "C15850", "CL21A106KAYNNNE", ""),
    "C22u":    ("22uF", C0805, "C45783", "CL21A226MAQNNNE", ""),
    "C10n":    ("10nF", C0402, "C15195", "CL05B103KB5NNNC", ""),
    "C4n7":    ("4.7nF", C0402, "C1538", "0402B472K500NT", ""),
    "C2n2":    ("2.2nF C0G", C0603, "C107043", "CC0603JRNPO9BN222", ""),
    "C6p8":    ("6.8pF", C0402, "C189470", "CC0402CRNPO9BN6R8", ""),
    "C1n_dnp": ("1nF", C0402, "", "", ""),
    # semiconductors and connectors
    "ESP32":   ("ESP32-S3-WROOM-1-N16R8", "RF_Module:ESP32-S3-WROOM-1", "C2913202",
                "ESP32-S3-WROOM-1-N16R8", "ESP32-S3-WROOM-1.pdf p11-12 table 3-1"),
    "USBC":    ("TYPE-C-31-M-12", "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", "C165948",
                "TYPE-C-31-M-12", "USB-C_TYPE-C-31-M-12_C165948.pdf p1 layout + pin table; KiCad pad names match"),
    "TVS":     ("SMF5.0A", "rev2:D_SOD-123FL_MDD", "C193402", "SMF5.0A",
                "MDD_SMF5.0A_C193402.pdf p1 band = cathode = pad 1; p2 pad layout"),
    "USBLC6":  ("USBLC6-2SC6", "Package_TO_SOT_SMD:SOT-23-6", "C7519", "USBLC6-2SC6",
                "USBLC6-2SC6_C7519.pdf p1 fig 1"),
    "EFUSE_IN": ("TPS259472ARPWR", "rev2:TI_RPW0010A_VQFN-HR-10_2x2mm", "C3662789", "TPS259472ARPWR",
                 "TPS25947.pdf p5-6 table 5-1; ILIM p9 eq 7 p30; land pattern p73"),
    "EFUSE_LED": ("TPS259470ARPWR", "rev2:TI_RPW0010A_VQFN-HR-10_2x2mm", "C3662799", "TPS259470ARPWR",
                  "TPS25947.pdf p5-6 table 5-1; OVLO p9 p27 eq 2; land pattern p73"),
    "BUCK":    ("TLV62569DBVR", "Package_TO_SOT_SMD:SOT-23-5", "C141836", "TLV62569DBVR",
                "tlv62569.pdf p3 pin functions; VFB p4; LC p9 table 4"),
    "L2u2":    ("2.2uH", "rev2:L_Sunlord_SWPA4020S", "C83423", "SWPA4020S2R2MT",
                "Sunlord_SWPA4020S_C83423.pdf p2 land pattern (the 2022 PDF lists 2R2NT; LCSC sells 2R2MT, same body)"),
    "LDO":     ("LP5907MFX-3.3", "Package_TO_SOT_SMD:SOT-23-5", "C80670", "LP5907MFX-3.3/NOPB",
                "lp5907.pdf p3-4 table 4-2 (DBV)"),
    "DAC":     ("PCM5100APWR", "Package_SO:TSSOP-20_4.4x6.5mm_P0.65mm", "C131154", "PCM5100APWR",
                "pcm5102a.pdf (covers PCM5100A/01A/02A) p5 pin functions; p26 fig 33"),
    "AMP":     ("TPA6138A2PWR", "Package_SO:TSSOP-14_4.4x5mm_P0.65mm", "C183097", "TPA6138A2PWR",
                "tpa6138a2.pdf p3 pin functions; p11 table 1; p13"),
    "BUF":     ("SN74AHCT125PWR", "Package_SO:TSSOP-14_4.4x5mm_P0.65mm", "C36365", "SN74AHCT125PWR",
                "sn74ahct125.pdf p4 table 4-1"),
    "RJ45":    ("R-RJ45R08P-A004", "rev2:RJ45_Ckmtw_R-RJ45R08P-A004", "C385834", "R-RJ45R08P-A004",
                "RJ45_C385834.pdf; numbering per footprint descr; pin map spec 4.4"),
    "JACK":    ("PJ-320D-4A", "rev2:Jack_3.5mm_PJ-320D-4A_Horizontal",
                "C95562", "PJ-320D-4A",
                "PJ-320D-4A_C95562.pdf; drawing pads 1/2/3/4 = S/T/R1/R2, evidence in footprint descr and spec 5"),
    "ENC":     ("EC11E18244A5", "rev2:RotaryEncoder_Alps_EC11E18244A5",
                "C255515", "EC11E18244A5", "Alps mounting-hole figure (product page); A/C/B + D/E=S1/S2"),
    "BTN":     ("TS-1187A-B-A-B", "Button_Switch_SMD:SW_Push_1P1T_XKB_TS-1187A", "C318884",
                "TS-1187A-B-A-B", "2 pads per side, joined"),
    "JST4":    ("SM04B-SRSS-TB", "Connector_JST:JST_SH_SM04B-SRSS-TB_1x04-1MP_P1.00mm_Horizontal", "C160404",
                "SM04B-SRSS-TB(LF)(SN)", "same part as eye J1/J2"),
    "ESD_BI":  ("PESD5V0S1BL", "Diode_SMD:D_SOD-882", "C84374", "PESD5V0S1BL,315",
                "bidirectional 5 V: the headphone signal swings below ground"),
    "LED":     ("red", "LED_SMD:LED_0603_1608Metric", "C2286", "KT-0603R", "pad 1 cathode"),
    "TP":      ("TP", "TestPoint:TestPoint_Pad_D1.0mm", "", "", "bare pad"),
}

DNP = {"C1n_dnp", "TP"}

rows = []
SECTION = [""]


def section(name):
    """Start a schematic page: parts that follow are drawn on the page named name."""
    SECTION[0] = name


def part(ref, typ, pins, note=""):
    """pins: {pin: net} or {pin: (pin_name, net)}."""
    value, fp, lcsc, mpn, ds = T[typ]
    for pin, v in pins.items():
        name, net = v if isinstance(v, tuple) else ("", v)
        rows.append(dict(ref=ref, pin=str(pin), pin_name=name, net=net, value=value,
                         section=SECTION[0],
                         footprint=fp, lcsc=lcsc, mpn=mpn,
                         dnp="dnp" if typ in DNP else "",
                         datasheet="; ".join(x for x in (ds, note) if x)))


def two(ref, typ, a, b, note=""):
    part(ref, typ, {1: a, 2: b}, note)


# ---------------------------------------------------------------- USB-C input
section("USB-C input")
part("J1", "USBC", {
    "A1": ("GND", "GND"), "B1": ("GND", "GND"), "A12": ("GND", "GND"), "B12": ("GND", "GND"),
    "A4": ("VBUS", "VBUS"), "B4": ("VBUS", "VBUS"), "A9": ("VBUS", "VBUS"), "B9": ("VBUS", "VBUS"),
    "A5": ("CC1", "CC1"), "B5": ("CC2", "CC2"),
    "A6": ("D+", "USB_DP"), "B6": ("D+", "USB_DP"), "A7": ("D-", "USB_DN"), "B7": ("D-", "USB_DN"),
    "A8": ("SBU1", ""), "B8": ("SBU2", ""), "SH": ("shield", "GND"),
})
two("R1", "R5k1", "CC1", "GND", "sink Rd on CC1, spec 4.6")
two("R2", "R5k1", "CC2", "GND", "sink Rd on CC2, spec 4.6")
two("R40", "R100k", "CC1", "CC1_ADC", "keeps the unpowered ESP32's clamp diodes off CC")
two("C39", "C100n", "CC1_ADC", "GND")
two("R41", "R100k", "CC2", "CC2_ADC")
two("C40", "C100n", "CC2_ADC", "GND")
part("D1", "TVS", {1: ("K", "VBUS"), 2: ("A", "GND")})
part("U1", "USBLC6", {1: ("I/O1", "USB_DN"), 2: ("GND", "GND"), 3: ("I/O2", "USB_DP"),
                      4: ("I/O2", "USB_DP"), 5: ("VBUS", "VBUS"), 6: ("I/O1", "USB_DN")},
     "USB D+/D- ESD")
two("C1", "C10u", "VBUS", "GND", "VBUS bulk, USB limit 10 uF")

# ------------------------------------------------- input eFuse: VBUS -> +5V
section("input eFuse: VBUS -> +5V")
part("U2", "EFUSE_IN", {
    1: ("EN/UVLO", "EFI_EN"), 2: ("OVCSEL", ""), 3: ("PG", ""), 4: ("PGTH", ""),
    5: ("IN", "VBUS"), 6: ("OUT", "+5V"), 7: ("DVDT", "EFI_DVDT"), 8: ("GND", "GND"),
    9: ("ILM", "EFI_ILM"), 10: ("ITIMER", "EFI_ITIMER"),
}, "OVCSEL open = 5.7 V clamp (5.25-6.2); PG, PGTH open as in the test conditions")
two("R3", "R100k", "VBUS", "EFI_EN", "UVLO 1.20 x 139/39 = 4.28 V rising")
two("R4", "R39k", "EFI_EN", "GND")
two("R5", "R1k33", "EFI_ILM", "GND", "ILIM = 3334 / 1330 = 2.5 A")
two("C2", "C4n7", "EFI_DVDT", "GND", "slew 2000 / 4700 pF = 0.43 V/ms")
two("C3", "C1n_dnp", "EFI_ITIMER", "GND", "option: overcurrent blanking")
two("C4", "C22u", "+5V", "GND")

# -------------------------------------- LED rail switch: +5V -> +5V_LED, OVLO
section("LED rail switch: +5V -> +5V_LED, OVLO")
part("U3", "EFUSE_LED", {
    1: ("EN/UVLO", "LED_EN"), 2: ("OVLO", "LED_OVLO"), 3: ("AUXOFF", "LED_PG"), 4: ("FLT", "LED_FLT_N"),
    5: ("IN", "+5V"), 6: ("OUT", "+5V_LED"), 7: ("DVDT", "LED_DVDT"), 8: ("GND", "GND"),
    9: ("ILM", "LED_ILM"), 10: ("ITIMER", "LED_ITIMER"),
})
two("R6", "R100k", "LED_EN", "GND", "fail dark, spec 4.7")
two("R7", "R34k8P", "+5V", "LED_OVLO", "OVLO 1.20 x 44.9/10.1 = 5.33 V; band 5.25-5.45 V (spec 4.4)")
two("R8", "R10k1P", "LED_OVLO", "GND")
two("C5", "C100n", "LED_OVLO", "GND", "filters hot-plug spikes: hysteresis would hold OVLO off")
two("R9", "R10k", "+3V3", "LED_FLT_N", "open-drain fault pull-up")
two("R42", "R10k", "+3V3", "LED_PG", "AUXOFF high = rail on and valid; low on OVLO (FLT is not), p38")
two("R10", "R2k74", "LED_ILM", "GND", "ILIM = 3334 / 2740 = 1.22 A")
two("C6", "C4n7", "LED_DVDT", "GND")
two("C7", "C1n_dnp", "LED_ITIMER", "GND", "option: blanking for LED current peaks")
two("C8", "C10u", "+5V_LED", "GND")

# ---------------------------------------------------------- 3.3 V buck
section("3.3 V buck")
part("U4", "BUCK", {1: ("EN", "+5V"), 2: ("GND", "GND"), 3: ("SW", "BUCK_SW"),
                    4: ("VIN", "+5V"), 5: ("FB", "BUCK_FB")})
part("L1", "L2u2", {1: "BUCK_SW", 2: "+3V3"})
two("C9", "C10u", "+5V", "GND", "buck input")
two("C10", "C22u", "+3V3", "GND", "buck output")
two("R11", "R453k", "+3V3", "BUCK_FB", "VOUT = 0.6 x (1 + 453/100) = 3.32 V")
two("R12", "R100k", "BUCK_FB", "GND")
two("C11", "C6p8", "+3V3", "BUCK_FB", "feed-forward, tlv62569.pdf p8")

# ---------------------------------------------------------- ESP32-S3 module
section("ESP32-S3 module")
part("U5", "ESP32", {
    1: ("GND", "GND"), 2: ("3V3", "+3V3"), 3: ("EN", "ESP_EN"),
    4: ("IO4", "I2S_BCK"), 5: ("IO5", "I2S_LRCK"), 6: ("IO6", "I2S_DOUT"), 7: ("IO7", "DAC_XSMT"),
    8: ("IO15", "AMP_EN"), 9: ("IO16", "LED_OE_N"), 10: ("IO17", ""), 11: ("IO18", ""),
    12: ("IO8", "CC1_ADC"), 13: ("IO19", "USB_DN"), 14: ("IO20", "USB_DP"), 15: ("IO3", ""),
    16: ("IO46", ""), 17: ("IO9", "CC2_ADC"), 18: ("IO10", "LED_FLT_N"), 19: ("IO11", "LED_DAT_3V3"),
    20: ("IO12", "LED_CLK_3V3"), 21: ("IO13", "LED_EN"), 22: ("IO14", ""), 23: ("IO21", "I2C_SDA"),
    24: ("IO47", "I2C_SCL"), 25: ("IO48", "STATUS_LED"), 26: ("IO45", ""), 27: ("IO0", "BOOT"),
    28: ("IO35", ""), 29: ("IO36", ""), 30: ("IO37", ""),
    31: ("IO38", "ENC_A"), 32: ("IO39", "ENC_B"), 33: ("IO40", "ENC_SW"), 34: ("IO41", "LED_PG"),
    35: ("IO42", ""), 36: ("RXD0", "UART_RX"), 37: ("TXD0", "UART_TX"),
    38: ("IO2", "VBUS_SENSE"), 39: ("IO1", "PLUG_ID"), 40: ("GND", "GND"), 41: ("EPAD", "GND"),
}, "IO35-37 belong to the octal PSRAM; IO3/45/46 are straps left open")
two("C12", "C10u", "+3V3", "GND", "module bulk")
two("C13", "C100n", "+3V3", "GND", "module pin 2")
two("R13", "R10k", "+3V3", "ESP_EN", "EN RC, spec 5")
two("C14", "C1u", "ESP_EN", "GND")
two("R14", "R10k", "+3V3", "BOOT")
two("SW1", "BTN", "ESP_EN", "GND", "RESET")
two("SW2", "BTN", "BOOT", "GND", "BOOT")
two("R15", "R1k", "STATUS_LED", "STATUS_LED_A", "about 1.3 mA: dim on purpose")
part("D2", "LED", {1: ("K", "GND"), 2: ("A", "STATUS_LED_A")})
two("R16", "R100k", "+5V", "VBUS_SENSE", "5.5 V -> 1.54 V")
two("R17", "R39k", "VBUS_SENSE", "GND", "keeps the pin under 1.6 V: ADC range with +-10 mV error")
two("C15", "C100n", "VBUS_SENSE", "GND")
part("TP1", "TP", {1: "UART_TX"})
part("TP2", "TP", {1: "UART_RX"})
part("TP3", "TP", {1: "GND"})
part("TP4", "TP", {1: "+5V"})
part("TP5", "TP", {1: "+5V_LED"})
part("TP6", "TP", {1: "+3V3"})

# ------------------------------------------------- LED clock and data to RJ45
section("LED clock and data to RJ45")
part("U6", "BUF", {
    1: ("1OE", "LED_OE_N"), 2: ("1A", "LED_CLK_3V3"), 3: ("1Y", "LED_CLK_BUF"),
    4: ("2OE", "LED_OE_N"), 5: ("2A", "LED_DAT_3V3"), 6: ("2Y", "LED_DAT_BUF"), 7: ("GND", "GND"),
    8: ("3Y", ""), 9: ("3A", "GND"), 10: ("3OE", "+5V"),
    11: ("4Y", ""), 12: ("4A", "GND"), 13: ("4OE", "+5V"), 14: ("VCC", "+5V"),
}, "gates 3 and 4 unused: inputs grounded, outputs disabled")
two("C16", "C100n", "+5V", "GND", "U6 decoupling")
two("R18", "R10k", "+3V3", "LED_OE_N", "pulled up = outputs off, spec 4.7")
two("R19", "R33", "LED_CLK_BUF", "LED_CLK", "series termination")
two("R20", "R33", "LED_DAT_BUF", "LED_DAT")
two("R21", "R10k", "LED_CLK", "GND", "pull-down at the jack, spec 4.7")
two("R22", "R10k", "LED_DAT", "GND")
part("U7", "USBLC6", {1: ("I/O1", "LED_CLK"), 2: ("GND", "GND"), 3: ("I/O2", "LED_DAT"),
                      4: ("I/O2", "LED_DAT"), 5: ("VBUS", "+5V"), 6: ("I/O1", "LED_CLK")},
     "RJ45 ESD")
part("J2", "RJ45", {1: ("LED clock", "LED_CLK"), 2: ("GND", "GND"), 3: ("LED data", "LED_DAT"),
                    4: ("+5V LED", "+5V_LED"), 5: ("+5V LED", "+5V_LED"), 6: ("GND", "GND"),
                    7: ("GND", "GND"), 8: ("plug ID", "PLUG_ID_RJ")})
two("R23", "R10k", "+3V3", "PLUG_ID_RJ", "ID pull-up; goggles read 1.65 V, spec 4.4")
two("R24", "R1k", "PLUG_ID_RJ", "PLUG_ID", "series protection for the ADC pin")
two("C17", "C100n", "PLUG_ID", "GND")

# ---------------------------------------------------------------- audio
section("audio")
part("U8", "LDO", {1: ("IN", "+5V"), 2: ("GND", "GND"), 3: ("EN", "+5V"), 4: ("N/C", ""),
                   5: ("OUT", "+3V3A")})
two("C18", "C1u", "+5V", "GND", "LDO input")
two("C19", "C1u", "+3V3A", "GND", "LDO output")
part("U9", "DAC", {
    1: ("CPVDD", "+3V3A"), 2: ("CAPP", "DAC_CAPP"), 3: ("CPGND", "GND"), 4: ("CAPM", "DAC_CAPM"),
    5: ("VNEG", "DAC_VNEG"), 6: ("OUTL", "DAC_L"), 7: ("OUTR", "DAC_R"), 8: ("AVDD", "+3V3A"),
    9: ("AGND", "GND"), 10: ("DEMP", "GND"), 11: ("FLT", "GND"), 12: ("SCK", "GND"),
    13: ("BCK", "I2S_BCK"), 14: ("DIN", "I2S_DOUT"), 15: ("LRCK", "I2S_LRCK"), 16: ("FMT", "GND"),
    17: ("XSMT", "DAC_XSMT"), 18: ("LDOO", "DAC_LDOO"), 19: ("DGND", "GND"), 20: ("DVDD", "+3V3"),
}, "I2S, normal filter, no de-emphasis, SCK grounded = internal PLL")
two("C20", "C2u2_25", "DAC_CAPP", "DAC_CAPM", "charge-pump flying cap; 25 V part keeps its value at bias")
two("C21", "C2u2_25", "DAC_VNEG", "GND")
two("C22", "C100n", "DAC_LDOO", "GND", "fig 33: 0.1 uF + 10 uF")
two("C41", "C10u", "DAC_LDOO", "GND")
two("C23", "C100n", "+3V3A", "GND", "AVDD")
two("C24", "C2u2", "+3V3A", "GND", "AVDD; 2.2 uF not 10 uF: LP5907 COUT max 10 uF (lp5907.pdf p6), +3V3A total 7.8 uF")
two("C25", "C100n", "+3V3A", "GND", "CPVDD")
two("C26", "C2u2", "+3V3A", "GND", "CPVDD")
two("C27", "C100n", "+3V3", "GND", "DVDD")
two("C28", "C10u", "+3V3", "GND", "DVDD")
two("R25", "R100k", "DAC_XSMT", "GND", "muted unless driven, spec 4.7")
# Volume ceiling for the HD 6XX: DAC 2.1 V rms x 1803/(10000+1803) x (10k/10k) = 0.321 V rms.
# Options (R27/R31 only): 3.9k -> 0.46 V, 820R -> 0.148 V, 220R -> 0.045 V (spec 4.5).
for ch, rt, rb, cf, cc, ri, rf in (("L", "R26", "R27", "C29", "C30", "R28", "R29"),
                                   ("R", "R30", "R31", "C31", "C32", "R32", "R33")):
    two(rt, "R10k", f"DAC_{ch}", f"ATT_{ch}", "attenuator top")
    two(rb, "R2k2", f"ATT_{ch}", "GND", "attenuator bottom: sets the volume ceiling")
    two(cf, "C2n2", f"ATT_{ch}", "GND", "replaces the 470R/2.2nF output filter: 47 kHz")
    two(cc, "C2u2_25", f"ATT_{ch}", f"AMP_C{ch}", "input coupling, 7 Hz with 10k")
    two(ri, "R10k", f"AMP_C{ch}", f"AMP_IN{ch}_N", "RIN")
    two(rf, "R10k", f"AMP_IN{ch}_N", f"HP_{ch}", "RFB: gain -1, table 1")
part("U10", "AMP", {
    1: ("+INR", "GND"), 2: ("-INR", "AMP_INR_N"), 3: ("OUTR", "HP_R"), 4: ("GND", "GND"),
    5: ("Mute", "AMP_EN"), 6: ("VSS", "AMP_VSS"), 7: ("CN", "AMP_CN"), 8: ("CP", "AMP_CP"),
    9: ("VDD", "+3V3A"), 10: ("GND", "GND"), 11: ("UVP", "AMP_UVP"), 12: ("OUTL", "HP_L"),
    13: ("-INL", "AMP_INL_N"), 14: ("+INL", "GND"),
}, "single-ended inverting, + inputs grounded")
two("C33", "C1u", "AMP_CP", "AMP_CN", "flying cap, p13")
two("C34", "C1u", "AMP_VSS", "GND", "VSS cap >= flying cap, p13")
two("C35", "C2u2", "+3V3A", "GND", "VDD within 5 mm, p14")
two("R34", "R100k", "AMP_EN", "GND", "muted unless driven, spec 4.7")
two("R35", "R10k", "+5V", "AMP_UVP",
    "UVP (1.25 - 6 uA x 3.2k) x 14.7/4.7 = 3.85 V (tpa6138a2.pdf p10); low R: the pin sources about 6 uA")
two("R36", "R4k7", "AMP_UVP", "GND")
part("J3", "JACK", {"T": ("tip", "HP_L"), "R1": ("ring 1", "HP_R"), "R2": ("ring 2", "GND"),
                    "S": ("sleeve", "GND")}, "TRRS jack: a TRS plug's sleeve spans R2 and S")
two("D3", "ESD_BI", "HP_L", "GND", "ESD at the jack")
two("D4", "ESD_BI", "HP_R", "GND", "ESD at the jack")
part("TP7", "TP", {1: "+3V3A"})
part("TP8", "TP", {1: "HP_L"})
part("TP9", "TP", {1: "HP_R"})

# ------------------------------------------------- expansion socket
# Qwiic / STEMMA QT pin order: GND, 3.3 V, SDA, SCL.
section("expansion socket")
part("J4", "JST4", {1: ("GND", "GND"), 2: ("3V3", "+3V3"), 3: ("SDA", "I2C_SDA"), 4: ("SCL", "I2C_SCL"),
                    "MP": ("MP", "GND")}, "I2C, Qwiic pin order, 3.3 V only")
part("U11", "USBLC6", {1: ("I/O1", "I2C_SDA"), 2: ("GND", "GND"), 3: ("I/O2", "I2C_SCL"),
                       4: ("I/O2", "I2C_SCL"), 5: ("VBUS", "+3V3"), 6: ("I/O1", "I2C_SDA")},
     "expansion socket ESD")
two("R43", "R4k7", "+3V3", "I2C_SDA", "I2C pull-up")
two("R44", "R4k7", "+3V3", "I2C_SCL", "I2C pull-up")
two("C42", "C1u", "+3V3", "GND", "socket supply")

# ---------------------------------------------------------------- knob
section("knob")
part("SW3", "ENC", {"A": ("A", "ENC_A"), "B": ("B", "ENC_B"), "C": ("common", "GND"),
                    "S1": ("switch", "ENC_SW"), "S2": ("switch", "GND"), "MP": ("mount", "GND")})
for r, c, net in (("R37", "C36", "ENC_A"), ("R38", "C37", "ENC_B"), ("R39", "C38", "ENC_SW")):
    two(r, "R10k", "+3V3", net, "encoder pull-up")
    two(c, "C10n", net, "GND", "debounce, 100 us")

COLS = ["ref", "pin", "pin_name", "net", "value", "footprint", "lcsc", "mpn", "dnp", "datasheet", "section"]

if __name__ == "__main__":
    import sys
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "netlist.csv")
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, COLS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{out}: {len(rows)} rows, {len({r['ref'] for r in rows})} parts")
