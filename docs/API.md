# TrepDB developer guide

This is the reference for any addon that reads TrepDB (today: TrepGathering). It covers the API, the data
format, versioning and compatibility promises, how to integrate and degrade, the data sources and licences, and how
the data is rebuilt. Keep it current: every change to the API or the data shape updates this file in the same commit.

- Game: World of Warcraft: Forever, client 1.60.1, `## Interface: 16001`.
- Addon folder and TOC: `TrepDB` / `TrepDB.toc`. Repo root = addon folder.
- Data only: no frames, events, slash commands or saved variables. Memory cost is the data tables only.

## 1. Loading

Add TrepDB as an optional dependency so it loads first when present, and never require it:

```
## OptionalDeps: TrepDB
```

On CurseForge, add TrepDB as an "Optional Dependency" relation of the consumer project (or "Required" if the
consumer is useless without it). TrepDB defines its global while loading, so it is ready by the time the consumer's
files run (OptionalDeps guarantees order). No events need to be awaited.

## 2. Public API

Global table `TrepDB` (defined in `Core.lua`). Treat every value as **read-only**; never modify the tables you get.

| Field | Type | Meaning |
| --- | --- | --- |
| `TrepDB.schema` | number | Data-shape version. Currently **1**. See section 4. |
| `TrepDB.version` | string | TrepDB's own release, the TOC `## Version:` (major.minor.patch), e.g. `"1.0.3"`. Display only. |
| `TrepDB.built` | string | Date the data was built, `"YYYY-MM-DD"`. Display only. |
| `TrepDB.sources` | table | `{ [sourceName] = versionString }`, e.g. `foreverdbnet`, `foreverdb`, `polestar`, `cmangos`. Display only. |
| `TrepDB.Data()` | function | Returns the root data table (section 3). |
| `TrepDB.Get(name)` | function | Returns one top-level table of the data, e.g. `TrepDB.Get("routes")`, or nil. |

## 3. Data format (schema 1)

Units used throughout:
- **uiMapID**: Forever's UI map IDs (zones are mapType 3). Forever-only zones (e.g. Riverglades 2548, Zephras Isle 2521)
  exist too.
- **Map points** are in **tenths of a map percent** (0..1000) of the zone's uiMap: `x = 461` means 46.1%.
  Divide by 1000 to get the 0..1 values `C_Map` uses.
- **World coordinates** are yards in the continent's world space, as `C_Map.GetWorldPosFromMapPos` returns them.
- **Times** are seconds. **Yields** are average items per gather.

### kinds[nodeName]  (herb and ore node types)
`{ p = "h"|"m", r = {orange, yellow, green, grey} | nil, n = spawns, y = { [itemID] = perNode } }`
- `p`: profession, `h` herbalism, `m` mining.
- `r`: skill levels where the node turns orange, yellow, green, grey (Forever thresholds, warcraft.wiki.gg).
  `nil` when unknown (e.g. Chunk of Amber). Below `r[1]` it is red (can't gather).
- `n`: number of recorded spawn points. `y`: average count per node of each item, including rare drops.

### skins[beastLevel]
`{ n = beastsRecorded, y = { [itemID] = perSkin } }`: what skinning a beast of that level gives, from players' records.

### zones[uiMapID]
`{ name, "minLevel-maxLevel" }`, e.g. `[1411] = { "Durotar", "1-10" }`.

### routes[i]  (array)
`{ k = nodeName, z = uiMapID, c = part, up = nodesUp, sp = spawnPoints, rs = respawn, pts = "xxxyyy..." }`
- One route per zone and node kind with `c = 0` (whole zone), plus up to 3 sub-area loops `c = 1..3`.
- `up`: expected nodes up at once on the route (sum of each spawn's up chance). `sp`: spawn points on it.
- `rs`: node respawn in seconds.
- `pts`: the spawn points in loop order, 6 digits each: 3 for x then 3 for y, tenths of a percent.
  Decode: `for i = 1, #pts, 6 do x = tonumber(pts:sub(i, i+2)) / 1000; y = tonumber(pts:sub(i+3, i+5)) / 1000 end`.

### frames[uiMapID]
`{ continent, left, right, top, bottom }`: Era map bounds in world yards, for zones that have an Era frame. Forever-only
zones have none; use `C_Map.GetWorldPosFromMapPos(uiMapID, CreateVector2D(x, y))` for those (and preferably for all).

### skinLoot[npcID]  (CMaNGOS)
`{ rs = respawnSeconds, [itemID] = perSkin, ... }`: Classic loot table per skinnable creature. Use as fallback after
`beastDB.skin`.

### beastDB  (skinnable beasts)
`{ npc = {}, mp = {}, spw = {}, skin = {}, resp = {} }`
- `npc[npcID] = { name, nil, minLevel, maxLevel, rank }` (rank 0 normal, 1 elite, ...). The second slot is unused.
- `mp["c"..npcID] = { { uiMapID, x1, y1, x2, y2, ... }, ... }`: spots per zone in tenths of a percent, from
  ForeverDB.net (Forever-seen and Classic spots, merged, at least 0.8% apart; only groups of 3+ points).
- `spw["c"..npcID] = { { continent, worldX1, worldY1, ... }, ... }`: CMaNGOS world spawns for beasts ForeverDB.net
  doesn't list.
- `skin[itemID] = { npcID1, chance1, npcID2, chance2, ... }`: chance out of 10000 that skinning that npc gives the item
  (forever-db, counted on Forever). Sorted by chance, highest first.
- `resp["c"..npcID] = seconds`: respawn seen on Forever (forever-db).
- Known gap: Devilsaurs are not in ForeverDB.net's data.

## 4. Versioning and compatibility promises

- **`TrepDB.version`** changes with every release. Daily data releases bump the **patch** number. Code or format
  additions bump minor or major per the usual rules. Consumers must not branch on it.
- **`TrepDB.schema`** is what consumers check. Within one schema number TrepDB promises:
  - every table and field listed above keeps its name, type, units and meaning;
  - new tables or new fields may be **added** (consumers must ignore what they don't know);
  - counts and contents change daily (new spawns, new beasts), so never hard-code IDs or counts.
- Anything that removes, renames or changes the meaning or units of a documented field **bumps `schema`**, is announced
  in CHANGELOG.md, and is released together with consumer updates. Prefer adding a new field over changing an old one.
- `TrepDB.Data()` and `TrepDB.Get()` will keep existing in every schema.

## 5. Integrating and degrading (the pattern consumers must follow)

A consumer must keep loading and keep its non-TrepDB features working whatever TrepDB's state. TrepGathering's
`Data.lua` is the reference implementation:

```lua
local SUPPORTED_SCHEMA = 1
local db = rawget(_G, "TrepDB")
local status, data = "ok", nil
if type(db) ~= "table" then status = "missing"
elseif type(db.schema) ~= "number" or type(db.Data) ~= "function" then status = "broken"
elseif db.schema < SUPPORTED_SCHEMA then status = "old"     -- ask the user to update TrepDB
elseif db.schema > SUPPORTED_SCHEMA then status = "new"     -- ask the user to update the consumer
else
  local ok, d = pcall(db.Data)
  if ok and validate(d) then data = d else status = "broken" end   -- check the tables you use exist
end
-- if status ~= "ok": use a small built-in fallback (or nothing) and show one clear message.
```

- Validate only the tables your addon reads (type checks plus a spot check of a few entries), inside `pcall`.
- Show the user one plain message per state (missing / old / new / broken), not Lua errors.
- Keep a tiny fallback only if a feature needs it (TrepGathering ships `Data_Fallback.lua` with node skill thresholds
  and zone names, regenerated from TrepDB by its `tools/make_fallback.py`).
- Credit the data in the consumer's NOTICE/README: at least "Data from ForeverDB.net (https://foreverdb.net)" when it
  shows beast spots, and point to TrepDB for the full list.

## 6. Sources and licences

TrepDB is GPL-3.0 (LICENSE). Data sources, all fetched fresh on every rebuild:

| Data | Source | Licence |
| --- | --- | --- |
| Beast spots (`beastDB.mp`) | ForeverDB.net addon, `Data/Gather.lua` (CurseForge project 1725334, downloaded via the CurseForge Core API) | GPL-3.0 + section 7(b) attribution: keep the `-- Data: ForeverDB.net (https://foreverdb.net)` line in Data_Beasts.lua and credit "Data from ForeverDB.net (https://foreverdb.net)" |
| Herb/ore spawns, up chance, respawns, yields, skins per level, Era frames | Polestar (github.com/fitzforge/polestar) `gathering-nodes.json`, `MapFrames.lua` | GPL-3.0 |
| Skin chances, Forever respawns (`beastDB.skin`, `resp`) | forever-db (github.com/foreverfraddons/forever-db), every Lua file its `ForeverDB.toc` lists (the tables move between files), from Drop Tables contributors (github.com/valcheffnet/DropTables) | GPL-3.0 / CC BY-SA 4.0 |
| Levels, ranks, Classic loot and spawns (`npc`, `spw`, `skinLoot`) | CMaNGOS classic-db | GPL-3.0 |
| Herb/mining skill thresholds (`kinds[].r`) | warcraft.wiki.gg Forever herbalism and mining pages | CC BY-SA 4.0 |

Not shipped on purpose: forever-db's `npc`/`spw` tables (QuestieDB-derived). Note two different addons share the
folder name "ForeverDB": ForeverDB.net's (source above; its in-game data is private to it) and Fatedfr's forever-db.

## 7. How the data is rebuilt (daily job)

- `.github/workflows/rebuild.yml`, daily 06:17 UTC and on demand (Actions tab > Rebuild data > Run workflow).
  Runs only when the repository variable `TREPDB_AUTOBUILD` is `true`; needs the secret `CF_CORE_API_KEY`.
- `tools/rebuild.py`: fetches every source fresh, runs `gen_gather.py` (Data_Nodes.lua), `dump_beasts.lua` +
  `gen_beasts.py` (Data_Beasts.lua). If either file changed: writes Data_Meta.lua, bumps the patch version in the TOC,
  replaces CHANGELOG.md, prepends HISTORY.md, and requires `tools/check.lua` to pass.
- The workflow refuses to publish if anything other than Data_Nodes.lua, Data_Beasts.lua, Data_Meta.lua, TrepDB.toc,
  CHANGELOG.md or HISTORY.md changed, then pushes to main as TrepGaming and creates GitHub release `v<version>`; the
  CurseForge webhook packages the tag. This is the only automated push to main; code changes go through a branch and
  Shelby's "push it".
- `tools/check.lua` is the shape check (also run it after any manual change): `lua5.1 tools/check.lua`.
- Local rebuild: `python3 -I tools/rebuild.py --fdbnet-zip <ForeverDB.net release zip>` (Python 3, lua5.1).
- Generated files say "do not edit": change the generator, never the output.

## 8. Changing TrepDB safely (checklist)

1. Additive change? Keep `schema`, document the new field here, bump minor.
2. Breaking change? Bump `schema` in Core.lua, update this file, update `tools/check.lua`, and prepare the consumer
   releases (TrepGathering `SUPPORTED_SCHEMA`) before releasing.
3. Run `tools/check.lua` and load-test with the consumer before asking for "push it".
