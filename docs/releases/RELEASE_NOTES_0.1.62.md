English fan translation of **Heroes Phantasia** for PSP (**ULJS-00456**).

### What changed

* Fixes the crash after the second Asuka Tachibana fight, portal movie and World of Adloaz introduction. The English Party Menu unlock notice now fits the single row allocated by the game.
* Repairs the same potential crash in the Giroro, Tamama and Hei joining notice.
* Adds mandatory build checks that preserve the native row allocation for all 14 translated notice replacements, covering 17 event occurrences.
* Updates the title stamp to **0.1.62** above `github.com/retro-trans`.

Retains the translations, Brave/Equip menu labels, dialogue fixes, translated prologue and variable-width font from v0.1.61. The Brave screen's installed labels and move names have been checked in the files; that exact screen has not yet been verified in gameplay.

### Apply

Use [Retro Trans Tools](https://github.com/retro-trans/retro-trans-tools/releases/latest), refresh the catalog, select your ISO in **Automatic**, and choose **0.1.62** or **Latest**. The app selects the matching patch and verifies the output. Published v0.1.50 and v0.1.45 images can upgrade through their existing intermediate routes.

For manual xdelta patching:

| Your source image | Patch |
| --- | --- |
| Original Japanese ISO | `Heroes-Phantasia-English-0.1.62.xdelta` |
| Published English v0.1.61 ISO | `Heroes-Phantasia-English-0.1.61-to-0.1.62.xdelta` |

Both patches produce the same image. The upgrade requires the exact published v0.1.61 ISO.

**Boot the updated ISO fresh and load an ordinary in-game save. Old emulator save states retain the faulty executable data, even when the new ISO is selected.**

Original Japanese ISO: **1,415,020,544 bytes**, SHA-256 `2c3583f377cdaa9132d349a0039d7f6ffe21cac093476c7746705e8af2b03b40`.

Published v0.1.61 upgrade source: **2,868,887,552 bytes**, SHA-256 `154eba01e36a83d9dac00ae8f5d93d8473e7c5310a398b7942a83c68f2fc5674`.

Release output: **2,869,413,888 bytes**, SHA-256 `b5f8fc65732f4e419d3e1413f8638139ecfccb46eeba665e97d32a9ebc034f42`.

`BUILD-MANIFEST.json` identifies all inputs and outputs. `VALIDATION.json` records complete patch round trips; `SHA256SUMS.txt` covers the downloads. No complete game images are included.

### Verification and remaining limits

The supplied save state reproduced the crash in PPSSPP 1.20.4. With the two corrected notice payloads installed in test memory, the unlock banner displayed and the game continued into the forest dialogue. Both diagnostic runs shortened the second fight by reducing the enemy's current HP in test memory only; release combat data is unchanged. A separate fresh boot of the finished ISO confirmed the title version and both corrected notice payloads.

Four regression tests, the complete notice allocation audit, the inherited dialogue layout guard and nested ISO asset checks pass. The later joining event has not been played through naturally. This is not full-game or physical PSP validation. The inherited 91 name-layout risks and 127 unsupported dialogue layouts remain under review.

This remains a work-in-progress machine translation, produced with large language models and reviewed and edited using scene context and a glossary. Further proofreading and gameplay testing are welcome.

### Project

* Project lead and testing: [binhlt0402](https://github.com/binhlt0402)
* Translation and implementation assistance: OpenAI Codex
* Patching and packaging: [Retro Trans Tools](https://github.com/retro-trans/retro-trans-tools)

See the [changelog](https://github.com/retro-trans/Heroes-Phantasia/blob/main/CHANGELOG.md) and [source repository](https://github.com/retro-trans/Heroes-Phantasia). GitHub source archives contain translation sources and tools, not a complete clean-checkout ISO rebuild. Report problems in [Issues](https://github.com/retro-trans/Heroes-Phantasia/issues) or [Discord](https://discord.gg/nZBZfTDfCP).
