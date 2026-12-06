import re
def rows(path, table):
    """Yield tuples of values from INSERT INTO `table` statements (MySQL dump)."""
    prefix = "INSERT INTO `%s`" % table
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if not line.startswith(prefix):
                continue
            s = line[line.index("VALUES") + 6:]
            i, n = 0, len(s)
            while i < n:
                if s[i] != "(":
                    i += 1; continue
                i += 1; vals = []; cur = []; inq = False
                while i < n:
                    ch = s[i]
                    if inq:
                        if ch == "\\": cur.append(s[i + 1]); i += 2; continue
                        if ch == "'":
                            if i + 1 < n and s[i + 1] == "'": cur.append("'"); i += 2; continue
                            inq = False; i += 1; continue
                        cur.append(ch); i += 1; continue
                    if ch == "'": inq = True; i += 1; continue
                    if ch == ",": vals.append("".join(cur)); cur = []; i += 1; continue
                    if ch == ")": vals.append("".join(cur)); i += 1; break
                    cur.append(ch); i += 1
                yield vals
