# Follow The Arrow guide targets

Enable the targeting macro in Follow The Arrow and select a guide. The Next! alpha registers `guide:followthearrow`. Connect controls activation. The adapter checks that the host has finished loading and that both macro readers are available. It keeps the [legacy Retail exclusion](https://github.com/simonjacknine/next/blob/f8ca33fbacf14aca8d17c324d366c4e4a03fdace/QuestTargets/RestedXP.lua#L159-L163).

**Client preview** · WoW Forever, Classic Era. The [manifest](../tools/product.json) pins the tested interface numbers. Verify the host in game before release.

The 0.5.3 TOC declares 11509 and 16001. Keep the existing Mainline exclusion for the separate Retail targeting macro.

## Host versions checked

| CurseForge archive | Source evidence |
| --- | --- |
| [0.5.3 build 28](https://www.curseforge.com/wow/addons/follow-the-arrow/files/10469641) | Forever reference. The TOC lists 16001 and 11509. `Core/SavedVariables.lua` defines the progress and targeting defaults. `Core/Targeting.lua` builds and rotates the localized target list, then appends optional commands. |
| [0.2.1](https://www.curseforge.com/wow/addons/follow-the-arrow/files/9453625) | Earlier release with the same macro name, target pairs and size limits. |
| [0.9.2 build 1](https://www.curseforge.com/wow/addons/follow-the-arrow/files/9857360) | Retail comparison only. The package includes the generator. Retail remains outside this alpha. |

These are source checks. The host exposes no versioned target list through this path. Recheck the format after host updates.

## Reading the current step

Every read checks `FTACharDB.progress.activeModuleId` and `FTADB.profile.general.enableTargetingMacro`. Missing settings use the host default of enabled. An inactive guide, disabled targeting or missing macro yields an empty list. The reader looks up **FTA Target** by name each time with `GetMacroIndexByName` and reads its current body with `GetMacroBody`. It never edits or executes the macro.

The signature is structural. A matching name alone cannot identify the author of a user-editable macro. Within 255 bytes, the first line must be `/cleartarget`. The first pair consists of `/targetexact NAME` and `/cleartarget [dead]`. Further pairs require `/targetexact [noexists] NAME` and the same cleanup. The reader accepts LF or CRLF and stops after five pairs or at the first interruption. It never searches through ping, marker or guide commands for more names.

An empty or command-only body contributes no targets. An unreadable or oversized body, invalid state, failed call or recognizable header without a usable first pair yields an error. A complete prefix survives a malformed later pair. Only cleaned names of up to 180 bytes leave the reader, in published order, as `guide` candidates with `npc` and `interact`. The first gets `priorityHint="primary"`. No macro text or explicit friendliness crosses the boundary. Core resolves collisions with native targets.

## Verification

Run `python -m pytest -q tests/test_adapter.py` with Lupa's Lua 5.1 runtime. The Forever API index lacks a legacy global list, so it cannot confirm the two macro functions on build 1.60.1.71619. In the client, check rotation between targets, a command-only step, disabling targeting, a guide switch during combat and the next master action after combat. Confirm that guide commands never run through Next! and check for blocked actions.
