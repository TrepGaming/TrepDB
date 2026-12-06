# TrepDB

Data-only addon for **WoW Forever** (Interface 16001): herb and ore spawns and routes, beasts to skin with their spots
and skin chances. **TrepGathering** reads it; any addon may, through the global `TrepDB` (see `Core.lua` for the API and
`TrepDB.schema`). No frames, events or saved variables.

## Updates
`tools/rebuild.py` fetches every source fresh and rebuilds `Data_Nodes.lua` and `Data_Beasts.lua`. The weekly GitHub
Actions job (`.github/workflows/rebuild.yml`) runs it, and only when the data changed it bumps the version (the build date),
checks the files load (`tools/check.lua`), commits, tags `vYYYY.MM.DD-beta` and uploads a beta to CurseForge with
BigWigs Packager. Secrets: `CF_CORE_API_KEY` (CurseForge Core API, to download ForeverDB.net's release) and `CF_API_KEY`
(CurseForge upload token). Add `## X-Curse-Project-ID:` to `TrepDB.toc` once the CurseForge project exists. The job is off until the repository
variable `TREPDB_AUTOBUILD` is set to `true`.

Local run: `python3 -I tools/rebuild.py --fdbnet-zip <ForeverDB.net release zip>` (needs Python 3 and lua5.1).

## Data and credits
- **Data from ForeverDB.net (https://foreverdb.net)**: beast spots, including spots players saw in WoW Forever, from
  ForeverDB.net's addon (GPL-3.0 with an attribution term, section 7(b)). `Data_Beasts.lua` keeps its "-- Data:" line.
- **Polestar** (github.com/fitzforge/polestar, GPL-3.0): herb and ore spawn points recorded on Forever, how often each is up,
  respawns, yields per node, skins per beast level, Era map bounds.
- **Drop Tables contributors, https://github.com/valcheffnet/DropTables** (CC BY-SA 4.0): skin chances counted on Forever,
  via **forever-db** (github.com/foreverfraddons/forever-db, GPL-3.0).
- **CMaNGOS classic-db** (github.com/cmangos/classic-db, GPL-3.0): beast levels, ranks, loot tables and Classic spawns where
  the sources above have nothing.
- Herb and mining skill thresholds: warcraft.wiki.gg Forever herbalism and mining pages (CC BY-SA 4.0).

License: GPL-3.0 (LICENSE). World of Warcraft is a trademark of Blizzard Entertainment.
