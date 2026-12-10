# Voltage-regulator interposers and packaged upgrades for running an Am5x86-P75 (3.45 V) in a plain 168-pin 5 V 486 socket

Research date: 2026-12-06. Target: Compaq Portable 486c processor board, plain 168-pin (17x17, no outer row) 5 V PGA socket, no on-board regulator, no jumpers.

Source access notes (they affect confidence throughout):

- Fetched and read in full: the scrapcomputing and JayesonLS GitHub READMEs, ardent-tool.com pages, cpushack.com upgrade page, a cached 1997 Kingston product page, Wikipedia, and the AMD Am486DE2 datasheet PDF (pin table, thermal tables and package drawing read directly from the PDF pages).
- Vogons.org refused connections during this session, and cpu-world.com did not resolve. Every Vogons and cpu-world item below comes from search-result snippets only, not from the full thread. They are marked "(snippet only)".
- The AMD Am5x86 datasheet itself (AMD publication 19751) could not be retrieved (amd.com timed out). Am5x86-specific electrical figures are therefore thin; see Gaps.

## Original 1990s products: which fit a 168-pin socket, what they include, regulator, availability

### Takeaway
Several 1990s products were sold specifically to put an Am5x86 into 5 V 486 sockets, and the Kingston TurboChip 133, Evergreen 586/133, PowerLeap PL/586-133 and Gainbery units are documented as 168-pin-layout parts with regulator and fan included; the Trinity Works PowerStacker 5x86 is a 169-pin part that needs a "socket extender" in a 168-pin socket. No regulator part numbers and no dated 2025-2026 prices were found for any of them.

### Cited Findings

Kingston TurboChip 133 (TC5x86/133)
- Built on the AMD Am5x86-P75, 133 MHz, clock-quadrupled; described as a chip-for-chip replacement that fits the existing processor socket or an Intel OverDrive socket — [Kingston product page, 1997, cached copy](https://data.phys.ucalgary.ca/sort_by_project/other/poca/eu9363/003/NETSCAPE/CACHE/M0PKRH20.HTM)
- "168 pin PGA layout design", so one part works with or without an OverDrive socket — [Kingston product page, 1997](https://data.phys.ucalgary.ca/sort_by_project/other/poca/eu9363/003/NETSCAPE/CACHE/M0PKRH20.HTM)
- Includes a "5 to 3 volt" regulator and a cooling fan; same footprint as the original 486 but the fan makes it 7/8 inch taller — [Kingston product page, 1997](https://data.phys.ucalgary.ca/sort_by_project/other/poca/eu9363/003/NETSCAPE/CACHE/M0PKRH20.HTM)
- Kingston supplied a PGA socket extension for some ZIF socket types — [Kingston product page, 1997](https://data.phys.ucalgary.ca/sort_by_project/other/poca/eu9363/003/NETSCAPE/CACHE/M0PKRH20.HTM)
- Supports external bus speeds up to 33 MHz; Kingston claimed a 95% compatibility rate in its own field test (half name-brand systems, half clones) — [Kingston product page, 1997](https://data.phys.ucalgary.ca/sort_by_project/other/poca/eu9363/003/NETSCAPE/CACHE/M0PKRH20.HTM)
- 1997 retail price $139 (promotional $129 until 31 May 1997) — [Kingston product page, 1997](https://data.phys.ucalgary.ca/sort_by_project/other/poca/eu9363/003/NETSCAPE/CACHE/M0PKRH20.HTM)
- cpushack lists it as "Sockets 1-2-3 / 169 pins", AMD DX5 CPU, integrated fan, and says 160 MHz is usually attainable — [cpushack upgrade processors](https://www.cpushack.com/UpgradeProcessors.html); this conflicts with Kingston's own "168 pin PGA layout" statement — [Kingston product page, 1997](https://data.phys.ucalgary.ca/sort_by_project/other/poca/eu9363/003/NETSCAPE/CACHE/M0PKRH20.HTM)
- A Vogons poster describes the module as a small PCB with a QFP Am5x86 soldered on and "a couple of voltage regulators"; another says some Kingston modules have no heatsink, just a fan glued to the Am5x86 (snippet only) — [Vogons](https://www.vogons.org/viewtopic.php?p=1306107)

Evergreen 586/133
- Listed as Sockets 1-2-3, 168 pins, AMD DX5-133, integrated fan; Evergreen offered BIOS upgrades for compatibility — [cpushack upgrade processors](https://www.cpushack.com/UpgradeProcessors.html)
- The Am5x86 version has the Am5x86-133 in QFP soldered to the board, with three jumper blocks: socket type (left), multiplier (centre: 3x or 4x), L1 cache mode (right: WT or WB) — [ardent-tool 486 interposers](https://ardent-tool.com/CPU/486_interposer.html)
- An earlier Evergreen 586 carrier was sold with the Cyrix 5x86 100 and 133; jumpers for multiplier, write-back vs write-through and socket type; "fits the OD or main socket" — [ardent-tool 486 interposers](https://ardent-tool.com/CPU/486_interposer.html)
- A Vogons poster says the Evergreen Am5x86 interposer contained only a voltage regulator and capacitors, and that it used 8 x 10 uF capacitors in parallel where other interposers use a single 10 uF (snippet only) — [Vogons](https://www.vogons.org/viewtopic.php?p=1231622)

PowerLeap PL/586-133
- Listed as "Socket 486 / 168 pins", Am5x86-P75, speeds 120-133, includes voltage regulators, integrated fan — [cpushack upgrade processors](https://www.cpushack.com/UpgradeProcessors.html)
- The PL586-133 has a QFP Am5x86-P75 soldered on; the socketed PL586 has three DIP switches: SW1 socket type (On = standard 486 socket, Off = OverDrive/487SX socket), SW2 cache mode (On = WB, Off = WT), SW3 multiplier (On = 2x/4x, Off = 3x) — [ardent-tool 486 interposers](https://ardent-tool.com/CPU/486_interposer.html)

Trinity Works PowerStacker 5x86 and Trinity Works 3.45 V converter
- The PowerStacker 5x86 fits a 169-pin socket directly; in a 168-pin socket a "socket extender" is required, and because the extender lacks the extra (key) pin the module can then be inserted in the wrong orientation — [PowerStacker install guide](https://ardent-tool.com/CPU/PowerStacker/5x86/5x86install.html)
- Trinity's pre-install page tells owners of 168-pin sockets not to install until they have contacted Trinity support; the extender was not included in some kits and was sent free on request — [PowerStacker "Before You Begin"](https://ardent-tool.com/CPU/PowerStacker/5x86/5x86beforeyoubegin.html)
- An extender may also be needed for ZIF sockets with an overhead bar — [PowerStacker install guide](https://ardent-tool.com/CPU/PowerStacker/5x86/5x86install.html)
- Some versions have a fan powered from a drive power connector via a pass-through plug; others have the fan wired to the module — [PowerStacker install guide](https://ardent-tool.com/CPU/PowerStacker/5x86/5x86install.html)
- In a system with a soldered 486 and an OverDrive socket it goes in the OverDrive socket; with both a standard socket and an OverDrive socket it goes in the standard socket — [PowerStacker "Before You Begin"](https://ardent-tool.com/CPU/PowerStacker/5x86/5x86beforeyoubegin.html)
- A separate bare "Intel 486 CPU 3.45V Voltage Converter Adapter by TrinityWorks" is described in a reseller listing as letting an AMD 5x86-133 be installed in older 486 boards, with DIP switches for cache mode (snippet only; the listing page returned HTTP 403) — [desertcart listing](https://www.desertcart.lk/products/23151813-intel-486-cpu-3-45v-voltage-converter-adapter)
- A Vogons user reports the PowerStacker "worked in almost every 486 socket I put it in"; another notes a 169-pin CPU will still fit most 168-pin sockets (snippet only) — [Vogons](https://www.vogons.org/viewtopic.php?p=781611)

Gainbery
- Gainbery MAXimizer GB586 (75/120/133): "Socket 486 / 168 pins", Cyrix/IBM 5x86 (the 133 is described as an AMD chip), integrated fan — [cpushack upgrade processors](https://www.cpushack.com/UpgradeProcessors.html)
- Gainbery GB586-133NB notebook version: CPU runs at 3.45 V, draws 1.5 A, fan on 5 V — [cpushack upgrade processors](https://www.cpushack.com/UpgradeProcessors.html)

Buffalo, JC World, ACE, generic "PGA-DX4/2"
- Buffalo HAS-33T: designed for an OverDrive socket with key pin (169-pin layout), fixed 3x, no voltage or speed jumper; the page author describes a rework via pin R17 to get 4x — [ardent-tool 486 interposers](https://ardent-tool.com/CPU/486_interposer.html)
- JC World Am5x86 QFP module: fixed 4x, no jumpers; a component inside the socket plug stops it fitting certain ZIF and LIF sockets on IBM boards — [ardent-tool 486 interposers](https://ardent-tool.com/CPU/486_interposer.html)
- ACE 486 interposer: 3x as built, works with the Am5x86; 4x rework moves R17 from Vcc to Vss — [ardent-tool 486 interposers](https://ardent-tool.com/CPU/486_interposer.html)
- Unknown-maker PGA DX4/2 interposer (possibly JC World): J1 multiplier for Intel/Cyrix, J2 multiplier for AMD DX4, J3 voltage (1-2 = 3.45 V, 2-3 = 3.30 V), no WB/WT jumper — [ardent-tool 486 interposers](https://ardent-tool.com/CPU/486_interposer.html)
- New-old-stock "PGA-DX4/2" interposers (3.3 V or 3.45 V by jumper) were offered on the cpu-world forum in 2020 at 30 euros each, 15 units (snippet only; this is the only interposer price found and it is six years old) — [cpu-world forum](https://www.cpu-world.com/forum/viewtopic.php?p=295010)
- Vogons posters say such adapters often appear on eBay and that some sellers' units measured 3.45 V regardless of what CPU they were advertised for (snippet only) — [Vogons](https://www.vogons.org/viewtopic.php?p=603826), [Vogons](https://www.vogons.org/viewtopic.php?p=306476)

General
- The Am5x86 physically fits Socket 1, Socket 2 or the original 168-pin 486 socket, but needs a replacement voltage regulator there because it runs at 3.45 V; several companies sold kits pairing it with a regulator and socket converter — [Wikipedia, Am5x86](https://en.wikipedia.org/wiki/Am5x86)

### Inferences
- The products that carry their own regulator and take 5 V from the socket's ordinary VCC pins (Kingston, Evergreen, PowerLeap, Gainbery, the generic PGA-DX4/2) are the ones that suit a plain 168-pin socket with no outer row. Nothing in the sources says any of them needs the Socket 2/3 outer ring. This is inferred from their being sold for 168-pin sockets and Socket 1 era machines, not from a schematic.
- The PowerStacker's "socket extender" for 168-pin sockets appears to be a spacer that drops the 169th key pin. On the Compaq board the practical question is whether the socket has the key-pin hole; if not, a PowerStacker without its extender will not seat.
- The QFP-on-carrier products (Kingston, Evergreen Am5x86, PowerLeap PL586-133) include the CPU, so the user's own PGA AMD-X5-133ADZ would go unused. Only bare interposers (Trinity 3.45 V converter, PGA-DX4/2, ACE, socketed PowerLeap PL586, Evergreen 586 Cyrix carrier) accept a loose PGA chip.
- The ACE interposer and Buffalo HAS-33T default to 3x, which would give 100 MHz on a 33 MHz bus until reworked.

### Gaps
- Improve Technologies Make-It 586: no source found in this session.
- Regulator part numbers and current ratings for every 1990s product: not found. Only "5 to 3 volt regulator" (Kingston) and "a couple of voltage regulators" (Vogons snippet) are documented.
- eBay or other prices for 2025-2026: none found. A web search returned no dated interposer listings; the only figure is 30 euros in 2020. Live sold-listing checks are needed.
- Kingston 168 vs 169 pins: Kingston says 168, cpushack says 169. Unresolved.
- The Trinity Works bare converter's specification could not be read (HTTP 403).

## Modern open-source designs

### Takeaway
Two scrapcomputing designs (486SocketBlaster, 486SandwichSocketBlaster) and JayesonLS's Interposer 486 3V are published; the scrapcomputing boards have CLKMUL and WB/WT headers and an external-power header, while the JayesonLS board is untested and takes 5 V from the Socket 2/3 outer ring or an external lead. None of the READMEs mentions the 168-pin socket explicitly, and no seller of assembled units was found.

### Cited Findings

scrapcomputing 486SocketBlaster
- Purpose: lets a 3 V 486 (DX4, Am5x86) run on a 5 V-only board; all CPU pins pass straight through except Vcc, which comes from a buck converter module on the board; GPL-2.0 — [486SocketBlaster README](https://github.com/scrapcomputing/486SocketBlaster)
- Regulator: an off-the-shelf "mini buck converter" module, 22x17 mm or 18x12 mm, typically MP1584 or MP2307 based, rated to about 3 A — [486SocketBlaster README](https://github.com/scrapcomputing/486SocketBlaster)
- ExtPwr header: can be used to monitor the CPU voltage or to feed the CPU from an external regulator; recommended for overclocking or higher-power CPUs — [486SocketBlaster README](https://github.com/scrapcomputing/486SocketBlaster)
- CLKMUL header (3-pin, CPU pin R17): 1-2 passes the motherboard's signal through, 2-3 ties the pin to ground; grounded gives 2x on a DX4 and 4x (133 MHz) on an Am5x86 — [486SocketBlaster README](https://github.com/scrapcomputing/486SocketBlaster)
- WB/WT header (3-pin, CPU pin B13): 1-2 passes the motherboard's signal through, 2-3 ties the pin to Vcc to enable write-back — [486SocketBlaster README](https://github.com/scrapcomputing/486SocketBlaster)
- BOM: 1 mini buck module; 5 x 40-pin SIP machined male pin strips (0.50 mm socket-side pin); 5 x 40-pin SIP female socket strips; 4 x 10 uF 1206 ceramic capacitors; 1 x 10 uF through-hole ceramic capacitor; 2 optional 3-pin headers and jumpers — [486SocketBlaster README](https://github.com/scrapcomputing/486SocketBlaster)
- Testing: "limited testing" with a DX4-100 and a cheap MP1584 module; without at least one 10 uF through-hole ceramic capacitor the ripple was too high and the system was unstable — [486SocketBlaster README](https://github.com/scrapcomputing/486SocketBlaster)
- Assembly: solder the innermost row first and spiral outward, alternating sides, checking joints and continuity before each new row hides the previous one; hole tolerances are tight and desoldering is very difficult — [486SocketBlaster README](https://github.com/scrapcomputing/486SocketBlaster)
- Revisions 0.1 to 0.5; rev 0.5 added the WB/WT header and corrected the CLKMUL silkscreen for the Am5x86. Gerbers are under Releases — [486SocketBlaster README](https://github.com/scrapcomputing/486SocketBlaster)
- The README carries a warning that improper assembly or settings can damage both motherboard and CPU, and it links a fork by LimeProgramming with an on-board regulator (4-layer branch) — [486SocketBlaster README](https://github.com/scrapcomputing/486SocketBlaster)

scrapcomputing 486SandwichSocketBlaster
- Two identical PCBs (top and bottom) joined by 2.54 mm pin headers; the top takes the CPU in a 168-pin female socket or female header strips, the bottom plugs into the motherboard on 0.50 mm machined pins — [486SandwichSocketBlaster README](https://github.com/scrapcomputing/486SandwichSocketBlaster)
- Regulator options: a soldered AP7176B linear regulator (MSOP-8EP) with two 10 uF and one 1 uF 1206 capacitors, or an 18x12 mm mini buck module (MP1584/MP2307 class, about 3 A); an EXTPWR header for monitoring or external supply — [486SandwichSocketBlaster README](https://github.com/scrapcomputing/486SandwichSocketBlaster)
- Headers: CLKMUL (R17; 2-3 grounds it, 4x on Am5x86), WB/WT (B13; 2-3 ties to Vcc), and a 2-pin STPCLK header to CPU pin G15 for the author's Throttle Blaster — [486SandwichSocketBlaster README](https://github.com/scrapcomputing/486SandwichSocketBlaster)
- Described by its author as "VERY experimental" and "unstable when used with some motherboards"; 3 commits, no revision history, no written test procedure — [486SandwichSocketBlaster README](https://github.com/scrapcomputing/486SandwichSocketBlaster)

JayesonLS AdatpterBoards, "Interposer 486 3V"
- Lets a 3 V 486 run on boards that only support 5 V CPUs; jumpers for CLKMUL, write-back vs write-through, and CPU voltage 3.3 V or 3.45 V — [AdatpterBoards README](https://github.com/JayesonLS/AdatpterBoards)
- 5 V is "supplied externally" or through the otherwise unused outer ring of pins on Socket 2 and Socket 3 — [AdatpterBoards README](https://github.com/JayesonLS/AdatpterBoards)
- Status "Untested"; "Assembling will be complicated - instructions to follow"; design files in the `Interposer_486_3v` directory; public domain unless stated — [AdatpterBoards README](https://github.com/JayesonLS/AdatpterBoards)

Other community projects (Vogons, snippet only)
- CalamityLime (GitHub LimeProgramming) forked 486SocketBlaster to integrate a regulator instead of the buck module, intending the voltage to be set to 3.3 or 3.45 V with resistors — [Vogons](https://www.vogons.org/viewtopic.php?p=1131583)
- Sphere478's "Socket 1/2/3 Voltage Interposer Tweaker" thread: an alpha design combining voltage interposer, multiplier, write-through/write-back and 487 mods, seeking prototype testers; one participant asked for 3.3, 3.45 and 3.6 V options — [Vogons](https://www.vogons.org/viewtopic.php?p=1078111), [Vogons](https://www.vogons.org/viewtopic.php?p=1093331)
- From the same body of threads: regulator availability "comes and goes", so such an interposer may need redesigning around whatever regulator is current; PGA-168 sockets are available from Mouser at a high price; builders advise test-fitting each PCB in the 168-pin socket before soldering anything; a 1.5 A regulator at 3.6 V was questioned as marginal for chips around 5 W — [Vogons](https://www.vogons.org/viewtopic.php?p=1109497), [Vogons](https://www.vogons.org/viewtopic.php?p=1231622), [Vogons](https://www.vogons.org/viewtopic.php?p=1245464)

### Inferences
- 486SocketBlaster and the Sandwich variant: the READMEs do not state where the regulator's 5 V input comes from. Since every non-Vcc pin passes straight through and the board is pitched at "5 V-only motherboards" with no mention of an outer pin ring, the input is most likely the motherboard socket's own VCC pins, which would make both usable in a plain 168-pin socket. This must be confirmed from the schematic/gerbers before ordering.
- JayesonLS Interposer 486 3V: in a plain 168-pin socket the outer-ring feed does not exist, so it would need the external 5 V lead (for example from a drive power connector or a board 5 V point). Flag: outer-ring option needs Socket 2/3.
- The buck-module variant avoids the linear regulator's heat (see thermal section) but adds switching ripple right at the CPU, which the author found needed extra ceramic capacitance to tame. The Sandwich board's AP7176B linear option avoids ripple at the cost of about 1.5 W of heat on a small MSOP part with no airflow path of its own.
- MP1584/MP2307 modules are adjustable by trimmer, so 3.45 V is a matter of setting the pot; a pot that can be turned to 5 V is itself a hazard, and replacing it with fixed resistors after setting would remove that failure mode.
- Assembly difficulty is high for all of them: 168 machined pins on each side at tight tolerance, with the hobbyist-reported difficulty of rework.

### Gaps
- LimeProgramming fork: the GitHub URL tried returned 404, so regulator part, voltage settings and status are unconfirmed.
- Adafruit blog post on 486SocketBlaster: not fetched.
- No evidence found of anyone selling assembled units of any of these (Tindie, eBay, PCBWay shared projects were not reachable or returned nothing). Absence here is weak evidence: the search was shallow.
- JayesonLS regulator part and BOM: not in the README; the KiCad files were not inspected.
- No report was found of any of these designs running an Am5x86 in a 168-pin, pre-Socket-1 board specifically; the documented test CPU is a DX4-100.

## VCC and VSS pins on the 168-pin PGA 486 pinout, and the CLKMUL and WB/WT# pins

### Takeaway
An AMD datasheet for a 3 V 168-pin PGA 486 gives 23 VCC pins and 28 VSS pins at the positions listed below; WB/WT# is B13 and the CLKMUL position is R17. J1, which is a 24th VCC pin on Intel 5 V parts by this researcher's recollection, is listed as "INC" (internal no connect) on the AMD 3 V part.

### Cited Findings
- VCC pins (23): B7, B9, B11, C4, C5, E2, E16, G2, G16, H16, K2, K16, L16, M2, M16, P16, R3, R6, R8, R9, R10, R11, R14 — [AMD Am486DE2 datasheet, pub. 20037 rev A, April 1996, p. 8](https://dosdays.co.uk/media/amd/486_5x86/20037A.pdf)
- VSS pins (28): A7, A9, A11, B3, B4, B5, E1, E17, G1, G17, H1, H17, K1, K17, L1, L17, M1, M17, P17, Q2, R4, S6, S8, S9, S10, S11, S12, S14 — [AMD Am486DE2 datasheet, p. 8](https://dosdays.co.uk/media/amd/486_5x86/20037A.pdf)
- INC (internal no connect) pins on that part: A13, C13, J1, R17 — [AMD Am486DE2 datasheet, p. 8](https://dosdays.co.uk/media/amd/486_5x86/20037A.pdf)
- WB/WT# is B13; VOLDET is S4 and is tied internally to VSS; UP# is C11; STPCLK# is G15; CLK is C3 — [AMD Am486DE2 datasheet, p. 8](https://dosdays.co.uk/media/amd/486_5x86/20037A.pdf)
- "23 VCC pins and 28 VSS pins feed the microprocessor in the 168-pin PGA package"; all VCC pins must connect to a VCC plane and all VSS pins to a common ground plane — [AMD Am486DE2 datasheet, p. 39](https://dosdays.co.uk/media/amd/486_5x86/20037A.pdf)
- The AMD part needs only 3.3 V and does not require a 5 V "VCC5" input; that pin is INC "for socket compatibility" — [AMD Am486DE2 datasheet, p. 39](https://dosdays.co.uk/media/amd/486_5x86/20037A.pdf)
- That part's operating range is VCC 3.3 V +/- 0.3 V with an absolute maximum supply of 4.6 V; inputs tolerate up to VCC + 2.6 V — [AMD Am486DE2 datasheet, p. 40](https://dosdays.co.uk/media/amd/486_5x86/20037A.pdf)
- On the Am5x86, CLKMUL is CPU pin R17: tied to ground it selects 4x — [486SocketBlaster README](https://github.com/scrapcomputing/486SocketBlaster); the ACE interposer's 4x rework likewise moves R17 from Vcc to Vss — [ardent-tool 486 interposers](https://ardent-tool.com/CPU/486_interposer.html)
- On the Am5x86, WB/WT# is pin B13, an input that must be tied to Vcc for write-back L1 cache mode (snippet only; page timed out) — [J. Steunebrink, AMD 5x86-133 upgrade info](http://web.inter.nl.net/hcc/J.Steunebrink/amd5x86.htm)
- An IBM 168-pin PGA pin table also places VCC on B7, B9, B11, C4, C5, E2, E16 (snippet only; partial corroboration) — [IBM application note 40046](https://datasheets.chipdb.org/IBM/x86/5x86/40046.PDF)
- The Am5x86-P75 in PGA-168 runs at 3.45 V with a 4x multiplier; Wikipedia states the chip "accepts a 2x setting from the motherboard" to select 4x — [Wikipedia, Am5x86](https://en.wikipedia.org/wiki/Am5x86)

### Inferences
- The pin list above is from the Am486DE2, a sibling 3 V Enhanced Am486 part in the same 168-pin package, not from the Am5x86 datasheet. The Am5x86 uses the same footprint with R17 as CLKMUL instead of INC; the VCC/VSS positions are expected to be identical but this was not confirmed against AMD publication 19751.
- Pin R17 and pin B13 are no-connects or differently used on a 1991 486DX board. If the Compaq board leaves R17 floating or pulls it high, an Am5x86 would run 3x (100 MHz at 33 MHz bus); an interposer jumper grounding R17 is what gives 4x. If the board leaves B13 floating, the cache stays write-through, which is the safe mode on a board whose chipset and BIOS know nothing about write-back.
- Pin J1 deserves a specific check: if the motherboard drives it with 5 V (as a VCC pin) and the interposer passes it straight through, the AMD documentation says the pin is internally unconnected, so it should be harmless, but an interposer that ties J1 into its regulated plane would back-feed 5 V. Measure J1 on the interposer's CPU side.
- Continuity checks that follow from the list: every VSS pin should be continuous top to bottom through the interposer; every VCC pin on the CPU side should be common with the regulator output and NOT continuous with the same-numbered pin on the motherboard side (those are the regulator input).

### Gaps
- Intel i486DX datasheet pin table: not retrieved (chipdb returned HTTP 403). Whether J1 is VCC on the original Intel 5 V part is from recollection, not a source.
- Am5x86 datasheet (AMD 19751): not retrieved. CLKMUL's internal pull-up/pull-down and exact truth table are therefore not confirmed from AMD; the 4x-when-grounded behaviour rests on the SocketBlaster README and ardent-tool.
- Which of these pins the Compaq 486c board actually connects (R17, B13, J1, A13, C13) is unknown and needs measuring on the board.

## Mechanical concerns: stack height, LIF vs ZIF, pin retention

### Takeaway
Documented figures are sparse: Kingston's complete module stood 7/8 inch taller than a bare 486, and builders report very tight pin fits on the open-source boards. Stack height for the modern interposers is not published and must be measured.

### Cited Findings
- Kingston TurboChip: same footprint as the 486, 7/8 inch taller because of the fan — [Kingston product page, 1997](https://data.phys.ucalgary.ca/sort_by_project/other/poca/eu9363/003/NETSCAPE/CACHE/M0PKRH20.HTM)
- AMD ceramic 168-pin PGA: body 1.735-1.765 inch square, pin length 0.110-0.140 inch, pin diameter 0.017-0.020 inch, package thickness dimension 0.140-0.180 inch — [AMD Am486DE2 datasheet, p. 50](https://dosdays.co.uk/media/amd/486_5x86/20037A.pdf)
- AMD's reference heat sink is 0.350 inch high and 1.53 inch wide — [AMD Am486DE2 datasheet, p. 49](https://dosdays.co.uk/media/amd/486_5x86/20037A.pdf)
- 486SocketBlaster uses 0.50 mm machined pins into the motherboard socket; the README stresses that the correct pin diameter is essential and the fit is tight — [486SocketBlaster README](https://github.com/scrapcomputing/486SocketBlaster)
- The Sandwich variant stacks two PCBs joined by 2.54 mm headers and warns the fit into the motherboard socket is very tight — [486SandwichSocketBlaster README](https://github.com/scrapcomputing/486SandwichSocketBlaster)
- The JC World module has a component inside the socket plug area that prevents it seating in certain ZIF and LIF sockets — [ardent-tool 486 interposers](https://ardent-tool.com/CPU/486_interposer.html)
- Trinity and Kingston both supplied socket extenders for some ZIF sockets, including ones with an overhead locking bar — [PowerStacker install guide](https://ardent-tool.com/CPU/PowerStacker/5x86/5x86install.html), [Kingston product page, 1997](https://data.phys.ucalgary.ca/sort_by_project/other/poca/eu9363/003/NETSCAPE/CACHE/M0PKRH20.HTM)
- With a 168-pin extender, the missing key pin means the module can be inserted rotated; pin 1 must be matched by eye — [PowerStacker install guide](https://ardent-tool.com/CPU/PowerStacker/5x86/5x86install.html)
- Wrong orientation or seating one row off can destroy a CPU — [ardent-tool 486 interposers](https://ardent-tool.com/CPU/486_interposer.html)

### Inferences
- Kingston's 7/8 inch (about 22 mm) is the only published total-added-height figure and covers carrier, QFP chip and fan. A home-built single-board interposer adds roughly one PCB plus one socket layer under the PGA chip; the Sandwich design adds two PCBs and a header pair and will be the tallest. In a portable chassis such as the 486c, clearance above the processor board is the deciding constraint and must be measured before choosing between a low-profile heatsink and a fan.
- 0.50 mm machined pins are at the top of the AMD PGA pin-diameter range (0.017-0.020 inch is 0.43-0.51 mm), so an interposer will be at least as stiff to insert as a CPU. In a LIF socket, inserting and extracting a 168-pin interposer repeatedly risks the socket and the board; fit it once and do CPU swaps at the interposer's own socket.
- A fan on top of a stacked assembly in a LIF socket has only pin friction holding it; in a portable that is carried, some retention (or a heatsink without a heavy fan) is worth considering.

### Gaps
- Stack heights of the SocketBlaster, Sandwich and JayesonLS boards: not stated anywhere found.
- Whether the Compaq 486c processor board socket is LIF or ZIF, whether it has the 169th key hole, and the clearance above it: not researched here (outside this note's sources).

## Thermal: linear regulator dissipation and CPU cooling at 133 and 160 MHz

### Takeaway
A linear regulator dropping 5 V to 3.45 V dissipates about 1.55 W per ampere, so roughly 1.4-1.6 W at the Am5x86's approximately 0.93-1 A, and it needs its own heat path. AMD's PGA thermal tables indicate a heat sink is needed and a heat sink plus fan is comfortable; no AMD figure for 160 MHz was found.

### Cited Findings
- AMD's Am5x86 datasheet calculates maximum power from a maximum ICC of 931 mA at 3.3 V (snippet only, from the SQFP thermal section) — [Am5x86 datasheet mirror](https://datasheetspdf.com/pdf/940053/AMD/Am5X86/1)
- The same snippet gives a maximum ambient of 46.6 C at 133 MHz for the SQFP package at an 85 C case limit (snippet only; SQFP, not PGA) — [Am5x86 datasheet mirror](https://datasheetspdf.com/pdf/940053/AMD/Am5X86/1)
- Thermal resistance of AMD's 168-pin ceramic PGA (junction-to-ambient, C/W, still air / 200 ft/min): no heat sink 16.5 / 14.0; with the 0.350 inch heat sink 12.0 / 7.0; heat sink and fan 5.0 / 4.6. Junction-to-case 1.5 (bare) or 2.0 (with sink) — [AMD Am486DE2 datasheet, Table 15, p. 49](https://dosdays.co.uk/media/amd/486_5x86/20037A.pdf)
- AMD's relation: TCASE = TA + P x (thetaJA - thetaJC); operating range TCASE 0 to 85 C for that part — [AMD Am486DE2 datasheet, pp. 40, 48](https://dosdays.co.uk/media/amd/486_5x86/20037A.pdf)
- The Am5x86 is commonly overclocked to 160 MHz (40 MHz bus x 4), and the later ADY, ADZ and BGC models were rated for higher temperatures and are more tolerant of overclocking — [Wikipedia, Am5x86](https://en.wikipedia.org/wiki/Am5x86)
- Kingston's module "usually" reaches 160 MHz — [cpushack upgrade processors](https://www.cpushack.com/UpgradeProcessors.html)
- The Gainbery notebook 5x86 module is quoted at 1.5 A at 3.45 V (a Cyrix 5x86, for scale) — [cpushack upgrade processors](https://www.cpushack.com/UpgradeProcessors.html)
- A Vogons poster considered a 1.5 A regulator marginal for chips around 5 W (snippet only) — [Vogons](https://www.vogons.org/viewtopic.php?p=1245464)

### Inferences
- Linear regulator heat = (5.0 - 3.45) V x I. At 0.931 A: 1.44 W. At 1.0 A: 1.55 W. If the 5 V rail sits at 5.25 V: 1.8 W at 1 A. On a TO-220 or DPAK with no heat sink in still air this runs hot; on an MSOP part such as the AP7176B it depends entirely on PCB copper. The 5 V rail's total load rises slightly compared with the buck option, since a linear regulator draws the full CPU current from 5 V (about 4.7-5 W from the rail versus about 3.2-3.5 W delivered).
- CPU power at 133 MHz is about 3.45 V x 0.93 A = 3.2 W maximum (using the 931 mA figure, which AMD states at 3.3 V; at 3.45 V the current will be a few percent higher).
- Applying AMD's PGA table to about 3.2 W: bare package in still air, case rise = 3.2 x (16.5 - 1.5) = 48 C above ambient, which exceeds 85 C once ambient inside the case passes about 37 C; passive heat sink in still air, 3.2 x (12.0 - 2.0) = 32 C rise; heat sink plus fan, 3.2 x (5.0 - 2.0) = about 10 C rise. In an enclosed portable with little airflow, a heat sink is the minimum and a fan is the safe choice at 133 MHz.
- At 160 MHz, scaling current linearly with frequency gives about 1.12 A and 3.9 W in the CPU, and about 1.7 W in a linear regulator. Heat sink and fan should be treated as required. 160 MHz also needs a 40 MHz bus clock, which a 1991 board with a fixed 33 MHz oscillator will not provide without changing the oscillator; it is not a jumper setting on the interposer.
- The buck-module option moves almost all of the 1.5 W regulator loss off the interposer, which matters under a heat sink in a closed chassis.

### Gaps
- Am5x86 PGA-specific ICC at 133 MHz at 3.45 V, and any 150/160 MHz figure: not confirmed (datasheet 19751 not retrieved). The 931 mA figure is from a search snippet.
- Exact TCASE ratings by suffix (ADW vs ADZ): not found in a fetched source. Wikipedia says only that ADZ was rated for higher temperature.
- The thermal resistance table is for the Am486DE2 in the same ceramic PGA; applying it to the Am5x86 PGA is an inference.

## Recommended test procedure before fitting the chip

### Takeaway
No source found gives a written bench-test procedure for these interposers; the steps below are assembled from the datasheet pin list and the builders' warnings, and are this researcher's inference rather than a cited procedure.

### Cited Findings
- 486SocketBlaster's ExtPwr header exists to monitor the CPU voltage — [486SocketBlaster README](https://github.com/scrapcomputing/486SocketBlaster)
- Builders are told to check joints and continuity row by row during assembly, because later rows hide earlier ones — [486SocketBlaster README](https://github.com/scrapcomputing/486SocketBlaster)
- Ripple from a cheap MP1584 module made a DX4 system unstable until a 10 uF through-hole ceramic capacitor was added — [486SocketBlaster README](https://github.com/scrapcomputing/486SocketBlaster)
- Some second-hand interposers measured 3.45 V regardless of how they were advertised, i.e. the output should be measured, not assumed (snippet only) — [Vogons](https://www.vogons.org/viewtopic.php?p=306476)
- The 3 V AMD part's absolute maximum supply voltage is 4.6 V, so 5 V on a CPU-side VCC pin is over the absolute maximum — [AMD Am486DE2 datasheet, p. 40](https://dosdays.co.uk/media/amd/486_5x86/20037A.pdf)
- VCC and VSS pin positions for probing are in the pinout section above — [AMD Am486DE2 datasheet, p. 8](https://dosdays.co.uk/media/amd/486_5x86/20037A.pdf)
- Wrong orientation or one-row-off seating can destroy a CPU — [ardent-tool 486 interposers](https://ardent-tool.com/CPU/486_interposer.html)

### Inferences
Suggested sequence (inferred):

1. Unpowered continuity, interposer on the bench.
   - Each of the 28 VSS pins: continuous from motherboard-side pin to CPU-side socket.
   - Each of the 23 CPU-side VCC positions: all common with each other and with the regulator output; none continuous with its own motherboard-side pin. Any VCC pin that reads as a straight-through is a 5 V pass-through fault.
   - No short between the regulated plane and VSS, and none between the 5 V input and VSS.
   - J1, A13, C13 on the CPU side: confirm they are not tied to the regulated plane or the 5 V input unexpectedly.
   - Spot-check a sample of signal pins (and all four corners) for straight-through continuity and no adjacent-pin shorts.
   - R17: with the CLKMUL jumper in the "4x" position it should read 0 ohms to VSS. B13: note whether the jumper passes it through or ties it to the regulated Vcc; for a 1991 board, pass-through (write-through cache) is the conservative setting.
2. Bench power, no CPU, off the motherboard. Feed 5.0 V from a current-limited supply into a motherboard-side VCC pin and VSS (or the external-power input). Measure no-load output at several CPU-side VCC positions on different sides of the socket. Target 3.45 V; the Am5x86's stated tolerance was not confirmed here, so aim to be within a few percent. For a trimmer-set buck module, set it now and consider fixing the trimmer.
3. Load test. Put a resistor across the regulated output: 3.3 ohm (10 W rated) draws about 1.05 A at 3.45 V and dissipates about 3.6 W. Run for several minutes. Check that the voltage holds, check regulator temperature, and if a scope is available look at ripple on a buck design. Vary the input between about 4.75 and 5.25 V and confirm the output does not move.
4. Step-load and power-up behaviour. Switch the 5 V input on and off with the load attached and without it, watching for overshoot above 3.6 V on the output; a regulator that overshoots at power-up is the failure a no-load DC reading will not show.
5. In the machine, still without the CPU. Seat the interposer, power the computer, and measure the CPU-side VCC positions again against a VSS pin. This confirms the board really supplies 5 V on the pins the interposer draws from and that nothing on the board back-feeds 5 V into a CPU-side pin. Also measure J1, R17 and B13 on the CPU side with the board powered.
6. Only then fit the CPU, checking pin 1 orientation against the socket and the interposer, with heat sink (and fan) attached before first power-up. Measure the regulated voltage once more under real load through the ExtPwr/monitor header.

### Gaps
- No vendor or project document with an official verification procedure was found; all of the steps above are inferred.
- The Am5x86's guaranteed VCC range (and hence the pass/fail window for the measurement) was not confirmed from AMD publication 19751.
- Whether the machine will POST with no CPU fitted far enough to keep the 5 V rail up for step 5 was not researched; a PC power supply normally holds 5 V regardless, but the 486c's supply behaviour is unknown.
