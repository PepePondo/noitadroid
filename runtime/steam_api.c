// Steam's client library (steam_api.dll) stood in for natively (HLE), as it is with no Steam running: there is no
// Steam client on Android. SteamAPI_Init says so, and the game then goes on by itself, as it does on a PC: it logs
// "Init failed", leaves out achievements, the Workshop and the overlay, and doesn't ask to be restarted through Steam.
//
// Nothing here ever says that Steam is there or that the player owns the game. Whether they do is Steam's to answer,
// before the game starts, and that isn't this file's business.
#include "host.h"

HOST_CDECL(steam_api, SteamAPI_Init) { ret_i32(c, 0); }
HOST_CDECL(steam_api, SteamAPI_Shutdown) {}
HOST_CDECL(steam_api, SteamAPI_RunCallbacks) {}  // the game calls it every frame, Steam or not
HOST_CDECL(steam_api, SteamAPI_RestartAppIfNecessary) { ret_i32(c, 0); }  // only asked after a successful init
HOST_CDECL(steam_api, SteamAPI_RegisterCallback) {}
HOST_CDECL(steam_api, SteamAPI_UnregisterCallback) {}
HOST_CDECL(steam_api, SteamAPI_GetHSteamUser) { ret_i32(c, 0); }
HOST_CDECL(steam_api, SteamInternal_FindOrCreateUserInterface) { ret_i32(c, 0); }

// SteamInternal_ContextInit(&{init function, counter, interface}): a pointer to the interface, which the init function
// fills in once Steam runs. It stays NULL, and the callers that can get here without Steam check for that.
HOST_CDECL(steam_api, SteamInternal_ContextInit) { ret_i32(c, ARG(0) + 8); }
