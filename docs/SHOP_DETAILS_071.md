# Shop detail cards in v0.1.71

The Spirit card uses three neighboring atlas sprites. The native Foe sprite samples 24 pixels at x=120, Ally samples 24 at x=144, and Field Effect samples 64 at x=168. The previous English art split the same row at different positions. The Field Effect sprite therefore picked up the end of Ally, and the proper Ally sprite omitted part of its own label. Both resident atlases now use the game's exact sprite rectangles.

The Spirit card uses a common left edge for Field Effect, Turns, Ally, Foe and Users. The stock draw functions still place each effect and its arrows relative to the corresponding Ally or Foe row. The old Japanese duration string is now `Turns`, paired with the existing numeric duration. Jellyfish Head's native data gives it a one-turn Attack boost for allies and no effect on foes.

The accessory card's stats, Assist Effect row and Owned label use the same antialiased lettering in each edition. Labels shared with other menus were redrawn inside their original rectangles. The patch retains the stock palettes, texture dimensions, native sprites and the size and relocation table of the PSP executable. It updates one executable string in place and changes the Spirit card's presentation in the two resident resources.

The installed v0.1.71 ISO cold-booted in PPSSPP and displayed the new title stamp. An isolated fixture called the installed Shop detail renderer for Jellyfish Head and Critical Bond using the game's original catalog records. It confirmed each label, the one-turn counter, the Ally and Foe effect rows, and the accessory stats. Both packaged resident copies also passed byte and sprite-boundary checks. Physical PSP and Steam Deck rendering still need a device check.
