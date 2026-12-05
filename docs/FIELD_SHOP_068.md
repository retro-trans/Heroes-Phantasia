# Field notices and Shop text in 0.1.68

The field script audit found 151 occurrences of the inline notice command. The English build covers the 148 player-facing system notices in that set.

| Category | Occurrences |
| --- | ---: |
| Episode banners, episodes 1–30 | 30 |
| Party joins and departures | 37 |
| Destination, formation, and feature unlocks | 35 |
| Other field and quest notices | 46 |

The set also contains two narrative diary entries and one debug message. Those three are outside this pass. The field notices use project glossary names and retain player-name substitution, destination substitution, and page boundaries.

The Shop changes cover its Voice category, the eight buy/sell messages, and 617 Voice Data rows across ten catalogs. The rows use 64 fixed English names and two existing player-name selectors. Their item numbers, prices, unlock flags, and audio are preserved.

The field event command keeps its original byte span and the position of the following opcode. Its inline text points forward to the English notice within the same event resource. The native constructor resolves the text before allocating its rows. This keeps the visible row count and the allocation in sync when a translation needs more lines. The constructor adds 212 bytes to the loaded executable, with the same 256-byte-aligned extent as 0.1.67. The previous skill subtitle packet stays at its original file offset.

## Validation

- The finished ISO booted to the versioned title in isolated PPSSPP with the 32 MiB memory model. A normal in-game save loaded, and the elevator inspection naturally showed a two-line English notice. Dismissing it returned control to the field.
- Native constructor fixtures checked the exact installed assets for the elevator, episodes 1 and 4, the Forest of Encounters unlock, and the Keroro party join. They allocated two or three rows as expected.
- All nine Shop strings were checked in loaded game memory. The native Voice Data formatter returned English labels for the Keroro and Kazuma samples.
- ISO readback matched the executable and 41 changed field and Voice resources. The inherited dialogue guard passed for 29,884 English body references. The four notice allocation regression tests passed.
- The later cutscenes and Shop menus in the screenshots still need natural playback checks. Physical PSP testing remains pending.

The English catalog is in `work/translation/en/field_shop_068.en.json`. Prepare the resource and executable changes with `tools/prepare_field_shop_068.py --write`, then build with `tools/build_field_shop_068.ps1 -Write`. The PPSSPP screenshots and validation results are in `work/ui/field/0.1.68`.
