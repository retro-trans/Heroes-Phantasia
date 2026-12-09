# Skill subtitle presentation in 0.1.70

Skill subtitles now sit 47 pixels lower on the 480 × 272 PSP viewport. The last line starts at y=241 and the first line of a two-line caption starts at y=225. The existing variable-width font draws a white fill over a one-pixel dark outline. The outline replaces the translucent panel.

The renderer draws four offset text passes and a final white pass inside the space previously used by the panel and caption routines. The executable load sizes, all 170 timed pages and the on-demand caption packet retain their prior layout and contents. The ISO builder verified the title stamp and the installed executable. The dialogue guard passed for 29,884 references.

The final ISO cold-booted in PPSSPP under the 32 MiB PSP memory model. The installed battle hook and helper bytes matched the packaged executable. The Asuka replay exercised the outlined captions, exact packet loading, expiry and battle teardown. A separate two-line fixture uses the installed Crack Burst text in the same native renderer. Physical PSP rendering performance remains unverified.

Use `tools/prepare_skill_subtitle_outline_070.py --write` and `tools/build_skill_subtitle_outline_070.ps1 -Write` to reproduce the build from the retained 0.1.69 assets. Screenshots and readback records are under `work/ui/battle/0.1.70`.
