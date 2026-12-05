# Speech-bubble coverage in v0.1.66

The player-name substitution on the second page of Ryudock's explanation makes the game use its native 13-pixel character measurement across both pages. The earlier “dimensional rifts” line measured 507 pixels in a 480-pixel viewport. When the English fitter declined that width, the game drew the original bubble while keeping the wider text origin. Both protagonist routes had been in the inherited overflow exceptions.

Both copies of reference 57 in `p103110.bin` and `p103111.bin` now use four short pages with a maximum modeled width of 312 pixels. Ryudock still gives an approximate count and locations, then explains that the group crossed a rift to the protagonist's world just yesterday. The runtime name and authored tail endpoints carry over. The revised bubble uses a nearby native shape with the same tail direction.

The revised audit covers visible text up to its terminator, so invisible padding in battle-dialogue records no longer bypasses measurement. It checks the full permitted name widths at the authored keys and the quarter, midpoint and three-quarter positions between adjacent keys. It excludes layer types 0 and 1, which do not use this speech-bubble renderer.

The repair pass reviewed 168 flagged owners across 132 resources. It uses word-preserving reflow, different native bubble shapes where needed, and two widened native shout templates with no existing owners in 30,145 indexed references. Shape changes in standard bubbles retain the authored tail tip at every position key. The two opening Serish bubbles now use the existing reviewed speaking pose at all their keys, so the lip correction applies while the line is displayed. Some long lines gain an additional page advance.

The editorial review checked the rift explanation against both original scenes and the question it answers. The other dialogue keeps its wording except for removing visible wide-space padding, spelling out a spoken reference to a star, and separating adjoining saved name components so they can wrap. The final text check retains the relevant control arguments, punctuation and runtime names.

All 29,884 English speech-bubble records across 1,265 containers passed the installed fit audit. The guard has zero overflow exceptions and zero unsupported bubbles. Package verification read the executable, title and all 132 changed dialogue resources from the ISO and checked 5,053 unselected archive entries against the base. The widened templates occupy existing executable records without adding instructions, relocation entries or loaded memory.

The ISO cold-booted in PPSSPP 1.20.4 and displayed the v0.1.66 title stamp. All 469 installed native geometry fixtures passed, including 40 covering Ryudock's four pages at the tested positions in both routes. The audit's position and width model assumes unit scale and zero rotation. Complete scene playback and physical PSP testing remain pending.

Prepare with `tools/prepare_bubble_coverage_066.py --write`, build with `tools/build_bubble_coverage_066.ps1 -Write`, and verify with `tools/verify_bubble_coverage_066.py`. A running isolated PPSSPP instance can run the regression fixtures with `tools/check_bubble_coverage_066_live.py`.
