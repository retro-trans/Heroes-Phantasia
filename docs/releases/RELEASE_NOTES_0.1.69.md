English fan translation of **Heroes Phantasia** for PSP (**ULJS-00456**).

### Changes since v0.1.64

- Restores visible **Yes** and **No** choices in Shop purchase and sale dialogs. Translates the Shop's Voice category, transaction prompts, and character names in all 617 Voice Data entries.
- Translates additional Member and formation controls, including **Select Position**, **Change Character**, **Expand Unit**, and **Collapse Unit**, along with the unit-disband warnings.
- Localizes 148 field notices across both routes, including all 30 episode banners, party changes, destination unlocks, and quest notices.
- Adds timed English subtitles for 86 voiced battle skill cues. The game loads the subtitle data when it first needs it in battle.
- Fixes cut-off and misplaced dialogue, including Ryudock's explanation of the dimensional rifts, and refines the Brave, Equip, and Spirit menus.

### Apply

In Retro Trans Tools, open **Automatic**, refresh the catalog, select your ISO, and choose **0.1.69** or **Latest**. Published versions 0.1.45, 0.1.50, 0.1.61, and 0.1.62 can upgrade through the catalog. [Retro Trans Tools](https://github.com/retro-trans/retro-trans-tools/releases/latest)

| Source image | Manual patch |
| --- | --- |
| Original Japanese ISO | `Heroes-Phantasia-English-0.1.69.xdelta` |
| Published English v0.1.64 ISO | `Heroes-Phantasia-English-0.1.64-to-0.1.69.xdelta` |

Both patches reproduce the same **2,905,112,576-byte** ISO with SHA-256 `870f0919d92ece4224d1e6bfda7ab4b844ab7024054e6a284385dbe0cb3c861a`. The manifest lists the accepted input hashes. Supply your own disc image. Boot the patched ISO fresh and load a normal in-game save so the emulator loads the updated text and code.

### Testing

The final ISO booted and loaded an in-game save in PPSSPP 1.20.4. The native confirmation widget rendered both Shop choices, and all 14 new Member strings matched in game memory. Earlier local builds verified the HQ elevator notice through gameplay and sampled battle subtitles during the second Asuka fight. Full playthroughs, a complete Shop transaction, and physical PSP playback are still pending.

**pow** leads the project. **rikineko** tests the patch. OpenAI Codex assists with translation and implementation. [Changelog](https://github.com/retro-trans/Heroes-Phantasia/blob/main/CHANGELOG.md) · [Issues](https://github.com/retro-trans/Heroes-Phantasia/issues) · [Retro Trans community](https://discord.gg/nZBZfTDfCP)
