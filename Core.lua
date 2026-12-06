local ADDON, ns = ...

-- TrepDB: gathering data for TrepGathering (and any addon that wants it), rebuilt from open WoW Forever data.
-- Data only: no frames, no events, no saved variables.
--
-- Public API, global TrepDB (treat every table as read-only):
--   TrepDB.schema        number. Bumped only when the shape of the data changes in a way readers must know about.
--   TrepDB.version       this addon's version (its TOC Version, major.minor.patch)
--   TrepDB.built         date the data was built (YYYY-MM-DD)
--   TrepDB.sources       { name = version string } of each data source
--   TrepDB.Data()        the data table:
--     kinds[nodeName]    = { p = "h"|"m", r = {orange, yellow, green, grey} or nil, n = spawns, y = { [itemID] = per node } }
--     skins[level]       = { n = beasts, y = { [itemID] = per skin } }        (Polestar, players' records by beast level)
--     zones[uiMapID]     = { name, "minLevel-maxLevel" }
--     routes[i]          = { k = nodeName, z = uiMapID, c = part (0 whole zone), up, sp, rs, pts = "xxxyyy..." Era map frame }
--     frames[uiMapID]    = { continent, left, right, top, bottom }            (Era map bounds in world yards)
--     skinLoot[npcID]    = { rs = respawn, [itemID] = per skin }               (CMaNGOS loot tables)
--     beastDB            = { npc, mp, spw, skin, resp }                         (see Data_Beasts.lua)
--   TrepDB.Get(name)     one of the tables above

local SCHEMA = 1
local G = ns.G or {}
local meta = ns.meta or {}

local version = C_AddOns and C_AddOns.GetAddOnMetadata and C_AddOns.GetAddOnMetadata(ADDON, "Version") or "?"

TrepDB = {
	schema = SCHEMA,
	version = version,
	built = meta.built,
	sources = meta.sources or {},
	Data = function() return G end,
	Get = function(name) return G[name] end,
}
