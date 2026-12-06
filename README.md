# TrepDB

**Gathering data for WoW Forever.** Herb and ore spawn points, farming routes, and beasts to skin with their leather and hide chances, all in one shared database for Trep addons.

TrepDB has no window, no settings and no slash commands. It loads its data and waits for an addon that uses it.

## Who needs it

- **Players:** install it next to **TrepGathering**, which uses it to rank the best places to farm each herb, ore, leather and hide. TrepGathering still loads without TrepDB, but its farming suggestions come from this data.
- **Addon authors:** read the data through the global `TrepDB` (see *For addon authors* below).

Keep it updated with the CurseForge app. When the sources change, TrepDB is rebuilt and released as a new version.

## What's inside

- **Herbs and ore:** every node type with its Forever skill levels (orange, yellow, green, grey), spawn counts and average yield per node, including rare drops.
- **Farming routes:** one loop per zone and node type, plus smaller sub-area loops, with how many nodes are expected to be up at once and the respawn time.
- **Forever zones:** the original zones plus the Forever-only ones, such as Riverglades and Zephras Isle.
- **Skinning:** skinnable beasts with where they spawn, their levels, respawn times, and leather and hide chances counted on Forever.

## Known gaps

- Devilsaurs are missing from the source data, so they don't appear yet.
- Real node respawn timers and competition from other players are not known; route numbers are estimates from recorded data.

## For addon authors

Add TrepDB as an optional dependency and never require it:

```
## OptionalDeps: TrepDB
```

Then read it through the global table (treat everything as read-only):

```lua
if TrepDB and TrepDB.schema == 1 then
    local routes = TrepDB.Get("routes")
end
```

The full developer guide covers the API, the data format, versioning and compatibility promises, how to degrade when TrepDB is missing or newer, the sources and licences, and how the data is rebuilt:
https://github.com/TrepGaming/TrepDB/blob/main/docs/API.md

## Data and credits

- **Data from ForeverDB.net (https://foreverdb.net):** beast spots, including spots players saw in WoW Forever.
- **Polestar** (https://github.com/fitzforge/polestar, GPL-3.0): herb and ore spawn points recorded on Forever, respawns and yields.
- **Drop Tables contributors, https://github.com/valcheffnet/DropTables** (CC BY-SA 4.0): skin chances counted on Forever, via **forever-db** (https://github.com/foreverfraddons/forever-db, GPL-3.0).
- **CMaNGOS classic-db** (https://github.com/cmangos/classic-db, GPL-3.0): beast levels, loot tables and Classic spawns.
- **Skill thresholds:** warcraft.wiki.gg Forever herbalism and mining pages (CC BY-SA 4.0).

Full details are in the NOTICE file that ships with the addon.

## License

GPL-3.0. Source: https://github.com/TrepGaming/TrepDB

World of Warcraft is a trademark of Blizzard Entertainment, Inc. TrepDB is not affiliated with or endorsed by Blizzard Entertainment, ForeverDB.net or the other projects above.
