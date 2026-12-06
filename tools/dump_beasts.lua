-- Usage: lua5.1 dump_beasts.lua <forever-db ForeverDB_4.lua> <ForeverDB.net Data/Gather.lua> <out.json>
-- Dumps forever-db's skin/resp tables and ForeverDB.net's skinnable-beast spots as JSON for gen_beasts.py.
local fdb4, gather, out = arg[1], arg[2], arg[3]
ForeverDB = {}
assert(loadfile(fdb4))()
local ns = {}
assert(loadfile(gather))("ForeverDB", ns)
local function enc(v)
  local t = type(v)
  if t == "number" then return (v == math.floor(v)) and string.format("%d", v) or string.format("%.6g", v) end
  if t == "string" then return string.format("%q", v):gsub("\\\n", "\\n") end
  if t == "boolean" then return tostring(v) end
  if t == "table" then
    local parts = {}
    for k, x in pairs(v) do parts[#parts + 1] = string.format("%q", tostring(k)) .. ":" .. enc(x) end
    return "{" .. table.concat(parts, ",") .. "}"
  end
  return "null"
end
local g = ns.gatherData
local beasts, spots = {}, {}
for id, k in pairs(g.kinds) do if k.p == "skin" then beasts[id] = k end end
for z, zone in pairs(g.zones) do
  for id, pts in pairs(zone.k or {}) do
    if beasts[id] then spots[#spots + 1] = { z = z, kind = id, c = pts.c or "", f = pts.f or "" } end
  end
end
local f = io.open(out, "w")
f:write(enc({ skin = ForeverDB.skin, resp = ForeverDB.resp, beasts = beasts, spots = spots, built = g.built,
  fdbBuild = ForeverDB.meta and ForeverDB.meta.build }))
f:close()
