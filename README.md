# TrepDB

Gathering data for **WoW Forever**: herb and ore spawn points and farming routes, beasts to skin with their spots and
leather and hide chances. It has no window of its own. Install it alongside **TrepGathering**, which uses it to rank
the best places to farm each herb, ore, leather and hide.

The data is rebuilt every day from the sources below, and a new version is released only when something changed, so
keep it updated with the CurseForge app.

For addon authors: the data is exposed through the global `TrepDB`. The full developer guide (API, data format,
versioning promises, how to integrate and degrade, sources and licences, the daily rebuild) is
[docs/API.md](docs/API.md).

## Data and credits
- **Data from ForeverDB.net (https://foreverdb.net)**: beast spots, including spots players saw in WoW Forever.
- **Polestar** (github.com/fitzforge/polestar, GPL-3.0): herb and ore spawn points recorded on Forever, respawns, yields.
- **Drop Tables contributors, https://github.com/valcheffnet/DropTables** (CC BY-SA 4.0): skin chances counted on Forever,
  via **forever-db** (github.com/foreverfraddons/forever-db, GPL-3.0).
- **CMaNGOS classic-db** (github.com/cmangos/classic-db, GPL-3.0): beast levels, loot tables and Classic spawns.
- Skill thresholds: warcraft.wiki.gg Forever herbalism and mining pages (CC BY-SA 4.0).

See NOTICE for details. License: GPL-3.0. World of Warcraft is a trademark of Blizzard Entertainment.

## Maintainers: daily data job
`.github/workflows/rebuild.yml` runs daily at 06:17 UTC (and on demand). It runs `tools/rebuild.py`, which fetches every
source fresh and rebuilds `Data_Nodes.lua` and `Data_Beasts.lua`. Only when the data changed does it bump the patch
version in `TrepDB.toc`, write `CHANGELOG.md` and the top of `HISTORY.md`, check the files load (`tools/check.lua`), push
to `main` and create the GitHub release `v<version>`, which the CurseForge webhook publishes. It commits only the data
files, the TOC, CHANGELOG.md and HISTORY.md. Code changes still go through a branch and a manual push.

- Secret `CF_CORE_API_KEY`: CurseForge Core API key (console.curseforge.com), to download ForeverDB.net's latest release.
- The job runs only when the repository variable `TREPDB_AUTOBUILD` is `true` (Settings > Secrets and variables >
  Actions > Variables).

Local run: `python3 -I tools/rebuild.py --fdbnet-zip <ForeverDB.net release zip>` (needs Python 3 and lua5.1).
