# Brave, Equip and Episode 2 playtest fixes

| Photo | Change |
| --- | --- |
| 1, Brave point assignment | Redraws Normal, Special and Accessory as white alpha masks in both resident atlases. Translates the editing and bulk-edit footer controls. |
| 2, Brave character list | Translates “Atk Order” and shortens the shared display name “Mercenary's Strength” to “Merc Might.” The move keeps the same ID and stats. |
| 3, Equip | Translates the automatic Chain Action prompt, both toggle choices, and the all-character control and confirmation. |
| 4, Member | Translates the formation review heading, side and row swaps, member replacement, unit count and series formation control. |
| 5, Result reward | The photo reads “Knowledge 33.” The current typed menu entry and fixed notification prefix both contain “Knowledge.” The specific Result renderer that produced the photo remains unverified, so this build does not claim a change to that screen. |
| 6, Field device | Translates Alert and its On and Off choices. |
| 7, Serish | Completes “Soon royal family” on screen in both protagonist routes. The original speaker, bubble position and tail track are preserved. |
| 8, Party notice | Displays “Amelia and Zelgadis joined!” in the single native notice row. |

The selected tab renderer needs white source pixels with alpha coverage. The old English atlas instead included an opaque dark outline around every glyph. This produced a dense dark shape when the game tinted the selected tab. The repair draws the tab text at 4× before reducing it to the native cell size and quantizing alpha to the original white palette entries. Texture dimensions, resource layout and UVs are preserved. Selected and inactive composites are available in `work/ui/menu/0.1.64/`.

The move name's measured advance falls from 137 PSP pixels to under 78 pixels. That gives it room within the estimated space to the left of the end of the reported label. The exact position on the Brave screen needs a matching save for gameplay verification.

Accuracy and editorial review confirmed Serish identifies herself and claims rightful succession to the Soon royal family. Her English text had kept fullwidth alignment padding from the Japanese resource. The revision removes that padding and reflows the entire declaration into two lines, with a maximum measured advance of 177 pixels. The geometry guard accepts both variants even in their original white interiors. Final proofreading checked the full name, the dynasty name, the sentence boundaries and the unchanged controls.

The executable reuses storage owned by the translated menu strings and uses the existing notice remap allocation for the new party banner. It adds two data-pointer relocations. Loaded segment sizes, code instructions, the original relocations and the source field event remain the same. Three load-address checks audit all changed pointers and bytes outside the selected changes. The native relocation addition and actual menu drawing still need physical PSP testing.

The completed image passed a fresh boot in PPSSPP 1.20.4 and displayed v0.1.64 above the project credit. Native fixtures passed 21 menu lookups, 54 notice cases and four Serish layout cases. The final corpus guard reports 29,722 modeled fits, 89 retained maximum-name risks and 125 unsupported references. The exact Brave, Equip, Member, field device and Result screens have not been replayed with a matching save. The packaged ISO SHA-256 is `e21779587e2af8dae1419733567a43a141051c52b93c263749ec9c988ea51d25`.

Prepare with `tools/prepare_playtest_064.py --write`, build with `tools/build_playtest_064.ps1 -Write`, and verify with `tools/verify_playtest_064.py`. The local build uses the v0.1.63 archive and executable. The v0.1.63 ISO can be restored by applying the local rollback archive in `work/output/0.1.63-local-patch/` to the exact published v0.1.62 ISO.
