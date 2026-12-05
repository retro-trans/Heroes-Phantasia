# Shop confirmation and Member controls in 0.1.69

The Shop prompt in 0.1.68 already reads “Confirm purchase?” or “Confirm sale?” The choices use a separate text path. In PPSSPP, the decoder at the Shop modal's glyph call consumed the ASCII letters and returned the flag that skips drawing. The modal now uses the game's existing English Yes and No glyph records. Purchase and sale share that choice initializer. Their option indices, highlighting, positions, and input actions are preserved.

The Member audit covers the controls used in the review and editing states, the expanded and collapsed unit views, related party labels, and the two forms of the disband warning. Ten labels and four prompt strings were updated. The source control sequences were retained. The starting-member warning still tells the player that changing the lineup disbands the current units.

Both fixes are data edits. The ELF load segments and relocation records are byte-for-byte unchanged. The ISO readback matched the executable and the versioned title. The inherited dialogue layout audit passed for 29,884 English body references. All four notice-allocation regression checks passed.

## PPSSPP checks

- The final ISO booted to the v0.1.69 title and loaded the existing in-game save.
- The native confirmation widget produced two options. All five letters passed its glyph-dispatch check. A fixture drew both labels and the selected row with the stock widget renderer.
- All 14 changed Member text slots matched their English strings in the loaded game.
- A complete Shop transaction, the photographed Member screen, and physical PSP playback remain unverified.

The English catalog is in `work/translation/en/member_shop_069.en.json`. Use `tools/prepare_member_shop_069.py --write` and `tools/build_member_shop_069.ps1 -Write` to reproduce the build from the retained 0.1.68 assets. The title capture, widget capture, and verification results are under `work/ui/menu/0.1.69`.
