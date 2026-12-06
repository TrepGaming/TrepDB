-- Usage: lua5.1 tools/check.lua   (from the repository root)
-- Loads TrepDB's files the way the game does and checks the data has the shape TrepGathering reads.
local ns = {}
C_AddOns = { GetAddOnMetadata = function() return "check" end }
for line in io.lines("TrepDB.toc") do
  if line ~= "" and not line:match("^#") then
    local chunk = assert(loadfile((line:gsub("\\", "/"))))
    chunk("TrepDB", ns)
  end
end
local db = assert(TrepDB, "no TrepDB global")
assert(type(db.schema) == "number", "schema")
local d = db.Data()
local function count(t) local n = 0 for _ in pairs(t) do n = n + 1 end return n end
for name, min in pairs({ kinds = 30, skins = 40, zones = 30, routes = 500, frames = 30, skinLoot = 300, beastDB = 5 }) do
  assert(type(d[name]) == "table", name .. " missing")
  assert(count(d[name]) >= min, ("%s has %d entries, expected %d+"):format(name, count(d[name]), min))
end
for _, sub in ipairs({ "npc", "mp", "spw", "skin", "resp" }) do assert(type(d.beastDB[sub]) == "table", "beastDB." .. sub) end
for i, r in ipairs(d.routes) do
  -- (Forever-only zones have no Era frame: the game places those points itself.)
  assert(d.kinds[r.k] and type(r.pts) == "string" and #r.pts % 6 == 0 and type(r.z) == "number", "bad route " .. i)
end
print(("TrepDB ok: schema %d, %d kinds, %d routes, %d beasts, %d skin items"):format(db.schema, count(d.kinds), #d.routes,
  count(d.beastDB.npc), count(d.beastDB.skin)))
