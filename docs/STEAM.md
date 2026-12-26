# Noita from Steam

This branch builds Steam's `noita.exe` (build 17130612, Jan 25 2025) instead of GOG's 20250125-1640. `msvcp120.dll` is
the same file in both, and `data.wak` has the same size.

## What differs from GOG's program

The two are the same source. The code is laid out in 24 blocks that moved by -0x20 to +0x24e0 bytes; the difference is
the store code (Steam's `0x846fd0`-`0x8481c0`) and its callers. `tools/remap.py` finds the blocks from the new
`noita.exe` alone and moves the profile and the call-site lists. The remaining literals were moved with the same map.
The three flags in `GameState.java` are data: all three moved by +0x1ee0.

## Steam at run time

`runtime/steam_api.c` stands in for `steam_api.dll` as it behaves with no Steam running. `SteamAPI_Init` returns false,
which is true: there's no Steam client on Android. The game then logs "Init failed" and plays on, as it does on a PC
without Steam: no achievements, Workshop or overlay. Nothing in the port ever tells the game that the player owns it.

## Owning the game

The app has no game in it and downloads none: it builds the game from the player's own `noita.exe`, checks that file's
SHA-256, and does nothing without it. It doesn't ask Steam who owns the game; Noita itself runs without Steam too.

## When Noita is updated

The recompiled code is for one build. For a new one, run `tools/remap.py` on the new `noita.exe`, then redo by hand what it
reports as not found, the literals in `tools/` and `runtime/`, and the checksums in `device_build.py`. A large update
also needs a new speed profile (`tools/android/pgo_train.sh`). That's why the workflow doesn't merge upstream by itself.
