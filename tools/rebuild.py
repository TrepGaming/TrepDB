#!/usr/bin/env python3
"""Rebuilds TrepDB's data files from their sources, and bumps the version only when the data changed.

Usage (from the repository root):
  python3 -I tools/rebuild.py [--scratch DIR] [--fdbnet-zip PATH] [--version X.Y.Z]

When the data changed it also bumps the patch version in TrepDB.toc (or uses --version), replaces CHANGELOG.md
with this version's notes and adds the same section to the top of HISTORY.md (SOP release rules).

Sources (all fetched fresh into the scratch folder):
  - Polestar (github.com/fitzforge/polestar, GPL-3.0): herb/ore spawns, yields, era map frames   -> gen_gather.py
  - CMaNGOS classic-db (GPL-3.0): beasts, loot tables, Classic spawns                             -> gen_gather.py, gen_beasts.py
  - forever-db (github.com/foreverfraddons/forever-db, GPL-3.0): skin chances counted on Forever   -> dump_beasts.lua
    Every Lua file its ForeverDB.toc lists is downloaded, because its slicer moves tables between files.
  - ForeverDB.net's addon (CurseForge project 1725334, GPL-3.0 + attribution): beast spots         -> dump_beasts.lua
    Downloaded with the CurseForge Core API when CF_CORE_API_KEY is set, or pass --fdbnet-zip.

Exit code 0 always on success. Prints "changed=true|false" and, in GitHub Actions, writes changed/version to
$GITHUB_OUTPUT so the workflow can decide whether to commit, tag and release.
"""
import argparse, datetime, filecmp, io, json, os, re, shutil, subprocess, sys, urllib.request, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
FOREVER_DB = "https://raw.githubusercontent.com/foreverfraddons/forever-db/main/ForeverDB/"
FDBNET_MOD_ID = 1725334
UA = {"User-Agent": "TrepDB-rebuild/1.0"}


def get(url, headers=None):
    req = urllib.request.Request(url, headers=dict(UA, **(headers or {})))
    with urllib.request.urlopen(req, timeout=300) as r:
        return r.read()


def fdbnet_zip(scratch, local):
    """Path of ForeverDB.net's latest release zip, and a label for it."""
    if local:
        return local, os.path.basename(local)
    key = os.environ.get("CF_CORE_API_KEY")
    if not key:
        sys.exit("Set CF_CORE_API_KEY (CurseForge Core API key) or pass --fdbnet-zip PATH")
    mod = json.loads(get("https://api.curseforge.com/v1/mods/%d" % FDBNET_MOD_ID, {"x-api-key": key}))["data"]
    files = [f for f in mod.get("latestFiles", []) if f.get("releaseType") == 1] or mod.get("latestFiles", [])
    if not files:
        sys.exit("CurseForge returned no files for ForeverDB.net")
    f = max(files, key=lambda x: x.get("fileDate", ""))
    url = f.get("downloadUrl") or "https://edge.forgecdn.net/files/%d/%d/%s" % (f["id"] // 1000, f["id"] % 1000, f["fileName"])
    path = os.path.join(scratch, f["fileName"])
    with open(path, "wb") as out:
        out.write(get(url))
    return path, "%s (CurseForge file %d)" % (f.get("displayName") or f["fileName"], f["id"])


def forever_db(scratch):
    """Downloads every Lua file forever-db's TOC lists (its slicer moves tables between ForeverDB_N.lua files).
    Returns the local paths in TOC order and forever-db's build date."""
    toc = get(FOREVER_DB + "ForeverDB.toc").decode("utf-8", "replace")
    names = [l.strip() for l in toc.splitlines() if re.fullmatch(r"[A-Za-z0-9_]+\.lua", l.strip())]
    if not names:
        sys.exit("forever-db's ForeverDB.toc lists no Lua files")
    paths, build = [], "?"
    for n in names:
        path = os.path.join(scratch, "forever-db_" + n)
        data = get(FOREVER_DB + n)
        open(path, "wb").write(data)
        paths.append(path)
        m = re.search(rb'build="([^"]+)"', data[:2000])
        if m and build == "?":
            build = m.group(1).decode()
    return paths, build


def extract(zpath, member_suffix, dst):
    with zipfile.ZipFile(zpath) as z:
        names = [n for n in z.namelist() if n.replace("\\", "/").endswith(member_suffix)]
        if not names:
            sys.exit("%s not found in %s" % (member_suffix, zpath))
        with z.open(min(names, key=len)) as src, open(dst, "wb") as out:
            out.write(src.read())


def run(cmd):
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True)


def bump_patch(v):
    m = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", v.strip())
    if not m:
        raise SystemExit("TrepDB.toc version %r is not major.minor.patch; pass --version" % v)
    return "%s.%s.%d" % (m.group(1), m.group(2), int(m.group(3)) + 1)


def check_summary():
    """Runs tools/check.lua and returns its summary line, e.g. 'schema 1, 53 kinds, 1329 routes, ...'."""
    r = subprocess.run(["lua5.1", os.path.join(TOOLS, "check.lua")], cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit("tools/check.lua failed:\n" + r.stdout + r.stderr)
    m = re.search(r"TrepDB ok: (.*)", r.stdout)
    return m.group(1).strip() if m else "?"


def write_notes(version, before, after, fdbnet_label, fdb_label):
    section = ("## v%s\n\n"
               "- Data update from the latest sources (%s, %s, Polestar).\n"
               "- Now: %s (was: %s).\n") % (version, fdbnet_label, fdb_label, after, before)
    open(os.path.join(ROOT, "CHANGELOG.md"), "w").write(section)
    hist = os.path.join(ROOT, "HISTORY.md")
    old = open(hist).read() if os.path.exists(hist) else "# History\n"
    head, sep, rest = old.partition("\n")
    open(hist, "w").write(head + "\n\n" + section + ("\n" + rest.lstrip("\n") if rest.strip() else ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scratch", default=os.path.join(ROOT, "scratch"))
    ap.add_argument("--fdbnet-zip")
    ap.add_argument("--version", help="version to release; default: current TOC version with the patch number + 1")
    a = ap.parse_args()
    if os.path.isdir(a.scratch):
        shutil.rmtree(a.scratch)   # always fetch fresh sources
    os.makedirs(a.scratch)
    out = os.path.join(a.scratch, "out")
    os.makedirs(out)

    # 1. Herb and ore routes, kinds, zones, frames, CMaNGOS skin loot.
    run([sys.executable, "-I", os.path.join(TOOLS, "gen_gather.py"), a.scratch, os.path.join(out, "Data_Nodes.lua"),
         os.path.join(TOOLS, "zone_names.lua")])
    # 2. Beasts: forever-db skin chances + ForeverDB.net beast spots.
    fdb_files, fdb_build = forever_db(a.scratch)
    zpath, fdbnet_label = fdbnet_zip(a.scratch, a.fdbnet_zip)
    gather = os.path.join(a.scratch, "fdbnet_Gather.lua")
    extract(zpath, "ForeverDB/Data/Gather.lua", gather)
    bjson = os.path.join(a.scratch, "beasts.json")
    run(["lua5.1", os.path.join(TOOLS, "dump_beasts.lua"), gather, bjson] + fdb_files)
    run([sys.executable, "-I", os.path.join(TOOLS, "gen_beasts.py"), a.scratch, bjson, os.path.join(out, "Data_Beasts.lua")])

    # 3. Compare with the files in the repository.
    before = check_summary()
    changed = False
    for name in ("Data_Nodes.lua", "Data_Beasts.lua"):
        dst = os.path.join(ROOT, name)
        if not os.path.exists(dst) or not filecmp.cmp(os.path.join(out, name), dst, shallow=False):
            changed = True
    if changed:
        for name in ("Data_Nodes.lua", "Data_Beasts.lua"):
            shutil.copyfile(os.path.join(out, name), os.path.join(ROOT, name))
        meta = ("-- Generated by tools/rebuild.py: when the data was built and from which source versions.\n"
                "local _, ns = ...\n"
                "ns.meta = { built = %s, sources = { foreverdbnet = %s, foreverdb = %s, polestar = \"main\", "
                "cmangos = \"ClassicDB_1_12_1_z2815\" } }\n") % (
            json.dumps(datetime.date.today().isoformat()), json.dumps(fdbnet_label), json.dumps("forever-db build " + fdb_build))
        open(os.path.join(ROOT, "Data_Meta.lua"), "w").write(meta)
        toc = os.path.join(ROOT, "TrepDB.toc")
        text = open(toc).read()
        if not a.version:
            a.version = bump_patch(re.search(r"(?m)^## Version: *(\S+)", text).group(1))
        open(toc, "w").write(re.sub(r"(?m)^## Version: .*$", "## Version: " + a.version, text))
        after = check_summary()   # raises if the new data doesn't load
        write_notes(a.version, before, after, fdbnet_label, "forever-db build " + fdb_build)
    print("changed=%s" % ("true" if changed else "false"))
    gh = os.environ.get("GITHUB_OUTPUT")
    if gh:
        with open(gh, "a") as f:
            f.write("changed=%s\nversion=%s\n" % ("true" if changed else "false", a.version or ""))


if __name__ == "__main__":
    main()
