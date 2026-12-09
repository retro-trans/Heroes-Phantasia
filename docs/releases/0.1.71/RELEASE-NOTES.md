The **Heroes Phantasia** English fan translation for PSP (**ULJS-00456**) updates Shop detail cards and the presentation of battle skill subtitles.

### Apply

In Retro Trans Tools, open **Automatic**, select **Refresh catalog**, and browse to your ISO. Select **Heroes Phantasia**, English edition, then choose **Latest** or **0.1.71** and save a new ISO. The catalog also offers upgrade paths for published versions 0.1.64, 0.1.62, 0.1.61, 0.1.50, and 0.1.45. [Retro Trans Tools](https://github.com/retro-trans/retro-trans-tools/releases/latest)

To patch manually, apply the matching xdelta with xdelta3 or DeltaPatcher. The accepted source sizes and SHA-256 hashes are in `BUILD-MANIFEST.json`. Check patch downloads against `SHA256SUMS.txt`.

| Platform | Edition or DLC | Required input | Patch |
| --- | --- | --- | --- |
| PSP | Japanese retail disc ULJS-00456 | Original Japanese ISO | `Heroes-Phantasia-English-0.1.71.xdelta` |
| PSP | English fan translation | Exact published v0.1.69 ISO | `Heroes-Phantasia-English-0.1.69-to-0.1.71.xdelta` |

```text
xdelta3 -d -s "Heroes Phantasia (Japan).iso" Heroes-Phantasia-English-0.1.71.xdelta "Heroes Phantasia English 0.1.71.iso"
```

Both patches produce a **2,908,162,048-byte** ISO with SHA-256 `29f9a3c6dbe8cb69df1b67b42a5c76e1b4714aa8198044f0fb830218a5bfa227`. Boot the patched ISO fresh and load a normal in-game save so PPSSPP loads the updated assets and code.

### What changed since v0.1.69

- Fixed clipped text and aligned the rows on Shop Spirit cards. The duration now appears beside **Turns** in English.
- Smoothed stat, **Assist Effect**, and **Owned** labels on Shop Accessory cards.
- Moved battle skill subtitles lower and removed their background panel. The white text has a dark outline for contrast.

### Validation and testing status

Both patch routes were applied and checked against the v0.1.71 ISO. Automatic recognition, route selection, and patch application were tested using Retro Trans Tools v0.5.28 on Windows. The current PSP build cold-booted and loaded an in-game save in PPSSPP 1.20.4. A fixture using the game's Shop renderer verified Jellyfish Head and Critical Bond. End-to-end Shop playtesting, Steam Deck checks, and physical PSP playtesting remain pending.

### Translation and acknowledgements

**pow** leads the project. **rikineko** tests the patch. OpenAI Codex assists with translation and implementation. Draft translations were reviewed using scene context and the project's glossary. The project uses Roboto Condensed and Retro Trans Tools. Translation text and project tools are MIT-licensed. Supply your own Japanese disc image. [Project and license](https://github.com/retro-trans/Heroes-Phantasia)

Share feedback, playtest results, or screenshots with the Retro Trans community or in GitHub Issues. [Retro Trans community](https://discord.gg/nZBZfTDfCP) · [GitHub Issues](https://github.com/retro-trans/Heroes-Phantasia/issues)
