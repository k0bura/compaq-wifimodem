# Compaq Portable 486c processor board: CPU socket, CPU supply voltage, and native 3.3 V / 3.45 V capability

Source abbreviations used below:

- **MSG** = Compaq Portable 486c Maintenance and Service Guide, First Edition October 1991, text number 128987-001 (88-page text-layer PDF; its figures are not reproduced in this copy, only captions and tables). https://ftp.mirrorservice.org/sites/www.bitsavers.org/pdf/compaq/Compaq_Portable_486/Compaq_Portable_486c_-_Maintenance_and_Service_Guide.pdf
- **REF** = Compaq Portable 486c Reference Guide 128984-001, November 1991 (also in the repo at `reference/128984-001_Portable_486C_Reference_Guide_199111.pdf`). https://ftp.mirrorservice.org/sites/www.bitsavers.org/pdf/compaq/Compaq_Portable_486/128984-001_Portable_486C_Reference_Guide_199111.pdf
- **OPT** = Compaq Portable Line Options list 119400-006, Sixth Edition November 1991. https://ftp.mirrorservice.org/sites/www.bitsavers.org/pdf/compaq/Compaq_Portable_486/119400-006_Portable_Line_Options_199111.pdf
- **VCF** = VCFed thread "Latest score: Compaq Portable 486c". https://forum.vcfed.org/index.php?threads/latest-score-compaq-portable-486c.65708/
- **RETROPAQ** = Retropaq, "The Compaq Portable 486" (2019). https://www.retropaq.com/the-compaq-portable-486/
- **WIKI** = Wikipedia, "Compaq Portable 486". https://en.wikipedia.org/wiki/Compaq_Portable_486

Both MSG and REF were read directly as extracted text (pdftotext), not through a summariser. VCF, RETROPAQ and WIKI were read through a summarising fetch tool, so the quotes from them are as that tool returned them and have not been checked against the raw pages.

## What exact CPU socket is on the Portable 486c processor board (168-pin PGA, LIF or ZIF)? Is there also a Weitek 4167 socket?

### Takeaway
Compaq's own documents confirm only that the CPU sits in a "connector" on a separate, removable processor board, and secondary sources confirm it is socketed; no source I found states the pin count or LIF/ZIF. The service guide's processor board connector list has five items and no Weitek or coprocessor socket.

### Cited Findings
- The processor board's connectors are listed as exactly five items: "1. Memory Module Connectors, Slots 2, 3, and 4; 2. Intel 486 33 MHz Microprocessor Connector; 3. System ROM Connector; 4. Real Time Clock/Battery Connector; 5. Memory Module Connector, Slot 1" (Table 4-5). No coprocessor or Weitek connector is listed. — [MSG](https://ftp.mirrorservice.org/sites/www.bitsavers.org/pdf/compaq/Compaq_Portable_486/Compaq_Portable_486c_-_Maintenance_and_Service_Guide.pdf)
- The processor board is a separate card that plugs into a "Processor Slot" on the I/O board (Table 4-6, item 6), is held to the display pan by five Torx T-15 screws, and is "pull[ed] out of the slot" after the video board is removed. — [MSG](https://ftp.mirrorservice.org/sites/www.bitsavers.org/pdf/compaq/Compaq_Portable_486/Compaq_Portable_486c_-_Maintenance_and_Service_Guide.pdf)
- The CPU is described as a "33-MHz 486 microprocessor with an integrated numeric coprocessor and 8 Kbytes of cache memory". The guide does not mention a socket type, a Weitek option or an OverDrive socket. — [REF](https://ftp.mirrorservice.org/sites/www.bitsavers.org/pdf/compaq/Compaq_Portable_486/128984-001_Portable_486C_Reference_Guide_199111.pdf)
- Both the 33 MHz and 66 MHz varieties "were socketed and easily upgradeable"; the spec line reads "CPU: 486DX2 @ 33 Mhz (socketed / upgradeable to AMD 5x86 133 MHz)". ("486DX2 @ 33 MHz" is evidently a typo on that page for 486DX; the official guide says 33-MHz 486.) The page does not give a socket type or pin count. — [RETROPAQ](https://www.retropaq.com/the-compaq-portable-486/)
- Wikipedia calls the CPU "socketed" (citing Retropaq and InfoWorld 1992-05-04) but does not name the socket. — [WIKI](https://en.wikipedia.org/wiki/Compaq_Portable_486)
- The November 1991 Portable Line options list has a COPROCESSORS section listing "Weitek-3167 Coprocessor", 387, 387SX, 80C287 and 80287 parts. No Weitek 4167 is listed. The per-model tick columns did not survive text extraction, so the list does not show which model each coprocessor applies to. — [OPT](https://ftp.mirrorservice.org/sites/www.bitsavers.org/pdf/compaq/Compaq_Portable_486/119400-006_Portable_Line_Options_199111.pdf)
- Owners have physically swapped the CPU for other PGA parts: an Intel OverDrive ("from 33mhz to 100mhz with an overdrive processor"), an Intel 486DX4-100 OverDrive, and an AMD Am5x86-P75 ("Am486DX5-133W16BGC"). — [VCF](https://forum.vcfed.org/index.php?threads/latest-score-compaq-portable-486c.65708/)

### Inferences
- The socket is very probably a plain 168-pin PGA 486 socket (17x17, no OverDrive pin). Reasons: the board was designed in 1991 for a 486DX-33, which exists only as a 168-pin PGA part; and Compaq documents no OverDrive or upgrade socket. This is inference, not a documented fact.
- The 3167 in the options list is a 386-socket part (used with 386 machines), so it almost certainly applies to the Portable 386 column, not the 486c. Together with the five-item connector table, this makes a Weitek 4167 socket on the 486c processor board unlikely. Inference; the lost tick columns in the PDF would settle it if viewed as an image.
- The diagnostic message "102-14 Switch indicates no numeric coprocessor present" in MSG is part of Compaq's generic error code table and is not evidence of a coprocessor switch on this machine.

### Gaps
- Pin count and LIF versus ZIF: no source found states either. The MSG figures (4-x, 5-10, 5-11) that would show the board are absent from the text-layer PDF. The user can settle this by looking at the board.
- No photo of processor board 128897-001 was found (eBay search turned up only other Compaq boards, e.g. a different 486DX-33 board 129127-001 that is not this one).
- The "COMPAQ PORTABLE 486c Technical Reference Guide" exists as an orderable item (listed in OPT) but is not on Bitsavers; its part number is not legible in the extracted text and I did not find a scan. It is the document most likely to give the socket and power details.

## What processor board assemblies/spare part numbers exist for the Portable 486c and 486c/66? Does any have a voltage regulator near the socket or any voltage selection?

### Takeaway
Only one processor board part number is confirmed: spare 128897-001 for the 33 MHz Portable 486c. No part number for a 66 MHz board was found, and no source documents a voltage regulator or voltage selection on any processor board for this machine.

### Cited Findings
- Processor Board spare part number: 128897-001. Related spares: System ROM 128939-001, Real Time Clock/Battery 126570-001, I/O Board 128949-001, Video Board 128899-001, Power Supply 128898-001, 4 Megabyte Memory Module 118741-001 (Tables 4-7 and 4-9). — [MSG](https://ftp.mirrorservice.org/sites/www.bitsavers.org/pdf/compaq/Compaq_Portable_486/Compaq_Portable_486c_-_Maintenance_and_Service_Guide.pdf)
- MSG is dated October 1991 and covers only the 33 MHz model; it contains no mention of a 66 MHz board. Text search of the whole guide for "regulator", "3.3" (as a voltage) and voltage selection on the processor board found nothing. — [MSG](https://ftp.mirrorservice.org/sites/www.bitsavers.org/pdf/compaq/Compaq_Portable_486/Compaq_Portable_486c_-_Maintenance_and_Service_Guide.pdf)
- 66 MHz DX2 versions existed; Wikipedia names them "486/66" and "486/66c", and gives US$10,999 for the 210 MB colour model "available after May 1992" (citing InfoWorld 1992-05-04). Owners on VCFed write "486c/66". — [WIKI](https://en.wikipedia.org/wiki/Compaq_Portable_486); [VCF](https://forum.vcfed.org/index.php?threads/latest-score-compaq-portable-486c.65708/)
- A commenter on Retropaq reports a 486c/66 underside label reading "Series 2713" and "FCC ID: CNT75MA99". — [RETROPAQ](https://www.retropaq.com/the-compaq-portable-486/)
- For comparison only (different machines, not shown to share this board): a Systempro 486DX2/66 processor board carries spare number 133825-001. — [cctalk](https://classiccmp.org/pipermail/cctalk/2015-January/002271.html)

### Inferences
- A 1991 board designed for a 5 V 486DX-33, fed from a supply with only +5/+12/-12 V outputs, has no reason to carry a CPU core regulator; 3.3 V 486 parts (DX4, 1994) postdate the design. So the 33 MHz board 128897-001 almost certainly feeds the socket +5 V directly. Inference from dates and the power supply table, not from a schematic or photo.
- The DX2-66 is also a 5 V part, so the 66 MHz board would not need a regulator either. Whether the 66 MHz machine used a new board or the same board with a different CPU, ROM and oscillator is unknown.

### Gaps
- Spare/assembly number of the 486c/66 processor board: not found. Not guessed.
- Assembly ("Assy No.") number of the 33 MHz processor board: not given in MSG (MSG gives an assembly number only for the I/O board, 002142).
- Whether the 486c/66 uses a different system ROM from 128939-001: not found.
- No board photo found to confirm the absence of a regulator visually.
- No evidence found that the 486c processor board is shared with the Deskpro 486/33M, Deskpro/M family or Systempro/LT. The physical arrangement (card in a "Processor Slot" on the I/O board, with the memory modules on it) resembles Compaq's modular processor board idea of that period, but I found no source linking part numbers, so treat any cross-model claim as unsupported.

## Does Compaq documentation list any jumpers or switches on the processor board?

### Takeaway
No. The service guide's "Jumper and Switch Information" chapter covers only the six switches on the I/O board (Assy No. 002142) and lists nothing for the processor board, which agrees with the user's observation.

### Cited Findings
- Chapter 6: "This chapter provides the switch settings for the COMPAQ PORTABLE 486c Personal Computer I/O board. The I/O board contains six switches." Table 6-1 is headed "I/O Board Switch Settings (Assy No. 002142)". — [MSG](https://ftp.mirrorservice.org/sites/www.bitsavers.org/pdf/compaq/Compaq_Portable_486/Compaq_Portable_486c_-_Maintenance_and_Service_Guide.pdf)
- Switch functions: SW1 integrated video controller enable/disable; SW2 EISA configuration lock; SW3 diskette write protect; SW4 force diskette boot; SW5 clear power-on password; SW6 clear configuration memory. None concerns CPU type, clock or voltage. — [MSG](https://ftp.mirrorservice.org/sites/www.bitsavers.org/pdf/compaq/Compaq_Portable_486/Compaq_Portable_486c_-_Maintenance_and_Service_Guide.pdf)
- The processor board connector table (Table 4-5) lists no jumpers or switches. — [MSG](https://ftp.mirrorservice.org/sites/www.bitsavers.org/pdf/compaq/Compaq_Portable_486/Compaq_Portable_486c_-_Maintenance_and_Service_Guide.pdf)
- The reference guide mentions jumpers and switches only for ISA expansion boards and the I/O board security switch ("Switch-controlled (switch on I/O Board)"). — [REF](https://ftp.mirrorservice.org/sites/www.bitsavers.org/pdf/compaq/Compaq_Portable_486/128984-001_Portable_486C_Reference_Guide_199111.pdf)

### Inferences
- With no documented jumpers, there is no factory means to set a clock multiplier or CPU voltage; the user's soldered wire for the Am5x86 4x multiplier is consistent with that. (The user's report itself is first-hand and not from a source I can cite.)

### Gaps
- Undocumented jumpers or unpopulated option pads on the board cannot be ruled out from documents alone; only board inspection or the Technical Reference Guide would show them.
- Nothing found for a 66 MHz board.

## The machine's power supply provides only +5 V, +12 V and -12 V per the service guide. Is there any 3.3 V rail anywhere in the machine?

### Takeaway
Confirmed: the power supply has three outputs only, +5 V, +12 V and -12 V. No Compaq document found mentions a 3.3 V rail anywhere in the machine.

### Cited Findings
- Power supply VDC outputs (Chapter 1.4): nominal 5 V, 12 V, -12 V; minimum current 1.5 A / 0.1 A / 0 A; maximum 12 A / 4.2 A / 1 A; peak 18 A / 6 A / 1 A; regulation tolerance 3% / 5% / 5%. Operating power 125 W, of which "60W maximum available through EISA expansion slots". — [MSG](https://ftp.mirrorservice.org/sites/www.bitsavers.org/pdf/compaq/Compaq_Portable_486/Compaq_Portable_486c_-_Maintenance_and_Service_Guide.pdf)
- The other documented supply voltages in the machine are 5 V and 12 V to the display (5 VDC 150 mA, 12 VDC 420 mA) and 4.5 to 5.5 VDC to the keyboard. — [MSG](https://ftp.mirrorservice.org/sites/www.bitsavers.org/pdf/compaq/Compaq_Portable_486/Compaq_Portable_486c_-_Maintenance_and_Service_Guide.pdf)
- The reference guide's specifications give only AC input and 125 W steady-state power, with no DC rail other than those above. — [REF](https://ftp.mirrorservice.org/sites/www.bitsavers.org/pdf/compaq/Compaq_Portable_486/128984-001_Portable_486C_Reference_Guide_199111.pdf)

### Inferences
- With a +5 V rail at 3% tolerance (4.85 to 5.15 V) and no 3.3 V output, any 3.3 V or 3.45 V CPU needs its own regulator, on the CPU package (OverDrive-style) or on an interposer. No native 3.3/3.45 V supply exists in the documented machine. This follows from the power table plus the absence of any documented regulator; it is not stated in so many words by Compaq.
- The EISA slots carry no 3.3 V either (EISA/ISA define +5, -5, +12, -12 only); -5 V is not among this supply's outputs. General bus knowledge, not from the sources above.

### Gaps
- No schematic or board-level power description was found, so a small local regulator for some other purpose (LCD bias, for instance) cannot be excluded; nothing suggests one feeds the CPU socket.

## Are there documented cases of people running a DX4, Am5x86 or upgrade chip in a Compaq Portable 486c, and what adapter/regulator did they use? Any reports of the Compaq BIOS refusing or mis-detecting such CPUs?

### Takeaway
Yes, a handful, all thin on detail: Intel DX4-100 OverDrive chips work in the 486c (two reports), an Am5x86-133 runs in at least two machines (one a 486c/66), and one owner's AMD-based upgrade to a 133 MHz 5x86 would not boot in a 486c. Nobody states which adapter or regulator was used, and nobody reports what the Compaq setup utility identifies the CPU as.

### Cited Findings
- norm8332 (15 Jul 2018), Portable 486c dated 1991 ("486-33 (66?)", colour TFT, 8 MB before upgrades): upgraded "the processor from 33mhz to 100mhz with an overdrive processor I had"; "This thing works great". No part number, adapter or voltage detail given. — [VCF](https://forum.vcfed.org/index.php?threads/latest-score-compaq-portable-486c.65708/)
- mikerofone (7 Feb 2021), a 486c/66: found that the 486 CPU had been replaced with an AMD "Am5x86-P75 / Am486DX5-133W16BGC". The post implies it works but does not say so outright, and gives no interposer or regulator detail. — [VCF](https://forum.vcfed.org/index.php?threads/latest-score-compaq-portable-486c.65708/)
- Shadow Lord (7 Feb 2021), "my 486c": "I tried upgrading mine with a working AMD Power Stacker 486 to 133 MHz 5X86" (known working in other boards) and "the system refused to boot"; "I have an Intel 486DX4-100 OD chip in there" and it works. He asks "if the BIOS in the 486c/66 is different then the one in the original model" and what the configuration utility identifies the CPU as. As of the fetched thread there is no answer. — [VCF](https://forum.vcfed.org/index.php?threads/latest-score-compaq-portable-486c.65708/)
- Retropaq's author runs "an AMD 5x86 CPU at 133 Mhz" in a restored Portable 486 (built from donor units including a 486c/66) and describes the machine as "upgradeable to AMD 5x86 133 MHz". No adapter, regulator or multiplier detail given. — [RETROPAQ](https://www.retropaq.com/the-compaq-portable-486/)
- General background from a search summary, not specific to this machine: the Am5x86 runs at 3.45 V and "will physically fit into ... the original 168-pin 80486 socket, but doing this requires a replacement voltage regulator"; Kingston's TurboChip is an Am5x86 upgrade with a 168-pin design that includes a voltage regulator. — [Wikipedia, Am5x86](https://en.wikipedia.org/wiki/Am5x86)

### Inferences
- The one consistent success is the Intel DX4 OverDrive, which carries its own regulator and so needs nothing from the board but +5 V. That fits a 5 V-only socket.
- The working Am5x86 installs (mikerofone's, Retropaq's, and the user's) must have had a regulator somewhere between the +5 V socket and the chip, since the machine documents no 3.45 V source; the posts simply do not describe it. Inference.
- Shadow Lord's failure is a single unexplained data point. It could be the BIOS, the particular upgrade product, its multiplier or clock expectations, or seating. His BIOS-difference idea is his own speculation and is unanswered. It should not be reported as "the 486c BIOS rejects Am5x86".
- No report of BIOS mis-detection was found; equally, no report of correct detection.

### Gaps
- The Vogons thread "Compaq Portable 486c" (https://www.vogons.org/viewtopic.php?t=55264) returned HTTP 403 to the fetch tool. A search summary says it deals with power supply capacitors and LCD failure; I could not check it for CPU content.
- No documented case found of a Kingston TurboChip, Evergreen 586, Cyrix 5x86 or a bare (non-OverDrive) DX4 in this machine.
- No upgrade reports found for the Deskpro 486/33M, Deskpro/M or Systempro/LT that could be tied to this board; I did not search those models in depth because no source links their processor boards to the 486c's.
- No Reddit or YouTube write-ups surfaced in the searches run.
- InfoWorld 1992-05-04 (https://books.google.com/books?id=4j0EAAAAMBAJ&pg=PA8), the primary source for the 66 MHz models, was not read; it may say whether Compaq offered a processor board upgrade from 33 to 66 MHz.
