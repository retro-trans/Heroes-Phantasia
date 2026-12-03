English fan translation of **Heroes Phantasia** for PSP (**ULJS-00456**).

### Changes since v0.1.62

* Repairs the selected Normal, Special and Accessory tab labels and shortens Genie's move name to **Merc Might** so it has more room in Brave.
* Translates the reported Brave, Equip, Member and field device controls, including the automatic Chain Action options.
* Reflows both protagonist routes for Mitch's dialogue, the spear recollection and Serish's introduction. Serish's line now includes **“Soon royal family”** in full.
* Fits the battle revival tutorial within four lines and preserves the half-HP threshold and two invincible turns of Hero Mode.
* Translates the Episode 2 banner and the party notices for Louie's group and for Amelia and Zelgadis.

### Apply

Open **Automatic** in Retro Trans Tools, refresh the catalog, select your ISO, and choose **0.1.64** or **Latest**. Published v0.1.45, v0.1.50, and v0.1.61 images can use the existing intermediate upgrade routes. [Retro Trans Tools](https://github.com/retro-trans/retro-trans-tools/releases/latest)

| Source image | Manual patch |
| --- | --- |
| Original Japanese ISO | `Heroes-Phantasia-English-0.1.64.xdelta` |
| Published English v0.1.62 ISO | `Heroes-Phantasia-English-0.1.62-to-0.1.64.xdelta` |

**Boot the patched ISO fresh and load a normal in-game save.** Older emulator save states can restore the earlier text and code.

The original ISO is **1,415,020,544 bytes** with SHA-256 `2c3583f377cdaa9132d349a0039d7f6ffe21cac093476c7746705e8af2b03b40`. The published v0.1.62 ISO is **2,869,413,888 bytes** with SHA-256 `b5f8fc65732f4e419d3e1413f8638139ecfccb46eeba665e97d32a9ebc034f42`.

Both patches reproduce the same v0.1.64 image of **2,873,188,352 bytes** with SHA-256 `e21779587e2af8dae1419733567a43a141051c52b93c263749ec9c988ea51d25`. The release includes patches and verification metadata. Supply your own disc image.

### Testing and known issues

The ISO booted in PPSSPP 1.20.4. The v0.1.64 checks covered 21 native menu lookups, 54 notice cases, and four Serish geometry cases. The earlier v0.1.63 checks covered 12 HQ geometry cases. These checks exercised the installed game routines and assets. Full scene playthroughs and physical PSP tests are still pending.

The photographed **Knowledge 33** label on the battle Result screen remains unresolved. English is present in the available Knowledge text tables, but the specific Result display has yet to be reproduced with a matching save.

This remains a work-in-progress translation produced with large language models and reviewed using scene context and a researched glossary. **pow** leads the project, **rikineko** tests the patch, and OpenAI Codex assists with translation and implementation. [Changelog](https://github.com/retro-trans/Heroes-Phantasia/blob/main/CHANGELOG.md) · [Issues](https://github.com/retro-trans/Heroes-Phantasia/issues) · [Retro Trans community](https://discord.gg/nZBZfTDfCP)
