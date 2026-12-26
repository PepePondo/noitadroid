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

## Whether the player owns it (design, not built)

The answer has to come from Steam, before the game starts, and the game never sees it. PortHub can already send it: it
asks Steam for the account's ownership ticket and puts the result in the Intent that starts a game's app.

PortHub's side is only data, in the game's recipe: `steamAppIds: [881100]`, and `launch` with this app's `SetupActivity`
and `needsSteam: true`. The Intent then has:

| extra | meaning |
|---|---|
| `porthub_steam_app` (int) | the app asked about: must be 881100 |
| `porthub_steam_app_yes` (PendingIntent) | Steam confirmed it. Never sent; it only proves who made it |
| `porthub_steam_app_no` (boolean) | Steam said no, or nobody is signed in |
| neither | Steam couldn't be reached: the last yes counts, while it holds |

This app's side, in `SetupActivity` (the only exported way in):

1. Take a yes only when the PendingIntent's `getCreatorPackage()` is PortHub's and that package has PortHub's signing
   certificate (`PackageManager.hasSigningCertificate`). `SetupActivity` is exported, so a plain boolean could come from
   any app.
2. Keep `881100 <time>` in the app's private preferences. It holds for 30 days, for playing offline. A no deletes it.
3. Start `NoitaActivity` (not exported) only while a yes holds. Otherwise the first screen says to press Play in PortHub.
   The restart after a crash or a save import goes through `SetupActivity` too, and uses the kept yes.
4. Check it before the build on the device as well, so nobody waits 16 minutes for a game that won't start.

As with any check on the player's own device, someone who rebuilds the app can remove it.
