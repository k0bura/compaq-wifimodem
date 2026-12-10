# AMD Am5x86-P75 (AMD-X5-133ADZ): electrical and thermal limits, and operation at 5 V

Source key used below:

- **[DS]** = AMD, "Am5X86 Microprocessor Family", Publication 19751 Rev C, March 1996, marked PRELIMINARY, 67 pages. Downloaded from AMD's own archive and read directly as text: <https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf>. Page numbers are the datasheet's printed page numbers. This is the primary source.
- **[I486]** = Intel, "Intel486 DX Microprocessor" data sheet, October 1992, read directly (OCR text): <https://bitsavers.mirrorservice.org/components/intel/80486/486DX_Data_Sheet_Oct92.pdf>.
- Community sources are labelled as such. **Vogons.org refused all connections during this research (direct fetch and Wayback Machine both failed), so every Vogons item below comes from a search-engine summary of the post, not from the post itself. Treat the wording and attribution of those items as unverified.**

## 1. Operating VCC range, absolute maximum supply voltage, and 5 V tolerance of the I/O pins

### Takeaway
The datasheet's guaranteed operating range is VCC = 3.3 V ±0.3 V (3.0 to 3.6 V), the absolute maximum supply voltage is +4.6 V, and the I/O pins are 5 V tolerant (VIH max = VCC + 2.4 V). A 5 V supply is 0.4 V above the absolute maximum rating, before allowing for rail tolerance.

### Cited Findings
- Operating Ranges, Commercial devices: "TCASE 0°C to 85°C; VCC 3.3 V ±0.3 V. Operating Ranges define those limits between which the functionality of the device is guaranteed." (p. 58) — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- Absolute Maximum Ratings (p. 58): "Case Temperature under Bias −65°C to +110°C; Storage Temperature −65°C to +150°C; Voltage on any pin with respect to ground −0.5 V to Vcc +2.6 V; Supply voltage with respect to VSS −0.5 V to +4.6 V." — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- The accompanying warning (p. 58): "Stresses above those listed under Absolute Maximum Ratings may cause permanent device failure. Functionality at or above these limits is not implied. Exposure to Absolute Maximum Ratings for extended periods may affect device reliability." — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- DC characteristics (p. 58, "VCC = 3.3 V ± 0.3 V; TCASE = 0°C to +85°C"): VIL −0.3 V to +0.8 V; VIH 2.0 V min, **VCC + 2.4 V max**; VOL 0.45 V max (at 4.0 mA address/data, 5.0 mA control); VOH 2.4 V min (at −1.0 mA address/data, −0.9 mA control). — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- Front-page feature list: "3-V core with 5-V tolerant I/O" and "3-V operation reduces power consumption up to 40%". (p. 1) — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- Section 11.1.1 Power Connections (p. 57): "The Am5X86 microprocessor family requires only 3.3 V as input power. Unlike other 3-V processors, the Am5X86 microprocessor family does not require a VCC5 input of 5 V to indicate the presence of 5-V I/O devices on the system motherboard. For socket compatibility, this pin is INC, allowing the Am5X86 CPU to operate in 3-V sockets in systems that use 5-V I/O." — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- The 168-pin PGA has 23 VCC pins and 28 VSS pins; "all VCC pins must connect to a VCC plane" (p. 57). There is one supply only: no separate core and I/O rails. — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- The ordering code gives the operating voltage of the "D" parts as 3.45 V and of the "F" parts as 3.3 V (p. 3). — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- Secondary: Wikipedia states "the AMD chip runs at 3.45 volts" and that fitting it to older boards "requires a replacement voltage regulator". — [Wikipedia, Am5x86](https://en.wikipedia.org/wiki/Am5x86)

### Inferences
- **Internal inconsistency in the datasheet:** the ordering page calls the ADW/ADZ a 3.45 V part, but the Operating Ranges and DC tables in this Rev C preliminary issue are written for 3.3 V ±0.3 V and never state a "3.45 V ± x" tolerance. 3.45 V lies inside 3.0 to 3.6 V, so the two are compatible, but the datasheet read here does not supply the "plus/minus what" for 3.45 V. The only guaranteed window it gives is 3.0 to 3.6 V.
- The inputs are 5 V tolerant only while VCC is in range: at VCC = 3.3 V, VIH max is 5.7 V and the absolute maximum on any pin is 5.9 V; at VCC = 3.0 V they are 5.4 V and 5.6 V. A 5 V bus at +5% (5.25 V) is inside these.
- Outputs swing to at most VCC (about 3.3 to 3.45 V) with VOH min 2.4 V, which meets TTL input thresholds on a 5 V board. The chip is therefore signal-compatible with a 5 V 486 board; only its supply pins are not.
- A 5 V ±5% rail (4.75 to 5.25 V) is 0.15 to 0.65 V above the +4.6 V absolute maximum supply rating. By the datasheet's own wording, operation there is outside both the guaranteed range and the no-damage envelope.

### Gaps
- The exact tolerance AMD specified around 3.45 V (commonly quoted online as 3.45 V ±0.15 V) was not found in Rev C of publication 19751. A later revision or the Enhanced Am486 datasheet may state it; not checked.
- No final (non-preliminary) revision of 19751 was located.

## 2. Part number suffix decoding and maximum case temperature (ADW vs ADZ and others)

### Takeaway
In AMD-X5-133ADZ: A = 168-pin PGA, D = 3.45 V, Z = 85 °C maximum case temperature. ADW is the same chip rated to 55 °C. The "ADZ = 85 °C, ADW = 55 °C" lore is confirmed by the datasheet's ordering page.

### Cited Findings
- Ordering Information (p. 3), decoding "AMD-X5 – 133 A D W": Family/Core = AMD-X5; Clock Speed 133 = 133 MHz; **Package Type: A = 168-pin PGA, S = 208-pin SQFP; Operating Voltage: D = 3.45 V, F = 3.3 V; Case Temperature: W = 55 °C, Z = 85 °C.** — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- Valid Combinations table (p. 3), with the temperature column headed "Case Temperature (Max)":

  | OPN | Package | Operating voltage | Case temperature (max) |
  |---|---|---|---|
  | AMD-X5-133ADW | PGA | 3.45 V | 55 °C |
  | AMD-X5-133ADZ | PGA | 3.45 V | 85 °C |
  | AMD-X5-133SFZ | SQFP | 3.3 V | 85 °C |
  | AMD-X5-133SDZ | SQFP | 3.45 V | 85 °C |

  — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- Section 12 (p. 65): "The Am5X86 microprocessor is specified for operation when TCASE (the case temperature) is within the range of 0°C to +55°C or +85°C... The case temperature should be measured at the center of the top surface opposite the pins." — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- WikiChip lists the AMD-X5-133ADZ with Tcase 0 °C to 85 °C (search-result snippet; page not opened). — [WikiChip](https://en.wikichip.org/wiki/AMD-X5-133ADZ)
- Wikipedia: "There is the common ADW variety, as well as the later ADY, ADZ and BGC", and the later models "were rated for higher temperatures and thus more forgiving of overclocking". It does not give the numeric ratings. — [Wikipedia, Am5x86](https://en.wikipedia.org/wiki/Am5x86)
- Conflicting community claim: on the Wikipedia talk page (2006), a contributor wrote "AFAIK ADW was specified to 60 or 65 degrees celsius whil the ADZ up to 85 degrees". The 85 °C figure matches the datasheet; the 60 to 65 °C figure for ADW does not (datasheet: 55 °C). — [Wikipedia Talk:Am5x86](https://en.wikipedia.org/wiki/Talk:Am5x86)
- The same talk-page contributor first says "According to the data sheet, the ADW chip ran cooler than the ADZ" and then "There was no difference in runnign cooler or getting hotter between these CPU". The datasheet supports only the second reading: it gives one ICC figure for all 133 MHz parts and distinguishes W and Z solely by the permitted maximum case temperature. — [Wikipedia Talk:Am5x86](https://en.wikipedia.org/wiki/Talk:Am5x86); [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)

### Inferences
- The suffix letters in order are package, voltage, case temperature. ADZ and ADW are electrically the same specification (same ICC and DC tables); Z is a rating for a hotter environment, not a different voltage.
- The Operating Ranges and DC tables on p. 58 are written for TCASE 0 to 85 °C only, i.e. for the Z parts; the 55 °C limit for W appears only on the ordering page and in Section 12.

### Gaps
- **ADY is not in Rev C of the datasheet.** Its case temperature rating (often quoted online as 75 °C) could not be verified from a primary source. The same applies to the BGC/BHC (Am5x86 in other packages) suffixes that Wikipedia lists.
- cpu-world.com could not be reached (DNS failure), so its per-part-number pages were not consulted.

## 3. ICC at 133 MHz, power dissipation, and an estimate for 5 V

### Takeaway
The datasheet gives ICC = 931 mA maximum and 825 mA typical at 133 MHz, and AMD's own thermal tables use P = 931 mA × 3.3 V = 3.07 W. No source found gives measured figures at 5 V; a scaling estimate puts it at roughly 6 to 8 W, which is labelled below as an estimate.

### Cited Findings
- DC Characteristics (p. 58): "ICC Power Supply Current: 133 MHz — 931 mA [max]. Typical supply current: 825 mA @ 133 MHz. Inputs at rails, outputs unloaded." — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- Stop Grant / Auto Halt current: 93 mA max, 50 mA typical at 133 MHz. Stop Clock mode: 5 mA max, 600 µA typical. (p. 58) — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- Section 12 (p. 65): "P (the maximum power consumption) is calculated by using a maximum ICC value of 931 mA at 3.3 V." That is 3.07 W. — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- Thermal equations (p. 65): TJ = TCASE + (P × θJC); TA = TJ − (P × θJA); TCASE = TA + (P × [θJA − θJC]). — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- Table 21 (p. 65), thermal resistance in °C/W for the 168-pin ceramic PGA; the heat sink is a 0.350 inch high unidirectional aluminium type:

  | Cooling | θJC | θJA at 0 ft/min | 200 | 400 | 600 | 800 | 1000 |
  |---|---|---|---|---|---|---|---|
  | No heat sink | 1.5 | 16.5 | 14.0 | 12.0 | 10.5 | 9.5 | 9.0 |
  | Heat sink | 2.0 | 12.0 | 7.0 | 5.0 | 4.0 | 3.5 | 3.25 |
  | Heat sink and fan | 2.0 | 5.0 | 4.6 | 4.2 | 3.8 | 3.5 | 3.25 |

  — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- Table 22 (p. 65), maximum ambient temperature at 133 MHz and 3.3 V:

  | Cooling | TCASE limit | 0 ft/min | 200 | 400 | 600 | 800 | 1000 |
  |---|---|---|---|---|---|---|---|
  | No heat sink | 55 °C | 8.9 °C | 16.6 | 22.7 | 27.3 | 30.4 | 32.0 |
  | Heat sink | 55 °C | 24.3 °C | 39.6 | 45.8 | 48.9 | 50.4 | 51.2 |
  | Heat sink and fan | 55 °C | 45.8 °C | 47.0 | 48.2 | 49.5 | 50.4 | 51.2 |
  | No heat sink | 85 °C | 38.9 °C | 46.6 | 52.7 | 57.3 | 60.4 | 62.0 |
  | Heat sink | 85 °C | 54.3 °C | 69.6 | 75.8 | 78.9 | 80.4 | 81.2 |
  | Heat sink and fan | 85 °C | 75.8 °C | 77.0 | 78.2 | 79.5 | 80.4 | 81.2 |

  — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)

### Inferences
- Derived from datasheet figures (arithmetic, not quoted): maximum 0.931 A × 3.3 V = 3.07 W; typical 0.825 A × 3.3 V = 2.72 W. Cross-check: Table 22's first cell, 55 − 8.9 = 46.1 °C = P × (16.5 − 1.5), gives P = 3.07 W, confirming AMD's basis.
- At the nominal 3.45 V the datasheet gives no separate ICC. Scaling current linearly with voltage gives about 0.97 A and 3.4 W maximum (estimate).
- An ADW (55 °C) without a heat sink in still air is only within specification below 8.9 °C ambient, i.e. it needs a heat sink in practice; an ADZ (85 °C) without a heat sink in still air is good to 38.9 °C ambient. This is the practical difference between the two parts at the rated voltage.
- **ESTIMATE of dissipation at 5 V (not from any source).** For CMOS at fixed clock frequency, dynamic current scales roughly with V and power with V squared. From the datasheet's 3.3 V figures: maximum about 0.931 × 5/3.3 = 1.41 A and about 7.1 W; typical about 1.25 A and about 6.3 W. At a 5.25 V rail the maximum is about 7.8 W. This is 2.1 to 2.3 times the rated dissipation. The estimate ignores the extra short-circuit and leakage current at higher voltage, so the true figure is more likely higher than lower.
- **ESTIMATE of temperatures at 5 V**, applying about 7 W to Table 21 (case-to-ambient = θJA − θJC):
  - No heat sink, still air (15 °C/W): about 105 °C rise over ambient. Far beyond the 85 °C case rating and the +110 °C absolute maximum case temperature under bias at any room temperature.
  - Heat sink, no airflow (10 °C/W): about 70 °C rise, so about 95 °C case at 25 °C ambient. Over the ADZ limit.
  - Heat sink and fan (3.0 °C/W): about 21 °C rise, so about 46 °C case at 25 °C ambient and about 61 °C at 40 °C ambient. Inside the ADZ's 85 °C limit, with the junction about 14 °C above the case.
- So with a fan-cooled heat sink the heat at 5 V is manageable on an ADZ by this estimate; the limit that is unavoidably broken at 5 V is the +4.6 V absolute maximum supply voltage, which is an electrical stress limit and not a thermal one.

### Gaps
- No source found gives a measured ICC or measured case temperature for an Am5x86 at 5 V.
- The datasheet does not say at which VCC within 3.0 to 3.6 V the 931 mA maximum applies; its thermal section uses 3.3 V.

## 4. CLKMUL, WB/WT, UP, VOLDET and other pins that matter on a 486DX-era board

### Takeaway
CLKMUL is pin R-17 on the 168-pin PGA, has an internal pull-up, and selects 3x when high or floating and 4x when low; AMD says it must be tied to VSS for the 133 MHz part. Pin R-17 is a no-connect on the original Intel 486DX, so in a plain 486DX socket the chip defaults to 3x (100 MHz at a 33 MHz bus) unless R-17 is grounded.

### Cited Findings
- Pin locations, 168-pin PGA (Section 1.2, p. 9): **CLKMUL R-17; WB/WT B-13; UP C-11; VOLDET S-4;** STPCLK G-15; SMI B-10; SMIACT C-12; SRESET C-10; HITM A-12; CACHE B-12; INV A-10; INC (Internal No Connect) at A-13, C-13 and J-1. Note 1: "VOLDET is connected internally to VSS." — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- CLKMUL pin description (Section 3): "The microprocessor samples the CLKMUL input signal at RESET to determine the design operating frequency. An internal pull-up resistor connects to VCC, which selects Clock-tripled mode if the input is High or left floating. For Clock-quadrupled mode, the input must be pulled Low. For 133-MHz processors, this input must always be connected to VSS to ensure correct operation." — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- Section 9.3 (p. 55): "if the CLKMUL pin is driven High at RESET, the processor uses a Clock-tripled mode. To ensure correct operation of the 133-MHz Am5X86 processor, always connect the CLKMUL input to VSS." — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- Section 9 (p. 55): "The Am5X86 processor is functionally identical to the Enhanced Am486 processor except for the function of the CLKMUL pin (see Section 9.3) and the redefinition of TR4 and TR5 to access the 16-Kbyte cache." — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- Table 1 (p. 1): the only clocking option listed is 133 MHz operating frequency from a 33 MHz input clock. — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- Secondary, consistent with the above: on a board with a DX4-style multiplier jumper, "the motherboard must be set to the 2x setting" (which pulls CLKMUL low) for the Am5x86 to run at 4x; Wikipedia cites Mueller, *Upgrading and Repairing PCs* (2003), p. 133. — [Wikipedia, Am5x86](https://en.wikipedia.org/wiki/Am5x86)
- WB/WT (p. 17): "If the processor samples WB/WT High at RESET, the processor is configured in Write-back mode... If WB/WT is sampled Low at RESET, all cache line fills are write-through. WB/WT has an internal weak pull-down." — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- CPU identification depends on WB/WT at RESET (Table 19, p. 56): DX after reset is 04Ex in write-through mode and 04Fx in write-back mode; the CPUID model is Eh in write-through mode. — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- UP (p. 17): "The processor samples the Upgrade Present (UP) pin in the clock before the falling edge of RESET. If it is Low, the processor tri-states its outputs immediately. UP must remain asserted to keep the processor inactive. The pin uses an internal pull-up resistor." (The datasheet's sub-heading for UP reads "Write/Read (Input)", an evident typesetting error.) — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- VOLDET (p. 17): "(168-pin PGA package only) Voltage Detect (Output). VOLDET provides an external signal to allow the system to determine the CPU input power level (3 V or 5 V). For Am5X86 processors, the pin ties internally to VSS." — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- VCC5 (p. 17 note): "The Am5X86 microprocessor does not use the VCC5 pin used by some 3-V, clock-tripled, 486-based processors. The corresponding pin on the Am5X86 microprocessor is an Internal No Connect (INC)." This is pin J-1. — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- Internal pull resistors on the other added pins (Section 3): STPCLK has an internal pull-up; SRESET has an internal pull-down; INV, EADS and BOFF have internal weak pull-ups; SMI "has an internal pull-up resister". Recommendation for unused inputs (p. 57): active-low inputs to VCC through about 20 kΩ, active-high inputs to GND. — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- Original Intel 486DX no-connect pins ("Pin Cross Reference by Pin Name" table): **A3, A10, A12, A13, A14, B10, B12, B13, B14, B16, C10, C11, C12, C13, G15, R17, S4**, with a note that A3, A14, B14 and B16 "are no longer No-Connects on the 50 MHz version" (they became the JTAG pins). J1 is listed as a VCC pin on the 486DX. (S4 is read from OCR text that renders "S" as "8".) — [I486](https://bitsavers.mirrorservice.org/components/intel/80486/486DX_Data_Sheet_Oct92.pdf)

### Inferences
- Mapping the 486DX no-connects to Am5x86 functions, and what happens if the board leaves each pin open:

  | PGA pin | 486DX | Am5x86 | If left open on an old board |
  |---|---|---|---|
  | R-17 | NC | CLKMUL (input, pull-up) | Floats high: **3x, 100 MHz at 33 MHz bus**. Must be tied to VSS for 4x |
  | B-13 | NC | WB/WT (input, weak pull-down) | Low: write-through cache, the 486DX-compatible mode. Correct for an old board |
  | C-11 | NC | UP (input, pull-up) | High: CPU active. Must not be grounded |
  | S-4 | NC | VOLDET (tied to VSS inside the chip) | Harmless if open. A board that drives S-4 would be shorted to ground through the chip |
  | G-15 | NC | STPCLK (input, pull-up) | Inactive |
  | B-10 | NC | SMI (input, pull-up) | Inactive |
  | C-10 | NC | SRESET (input, pull-down) | Inactive |
  | A-10 | NC | INV (input, weak pull-up) | Only sampled with EADS; no effect in write-through mode |
  | A-12, B-12, C-12 | NC | HITM, CACHE, SMIACT (outputs) | Unused |
  | A-13, C-13 | NC | INC | No effect |
  | J-1 | VCC | INC | Board feeds VCC to an unconnected pin; no effect |

- On a board with no multiplier jumper, the datasheet requirement amounts to connecting pin R-17 to ground (at the socket, on an interposer, or by a wire to a nearby VSS pin; the datasheet's pin table lists P-17 as VSS, two positions along the same row, with PCHK at Q-17 in between). The datasheet says "connected to VSS" and does not specify a resistor.
- "NC on the Intel 486DX" does not prove a given motherboard leaves the socket position unconnected. OverDrive-ready and SL-enhanced boards wire some of these positions (UP, SMI, STPCLK and others), so each board needs checking.
- Write-back mode needs chipset support (HITM, INV and so on); with B-13 open the chip stays in write-through mode and identifies itself with ID 04Ex.

### Gaps
- Whether the Compaq Portable 486c's CPU socket leaves R-17, B-13, C-11 and S-4 unconnected was not researched here.
- The datasheet gives no value for the CLKMUL internal pull-up, only the generic input leakage limit for pulled-up inputs (IIL −400 µA max at VIL = 0.45 V).
- The 3x mode is described but 100 MHz operation of the "133" part is not characterised in the datasheet.

## 5. Did AMD permit 5 V operation, and what do community reports say happens at 5 V?

### Takeaway
AMD never states that 5 V supply operation is permitted: the datasheet says the chip "requires only 3.3 V as input power", guarantees function only at 3.0 to 3.6 V, and rates the supply at +4.6 V absolute maximum; the only 5 V allowance is for I/O signals. Community reports are anecdotal and mixed: several people report chips working at 5 V for days to about a year, others report or predict overheating and failure, and no measured or controlled data was found.

### Cited Findings
Datasheet (primary):
- The only 5 V capability claimed is on the I/O: "3-V core with 5-V tolerant I/O" (p. 1), and the chip is meant "to operate in 3-V sockets in systems that use 5-V I/O" (p. 57). — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- Supply absolute maximum +4.6 V; "Stresses above those listed... may cause permanent device failure. Functionality at or above these limits is not implied." (p. 58) — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- The process is "Advanced 0.35-µ CMOS-process technology" (p. 1). — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)
- VOLDET is tied to VSS so that a board which reads the pin can tell a 3 V CPU is fitted (p. 17). — [DS](https://www.amd.com/content/dam/amd/en/documents/archived-tech-docs/datasheets/19751.pdf)

Community reports read directly (through a page summariser):
- Wikipedia talk page, 2006, one contributor's personal account: he ran an **ADW at 5 V "for nearly a year"**, and it stayed cooler than the surface-mount 486SX-33 it replaced. He also says the ADW "could tolerate running at a full 5 volts" but "probably could not tolerate it for long without extreme cooling", and that the ADZ "ran hotter". These statements are one person's recollection and partly contradict each other. — [Wikipedia Talk:Am5x86](https://en.wikipedia.org/wiki/Talk:Am5x86)
- Wikipedia's article itself says nothing about 5 V operation beyond the need for a regulator, and notes that upgrade kits paired the chip "with a voltage regulator and socket converter" for older boards. — [Wikipedia, Am5x86](https://en.wikipedia.org/wiki/Am5x86)
- Red Hill's CPU guide does not discuss voltage or 5 V operation at all. It calls the chip "the last and the best of all the 486s" and says "133s were incredibly reliable" (at their proper voltage, in the author's shop machines, which ran until 1999 and 2002). — [Red Hill CPU Guide](https://redhill.net.au/c/c-6.html)

Vogons reports, from search-engine summaries only (posts not opened; the site refused connections; the URLs are the result set the summary was drawn from, and which post carries which statement was not confirmed):
- A poster warns of Am5x86 chips: "They will overheat at 5 V and ruin." — Vogons, one of [p=795725](https://www.vogons.org/viewtopic.php?p=795725), [p=946403](https://www.vogons.org/viewtopic.php?p=946403), [p=953087](https://www.vogons.org/viewtopic.php?p=953087)
- A poster cites the AMD datasheet's 4.6 V absolute VCC limit and concludes that 5 V "is not really safe". This matches the datasheet figure verified above. — Vogons, same result set, e.g. [p=795730](https://www.vogons.org/viewtopic.php?p=795730)
- A poster recalls another user who ran an Am5x86 ADW at 5 V and 200 MHz with a large Pentium 4 style heat sink and fan, and "ran all the 486 benchmarks on my list without any problem". — Vogons, same result set, e.g. [p=1233368](https://www.vogons.org/viewtopic.php?p=1233368)
- A poster found that with the board set to 5 V the system worked and the chip was "barely warm" despite an overvolt of about 44%. — Vogons, e.g. [p=946403](https://www.vogons.org/viewtopic.php?p=946403)
- A poster has "read some people have run their 5x86 without incident on 5v but think this is somewhat risky". — Vogons, e.g. [p=816129](https://www.vogons.org/viewtopic.php?p=816129)
- A poster recalls that machines with 3.3 V CPUs in 5 V-only boards ran "anywhere between 7 to 30 days before they became unstable or failed altogether" (3.3 V 486-class CPUs generally, not specifically the Am5x86). — Vogons, e.g. [p=795725](https://www.vogons.org/viewtopic.php?p=795725)
- For the Intel DX4 (also 3.3 V, with a 4.6 V absolute maximum per its datasheet as quoted on Vogons): one user ran a DX4 at 5 V for a few days and reports "It's still OK now at 3.3v years later"; another had a DX4-100 "for a while at 5v" that still worked afterwards. — Vogons, e.g. [p=694042](https://www.vogons.org/viewtopic.php?p=694042), [p=641047](https://www.vogons.org/viewtopic.php?p=641047)
- A board built without its regulator is described as 5 V-only, with the voltage jumpers present but doing nothing. The usual advice is an in-socket regulator/interposer or a ready-made upgrade (Kingston TurboChip, Evergreen 586) that carries its own regulator. — Vogons, e.g. [p=760272](https://www.vogons.org/viewtopic.php?p=760272), [p=616620](https://www.vogons.org/viewtopic.php?p=616620)

### Inferences
- Sources agree that an Am5x86 will usually boot and run at 5 V; nobody reports instant destruction. They disagree on what follows: reports range from "nearly a year" without trouble to instability or death within a month. None of the reports controls for cooling, rail voltage or duty cycle, so no lifetime can be stated.
- The heat reports conflict with each other ("barely warm" against "will overheat... and ruin") and partly with physics: dissipation at 5 V should be roughly double (see the estimate in section 3). The likely reconciliation is cooling: with a fan-cooled heat sink about 7 W is easily carried, and without one it is not.
- The "ADW tolerates 5 V, ADZ runs hotter" lore has no support in the datasheet, which gives both parts the same electrical ratings. If anything the ADZ's 85 °C rating gives it more thermal margin at 5 V.
- Because the 4.6 V limit is a voltage-stress rating on a 0.35 µm process, good cooling addresses only part of the risk. Gradual degradation (the datasheet's "may affect device reliability") is consistent with the "worked for a while, then became unstable" pattern in some reports, but no source demonstrates the failure mechanism.
- For a 5 V-only socket with no regulator, every source that gives advice recommends a regulator interposer or a self-regulated upgrade module instead of running the bare chip at 5 V.

### Gaps
- No AMD document was found that addresses 5 V supply operation directly, either to permit or to forbid it, beyond the ratings quoted.
- **The Vogons posts could not be opened**, so authors, exact wording, dates and the post-to-URL mapping above are unverified. forum.vcfed.org and cpu-world.com were not reached at all. A follow-up with working access to Vogons should confirm these before any of them is quoted.
- No report was found that states how an Am5x86 failed at 5 V (sudden death, gradual instability, or collateral damage to the board), nor any measured temperature at 5 V.
- No report specific to the ADZ at 5 V in a regulator-less board was found; the one first-hand long-duration account concerns an ADW.
