# Adloaz transition crash — 0.1.62

The Party Menu unlock notice after the portal movie added an English line break
to an originally single-line notice. The native owner allocates its row array
before the parser-entry translation remap. Its allocation remained one 232-byte
row, while the translated parser reported two active rows. Updating the second
row read an unrelated object as a virtual-function table and crashed at
`0x088f1604`, with return address `0x088f160c` as in the user report. The invalid
jump target varies with the adjacent memory; the captured diagnostic run read a
null target through an invalid `0x01010000` table pointer.

The fixed notice reads “New Party Menu features unlocked.” on one line. Auditing
all remaps found the same latent mismatch in the Giroro, Tamama and Hei joining
notice; it now reads “Giroro, Tamama and Hei joined!” on one line. Both strings
fit their existing byte slots and a conservative 13-pixel character advance.
Native executable code, relocations, loaded sizes, event resources, dialogue,
combat data and font code are unchanged. The title stamp advances to 0.1.62.

`tools/notice_allocation_guard.py` is mandatory in `tools/build_local.py` from
0.1.62 onward. It reads the actual ELF remap table and payloads and requires the
original line/page/end control sequence. All 14 unique notices, covering 17
event occurrences, pass. The original two-line database discovery remains two
lines. Regression tests reject each of the two old unsafe replacements
independently, missing metadata, and a changed installed pointer table.

## Validation

The supplied emulator state was replayed in isolated PPSSPP 1.20.4. To shorten
the second Asuka fight, both failing and fixed diagnostic runs changed only the
enemy's current HP to 1 in test RAM. No save file or ISO combat data was changed.
The failing run reproduced the invalid virtual call after the movie. The fixed
run used the exact two candidate notice byte slots in the loaded 0.1.61 state;
save states retain executable memory, so loading a new ISO alone would not
install the fix into that state.

At the fixed native update, the owner had one allocated, parsed and active row.
The notice rendered fully inside the banner, dismissed successfully, and the
game continued into the forest dialogue. Evidence is under
`work/ui/dialogue/0.1.62/`. The later joining event is covered by the allocation
audit and regression tests, not a natural playthrough of that event. No full-game
or physical PSP validation is claimed.

Package readback checks the nested executable, versioned title, unchanged native
event and unchanged translated prologue. Only the title resource changes in the
archive; all other TOC rows are preserved. The historical standalone prologue
file was missing, so preparation recovers the exact published bytes from the
SHA-256-pinned 0.1.61 ISO and retains the existing pinned review/timing evidence.
It does not re-encode the movie or claim new movie validation.

A fresh boot of the finished ISO confirms the displayed 0.1.62 stamp and both
fixed notice slots in native memory, without loading an emulator state. The
four regression tests, 14-notice allocation audit, full inherited dialogue
corpus guard and nested-asset checks pass. The ISO SHA-256 is
`b5f8fc65732f4e419d3e1413f8638139ecfccb46eeba665e97d32a9ebc034f42`.

Build with `tools/prepare_adloaz_062.py --write`, then
`tools/build_adloaz_062.ps1 -Write`. Verify with
`python -m unittest discover -s tools -p test_notice_allocation_guard.py` and
`tools/verify_adloaz_062.py`.

Use a fresh boot and an ordinary in-game save when testing the new ISO. Existing
0.1.61 emulator states retain the old notice bytes. The user authorized publication of this exact build on 2026-11-05.
Release packaging and verification are recorded under `docs/releases/0.1.62/`.
