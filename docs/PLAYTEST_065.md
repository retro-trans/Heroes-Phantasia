# Brave, Equip, Spirit and Serish playtest fixes

| Photo | Local v0.1.65 change |
| --- | --- |
| 1, Serish's field dialogue | Keeps the custom protagonist name and two pages. A wider tailless bubble fits “Please take / great care…” and the name at its 17-character limit. |
| 2, Brave | Redraws the visible stat, radar, row and tab labels with antialiased strokes and softer shadows in both resident atlases. The tab cells retain their white alpha masks. |
| 3, Equip | Translates the D-pad display caption as “View.” Shares the new stat and tab lettering. |
| 4, Spirit | Uses the white palette for all 62 descriptions. Wraps the reported Robbers' Killer description and preserves its Attack increase, enemy Accuracy decrease and five-turn duration. |
| 5, Shinobu | Uses “Hideo [surname], / didn't you?” and removes the displayed hash. Applies the English ordering and punctuation to both protagonists and preserves the saved surname and voiced page boundaries. |

The Brave and Equip artwork stays in the original 16-pixel-high bitmap cells. Supersampling and fractional palette coverage give the letters smoother edges. The same texture dimensions, UVs, palette, outlines of the selected tabs and graphic positions carry over. The original and revised bitmap crops are in `work/ui/menu/0.1.65/`.

Serish's field farewell shares its horizontal measurement across both pages. The old template could not accommodate even the ordinary English farewell. The widest name and ellipsis require 260 native pixels. A reserved tailless template now covers that width and stays inside a 480×272 viewport at all four authored position keys. An audit of 30,145 existing indexed references found no prior owner of that template. The story line about her acquaintance with Hideo keeps its original portrait and tail tracks.

The dialogue accuracy pass compared the three changed records with the Japanese source and adjacent story dialogue. Serish briefly addresses the protagonist before urging caution. The protagonist recognizes that Serish knew their father and asks for confirmation. The editorial and proofreading passes checked the spoken English, the two existing page boundaries, name substitutions, and punctuation. The Spirit copy keeps the flavor and effect directions, with room for seven rows including paragraph breaks.

The executable changes one tailless template, a typed text pointer and its short English string. Three load-address checks preserve the existing segment sizes and relocation records. Both changed bitmap resources retain their texture format and dimensions. The package readback verified the executable, all seven selected archive entries including the title stamp, and 5,179 unselected archive entries. The layout audit found 29,723 modeled fits, 88 inherited maximum-name risks and 125 previously unverified references.

A fresh boot in PPSSPP 1.20.4 displayed v0.1.65 on the title screen. Ten native geometry cases passed for Serish's farewell and both versions of the Hideo question. The native menu lookup returned “View.” The Spirit fixture reproduced palette 5 on the old description and palette 0 on the first glyph of each of the five revised lines. These fixtures exercised the installed routines with the selected text and geometry. Natural playback of the reported screens and physical PSP testing remain pending.

Prepare with `tools/prepare_playtest_065.py --write`, build with `tools/build_playtest_065.ps1 -Write`, and verify with `tools/verify_playtest_065.py`. The preceding v0.1.64 ISO can be recovered from the verified full patch in `work/output/0.1.64-release/`.
