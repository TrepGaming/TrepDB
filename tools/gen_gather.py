#!/usr/bin/env python3
"""Builds TrepGathering's Data_Gather.lua from Polestar (github.com/fitzforge/polestar, GPL-3.0).

Usage: python3 -I gen_gather.py <scratch_dir> <out_lua> <Data_Waters.lua>
Downloads gathering-nodes.json, node-abundance.json and skinning.guide into scratch_dir (cached),
builds routes (ordered loops of spawn points) per zone and node kind, plus up to 3 sub-loops for
big zones, and the skinning areas, and writes one Lua table. Rates are worked out in game.
"""
import gzip, json, math, os, re, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sqlparse import rows

BASE = "https://raw.githubusercontent.com/fitzforge/polestar/main/"
FILES = {
    "gn.json": "tools/lib/professions/gathering/gathering-nodes.json",
    "na.json": "tools/lib/professions/gathering/node-abundance.json",
    "skinning.guide": "guides/forever/professions/skinning.guide",
    "mapframes.lua": "addon/Polestar_Guides/MapFrames.lua",
}
CMANGOS = "https://raw.githubusercontent.com/cmangos/classic-db/master/Full_DB/ClassicDB_1_12_1_z2815.sql.gz"

# Skill thresholds: orange (required) / yellow / green / grey.
# Herbs: warcraft.wiki.gg "Forever herbalism techniques" (CC BY-SA 4.0), Forever's +65 green.
HERBS = {
    "Peacebloom": (1, 25, 65, 100), "Silverleaf": (1, 25, 65, 100), "Earthroot": (15, 40, 80, 115),
    "Mageroyal": (50, 75, 115, 150), "Briarthorn": (70, 95, 135, 170), "Stranglekelp": (85, 110, 150, 185),
    "Bruiseweed": (100, 125, 165, 200), "Wild Steelbloom": (115, 140, 180, 215), "Grave Moss": (120, 145, 185, 220),
    "Kingsblood": (125, 150, 190, 225), "Liferoot": (150, 175, 215, 250), "Fadeleaf": (160, 185, 225, 260),
    "Goldthorn": (170, 195, 235, 270), "Khadgar's Whisker": (185, 210, 250, 285), "Wintersbite": (195, 220, 260, 295),
    "Firebloom": (205, 230, 270, 305), "Purple Lotus": (210, 235, 275, 310), "Arthas' Tears": (220, 245, 285, 320),
    "Sungrass": (230, 255, 295, 330), "Blindweed": (235, 260, 300, 335), "Ghost Mushroom": (245, 270, 310, 345),
    "Gromsblood": (250, 275, 315, 350), "Golden Sansam": (260, 285, 325, 360), "Dreamfoil": (270, 290, 340, 370),
    "Mountain Silversage": (280, 305, 345, 380), "Plaguebloom": (285, 310, 350, 385), "Icecap": (290, 315, 355, 390),
    "Black Lotus": (300, 325, 365, 400), "Marefoil": (300, 325, 365, 400), "Demonsage": (300, 325, 365, 400),
    # Starter-zone variants: assumed to match their parent herb (unverified).
    "Stunted Silverleaf": (1, 25, 65, 100), "Wilted Peacebloom": (1, 25, 65, 100),
}
# Ores: warcraft.wiki.gg "Forever mining techniques". Gold and the minerals are Classic values (unverified on Forever).
ORES = {
    "Copper Vein": (1, 25, 50, 100), "Poor Copper Vein": (1, 25, 50, 100), "Tin Vein": (65, 90, 115, 165),
    "Incendicite Mineral Vein": (65, 90, 115, 165), "Silver Vein": (75, 100, 125, 175),
    "Lesser Bloodstone Deposit": (75, 100, 125, 175), "Iron Deposit": (125, 150, 175, 225),
    "Gold Vein": (155, 180, 205, 255), "Mithril Deposit": (175, 200, 225, 275), "Truesilver Deposit": (230, 255, 280, 330),
    "Dark Iron Deposit": (230, 255, 280, 330), "Small Thorium Vein": (245, 270, 295, 345),
    "Rich Thorium Vein": (275, 300, 325, 375), "Heavy Thorium Vein": (300, 300, 300, 300),
}
for base in ["Gold Vein", "Mithril Deposit", "Rich Thorium Vein", "Silver Vein", "Truesilver Deposit"]:
    ORES["Ooze Covered " + base] = ORES[base]
FISH_WORDS = ("School", "Wreckage", "Debris", "Oil Spill", "Swarm", "Elemental Water")
MINE_WORDS = ("Vein", "Deposit", "Chunk", "Formation", "Mineral")


def fetch(scratch):
    os.makedirs(scratch, exist_ok=True)
    for name, path in FILES.items():
        dst = os.path.join(scratch, name)
        if not os.path.exists(dst):
            with urllib.request.urlopen(BASE + path) as r, open(dst, "wb") as f:
                f.write(r.read())
    sql = os.path.join(scratch, "classicdb.sql")
    if not os.path.exists(sql):
        gz = sql + ".gz"
        with urllib.request.urlopen(CMANGOS) as r, open(gz, "wb") as f:
            f.write(r.read())
        with gzip.open(gz, "rb") as i, open(sql, "wb") as o:
            o.write(i.read())


def read_frames(scratch):
    frames = {}
    rx = re.compile(r"\[(\d+)\] = \{ c = (\d+), left = ([-\d.]+), right = ([-\d.]+), top = ([-\d.]+), bottom = ([-\d.]+) \}")
    for m in rx.finditer(open(os.path.join(scratch, "mapframes.lua")).read()):
        frames[int(m.group(1))] = (int(m.group(2)),) + tuple(float(v) for v in m.group(3, 4, 5, 6))
    return frames


CT_COLS = ("Entry Name SubName MinLevel MaxLevel ModelId1 ModelId2 ModelId3 ModelId4 Faction Scale Family CreatureType "
           "InhabitType RegenerateStats RacialLeader NpcFlags UnitFlags DynamicFlags ExtraFlags CreatureTypeFlags StaticFlags1 "
           "StaticFlags2 StaticFlags3 StaticFlags4 SpeedWalk SpeedRun Detection CallForHelp Pursuit Leash Timeout UnitClass Rank "
           "HealthMultiplier PowerMultiplier DamageMultiplier DamageVariance ArmorMultiplier ExperienceMultiplier MinLevelHealth "
           "MaxLevelHealth MinLevelMana MaxLevelMana MinMeleeDmg MaxMeleeDmg MinRangedDmg MaxRangedDmg Armor MeleeAttackPower "
           "RangedAttackPower MeleeBaseAttackTime RangedBaseAttackTime DamageSchool MinLootGold MaxLootGold LootId "
           "PickpocketLootId SkinningLootId").split()
CI = {c: i for i, c in enumerate(CT_COLS)}
HERB_FLAG, MINE_FLAG = 0x100, 0x200


def loot_expect(table, refs, entry, depth=0):
    """Expected count of each item from one roll of a loot entry (CMaNGOS rules)."""
    out = {}
    rows_ = table.get(entry, [])
    groups = {}
    for r in rows_:
        item, chance, group, mn, mx = int(r[1]), float(r[2]), int(r[3]), int(r[4]), int(r[5])
        if mn < 0:  # reference: chance to roll the reference table maxcount times
            if depth < 3:
                sub = loot_expect(refs, refs, -mn, depth + 1)
                for i, v in sub.items():
                    out[i] = out.get(i, 0) + v * (abs(chance) / 100 if chance else 1) * mx
            continue
        if chance < 0: continue  # quest drop
        if group == 0:
            out[item] = out.get(item, 0) + chance / 100 * (mn + mx) / 2
        else:
            groups.setdefault(group, []).append((item, chance, mn, mx))
    for g in groups.values():
        explicit = sum(c for _, c, _, _ in g if c > 0)
        equal = [x for x in g if x[1] == 0]
        rest = max(0.0, 100 - explicit) / len(equal) if equal else 0
        for item, chance, mn, mx in g:
            p = (chance if chance > 0 else rest) / 100
            out[item] = out.get(item, 0) + p * (mn + mx) / 2
    return out


def beast_areas(scratch, frames):
    sql = os.path.join(scratch, "classicdb.sql")
    ct = {}
    for v in rows(sql, "creature_template"):
        skin = int(v[CI["SkinningLootId"]] or 0)
        flags = int(v[CI["CreatureTypeFlags"]] or 0)
        if skin and not (flags & (HERB_FLAG | MINE_FLAG)):
            ct[int(v[0])] = {"name": v[1], "a": int(v[CI["MinLevel"]]), "b": int(v[CI["MaxLevel"]]),
                             "rank": int(v[CI["Rank"]]), "skin": skin, "type": int(v[CI["CreatureType"]])}
    slt, rlt = {}, {}
    for v in rows(sql, "skinning_loot_template"): slt.setdefault(int(v[0]), []).append(v)
    for v in rows(sql, "reference_loot_template"): rlt.setdefault(int(v[0]), []).append(v)
    yields = {e: loot_expect(slt, rlt, c["skin"]) for e, c in ct.items()}
    spawns = {}
    for v in rows(sql, "creature"):
        e, m = int(v[1]), int(v[2])
        if e in ct and m in (0, 1) and yields.get(e):
            spawns.setdefault(e, []).append((m, float(v[4]), float(v[5]), int(v[8] or 300)))
    # Zone of a world point: the era map frames that contain it.
    def zones_of(m, wx, wy):
        out = []
        for z, (c, left, right, top, bottom) in frames.items():
            if c != m or z in (1414, 1415): continue  # skip continent maps
            if min(top, bottom) <= wx <= max(top, bottom) and min(left, right) <= wy <= max(left, right):
                out.append(z)
        return out
    areas = []
    for e, sp in spawns.items():
        tally = {}
        cand = [zones_of(m, x, y) for m, x, y, _ in sp]
        for zs in cand:
            for z in zs: tally[z] = tally.get(z, 0) + 1
        if not tally: continue
        byzone = {}
        for (m, x, y, rs), zs in zip(sp, cand):
            if not zs: continue
            z = max(zs, key=lambda q: (tally[q], -abs((frames[q][1] - frames[q][2]) * (frames[q][3] - frames[q][4]))))
            c, left, right, top, bottom = frames[z]
            px, py = (y - left) / (right - left) * 100, (x - top) / (bottom - top) * 100
            byzone.setdefault(z, []).append((px, py, 1.0, rs))
        for z, pts in byzone.items():
            if len(pts) < 3: continue
            info = ct[e]
            groups = [pts]
            if len(pts) >= 30:
                groups = [g for g in kmeans([(p[0], p[1], 1.0) for p in pts], min(3, len(pts) // 15)) if g] or [pts]
            for gi, g in enumerate(groups):
                w, h = abs(frames[z][1] - frames[z][2]), abs(frames[z][3] - frames[z][4])
                path = tour([(p[0], p[1], 1.0) for p in g])
                lap = sum(math.hypot((path[i][0] - path[i - 1][0]) / 100 * w, (path[i][1] - path[i - 1][1]) / 100 * h)
                          for i in range(len(path))) if len(path) > 1 else 0
                rs = sorted(p[3] for p in pts)[len(pts) // 2]
                areas.append({"z": z, "npc": e, "n": info["name"], "part": gi + 1 if len(groups) > 1 else 0,
                              "a": info["a"], "b": info["b"], "elite": info["rank"] > 0, "c": len(g), "lap": lap,
                              "rs": rs, "pts": path, "y": yields[e]})
    return areas, ct, yields


def prof_of(kind):
    if kind in HERBS: return "h"
    if kind in ORES: return "m"
    if any(w in kind for w in FISH_WORDS): return None
    if any(w in kind for w in MINE_WORDS): return "m"
    return "h"


def dist(a, b):
    # Classic zone maps are 3:2, so map-percent y is scaled to match x.
    return math.hypot(a[0] - b[0], (a[1] - b[1]) / 1.5)


def tour(pts):
    if len(pts) < 3: return pts[:]
    left = pts[1:]; path = [pts[0]]
    while left:
        last = path[-1]
        i = min(range(len(left)), key=lambda j: dist(last, left[j]))
        path.append(left.pop(i))
    n = len(path); improved = True; passes = 0
    while improved and passes < 40:
        improved = False; passes += 1
        for i in range(n - 1):
            for j in range(i + 2, n if i > 0 else n - 1):
                a, b, c, d = path[i], path[i + 1], path[j], path[(j + 1) % n]
                if dist(a, c) + dist(b, d) < dist(a, b) + dist(c, d) - 1e-9:
                    path[i + 1:j + 1] = reversed(path[i + 1:j + 1]); improved = True
    return path


def kmeans(pts, k):
    pts = sorted(pts, key=lambda p: (p[0], p[1]))
    cents = [pts[int((i + 0.5) * len(pts) / k)][:2] for i in range(k)]
    groups = []
    for _ in range(25):
        groups = [[] for _ in range(k)]
        for p in pts:
            groups[min(range(k), key=lambda i: dist(p, cents[i]))].append(p)
        new = []
        for i, g in enumerate(groups):
            if not g: new.append(cents[i]); continue
            w = sum(p[2] for p in g) or 1
            new.append((sum(p[0] * p[2] for p in g) / w, sum(p[1] * p[2] for p in g) / w))
        if new == cents: break
        cents = new
    return [g for g in groups if len(g) >= 6]


def enc(path):
    return "".join("%03d%03d" % (min(999, round(p[0] * 10)), min(999, round(p[1] * 10))) for p in path)


def lua_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def num(v):
    return ("%.3f" % v).rstrip("0").rstrip(".") if isinstance(v, float) else str(v)


def main(scratch, out, waters):
    fetch(scratch)
    gn = json.load(open(os.path.join(scratch, "gn.json")))
    zones = {}
    for m in re.finditer(r'\[(\d+)\] = \{ n = "([^"]+)", s = "(\w+)", lv = "([^"]*)"', open(waters).read()):
        zones[int(m.group(1))] = (m.group(2), m.group(4))
    name_to_map = {v[0]: k for k, v in zones.items()}

    kinds = {}
    for kind, y in gn["yields"].items():
        p = prof_of(kind)
        if p: kinds[kind] = {"p": p, "y": {int(i): v for i, v in y["items"].items()}, "n": y["nodes"]}
    for kind in list(HERBS) + list(ORES):
        kinds.setdefault(kind, {"p": prof_of(kind), "y": {}, "n": 0})
    for kind, k in kinds.items():
        if not k["y"] and kind.startswith("Ooze Covered ") and kind[13:] in kinds:
            k["y"] = kinds[kind[13:]]["y"]; k["n"] = kinds[kind[13:]]["n"]; k["borrowed"] = True
        k["r"] = HERBS.get(kind) or ORES.get(kind)

    routes = []
    for mapid, mv in gn["maps"].items():
        for kind, kv in mv["kinds"].items():
            if kind not in kinds or not kinds[kind]["y"]: continue
            pts = []
            for t in kv["pts"].split():
                x, y, u = (float(v) for v in t.split(","))
                pts.append((x, y, u))
            if not pts: continue
            base = {"k": kind, "z": int(mapid), "rs": kv.get("respawn", 600 if kinds[kind]["p"] == "m" else 300)}
            routes.append(dict(base, c=0, up=sum(p[2] for p in pts), sp=len(pts), pts=tour(pts)))
            if len(pts) >= 30:
                for i, g in enumerate(kmeans(pts, min(3, len(pts) // 15)), 1):
                    if len(g) == len(pts): continue
                    routes.append(dict(base, c=i, up=sum(p[2] for p in g), sp=len(g), pts=tour(g)))

    frames = read_frames(scratch)
    areas, ct, yields = beast_areas(scratch, frames)
    # (Kept for the check below.) Forever-only skinning items (the Scarce "Pristine" materials) aren't in the Classic database. Those that
    # Polestar's players recorded across 10+ beast levels drop from beasts in general, so they're added by level.
    known = {i for y in yields.values() for i in y}
    levels_of = {}
    for L, sk in gn["skins"].items():
        for i in sk["items"]: levels_of.setdefault(int(i), set()).add(int(L))
    generic = {i for i, ls in levels_of.items() if i not in known and len(ls) >= 10}
    print("Forever-only generic skinning items added by level:", sorted(generic))
    for a in areas:
        for i in generic:
            vals = [float(gn["skins"].get(str(L), {}).get("items", {}).get(str(i), 0)) for L in range(a["a"], a["b"] + 1)]
            v = sum(vals) / len(vals) if vals else 0
            if v >= 0.005: a["y"] = dict(a["y"]); a["y"][i] = v

    L = ["-- TrepDB Data_Nodes.lua. Generated by tools/gen_gather.py from Polestar (github.com/fitzforge/polestar, GPL-3.0):",
         "-- gathering-nodes.json (spawn points, how often each is up, respawn, yields per node, skins per beast level)",
         "-- and addon/Polestar_Guides/MapFrames.lua (era map bounds). Skinning: CMaNGOS classic-db (GPL-3.0)",
         "-- creature_template, skinning_loot_template and creature spawns. Skill thresholds from warcraft.wiki.gg",
         "-- Forever herbalism/mining techniques (CC BY-SA 4.0). Do not edit: rerun the generator.",
         "-- Points: 6 digits per spawn, x then y in tenths of a map percent, ordered as a loop.",
         "local _, ns = ...", "local G = {}", "ns.G = G", "G.kinds = {"]
    for kind in sorted(kinds):
        k = kinds[kind]
        r = "{%d,%d,%d,%d}" % k["r"] if k["r"] else "nil"
        y = ", ".join("[%d]=%s" % (i, num(float(v))) for i, v in sorted(k["y"].items()))
        L.append("\t[%s] = { p = %s, r = %s, n = %d, y = { %s } }," % (lua_str(kind), lua_str(k["p"]), r, k["n"], y))
    L.append("}")
    L.append("G.skins = {")
    for lvl in sorted(gn["skins"], key=int):
        s = gn["skins"][lvl]
        y = ", ".join("[%s]=%s" % (i, num(float(v))) for i, v in sorted(s["items"].items(), key=lambda t: int(t[0])))
        L.append("\t[%s] = { n = %d, y = { %s } }," % (lvl, s["nodes"], y))
    L.append("}")
    L.append("G.zones = {")
    for z, (n, lv) in sorted(zones.items()):
        L.append("\t[%d] = { %s, %s }," % (z, lua_str(n), lua_str(lv)))
    L.append("}")
    L.append("G.routes = {")
    for r in sorted(routes, key=lambda r: (r["k"], r["z"], r["c"])):
        L.append("\t{ k = %s, z = %d, c = %d, up = %s, sp = %d, rs = %d, pts = \"%s\" }," % (
            lua_str(r["k"]), r["z"], r["c"], num(round(r["up"], 2)), r["sp"], r["rs"], enc(r["pts"])))
    L.append("}")
    L.append("G.frames = {")
    for z, f in sorted(frames.items()):
        L.append("\t[%d] = { %d, %s, %s, %s, %s }," % ((z,) + (f[0],) + tuple(num(float(v)) for v in f[1:])))
    L.append("}")
    # Skinning fallback: each creature's expected items per skin from CMaNGOS, and its usual respawn.
    # In game, ForeverDB's Forever-recorded rates win per creature and item; spawns come from ForeverDB.
    resp = {}
    for a in areas: resp.setdefault(a["npc"], a["rs"])
    L.append("G.skinLoot = {")
    for e in sorted(yields):
        y = yields[e]
        parts = ", ".join("[%d]=%s" % (i, num(round(v, 3))) for i, v in sorted(y.items()) if v >= 0.005)
        if parts:
            L.append("\t[%d] = { rs = %d, %s }," % (e, resp.get(e, 300), parts))
    L.append("}")
    open(out, "w").write("\n".join(L) + "\n")
    print("kinds", len(kinds), "routes", len(routes), "skinnable creatures", len(yields), "bytes", os.path.getsize(out))
    verify(gn, ct, yields, areas)
    missing = sorted(k for k, v in kinds.items() if not v["r"])
    print("no skill thresholds for:", ", ".join(missing))


def verify(gn, ct, yields, areas):
    """Second source: CMaNGOS per-level averages for ordinary beasts vs Polestar's recorded Forever skins."""
    print("check: item, level, CMaNGOS avg per skin (normal beasts) vs Polestar recorded per skin")
    for item, levels in ((4304, (40, 45, 50)), (8170, (50, 55, 58)), (4234, (30, 35)), (15417, (54, 55)), (15408, (55,))):
        for L in levels:
            vals = [yields[e].get(item, 0) for e, c in ct.items() if c["a"] <= L <= c["b"] and c["rank"] == 0 and c["type"] == 1 and yields.get(e)]
            cm = sum(vals) / len(vals) if vals else 0
            ps = float(gn["skins"].get(str(L), {}).get("items", {}).get(str(item), 0))
            print("  %6d L%d  cmangos %.2f  polestar %.2f  (%d beasts)" % (item, L, cm, ps, len(vals)))
    srcs = sorted({(a["n"], a["z"]) for a in areas if a["y"].get(15417, 0) > 0})
    print("Devilsaur Leather sources:", srcs)


if __name__ == "__main__":
    main(*sys.argv[1:4])
