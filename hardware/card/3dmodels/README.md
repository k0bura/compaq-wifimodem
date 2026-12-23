# 3D models of the card's parts

`../gen_3d.py` puts these on the board to draw the card with its parts on
it. They are other people's work and are not under this repository's
licence. Each keeps its own:

| Files | From | Licence |
|-------|------|---------|
| `*.3dshapes/*.step`, all but `espressif.3dshapes` | KiCad's library of 3D models, [kicad-packages3D](https://gitlab.com/kicad/libraries/kicad-packages3D), tag 10.0.0, unchanged | [CC-BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/legalcode) with [the KiCad libraries' exception](https://www.kicad.org/libraries/license/) |
| `espressif.3dshapes/ESP32-WROOM-32UE.wrl` | Espressif's [KiCad library](https://github.com/espressif/kicad-libraries), unpacked from the gzip file it comes as and otherwise unchanged | CC-BY-SA 4.0 with the exception in that library's `LICENSE.md` |
| `makers/132136RP.stp` | Amphenol RF's model of its 132136RP jack, from the part's page on amphenolrf.com (downloaded 2026-12-23), unchanged | Amphenol RF's; no licence came with the file |
| `makers/54020-44030LF.stp` | Amphenol FCI's model of its 54020-44030LF socket (downloaded 2026-12-23), unchanged | Amphenol's; no licence came with the file |

`gen_3d.py --fetch` downloads the first two kinds again if they are
missing. The two in `makers/` come from pages that refuse a script, so
they have to be downloaded by hand.
