# Checks the merged table of the Adaptation Taxonomy against the three source workbooks. Run it from the folder of make_master.py:
#   python -X utf8 verify_merge.py
# Changes nothing but what
# make_master.py rewrites on every run (the same files with the same content). Prints the result of each check.
import collections, contextlib, csv, io, json, os, runpy
D = os.path.dirname(os.path.abspath(__file__))   # the folder that holds make_master.py, dump/ and adaptation-taxonomy/
with contextlib.redirect_stdout(io.StringIO()):
    ns = runpy.run_path(os.path.join(D, "make_master.py"))
rows, norm, decisions, groups = ns["rows"], ns["norm"], ns["decisions"], ns["groups"]
IMP, EFF, TPL, H = ns["IMP"], ns["EFF"], ns["TPL"], (ns["H_EFF"], ns["H_TPL"])
M = list(csv.DictReader(open(D + r"\adaptation-taxonomy\source\adaptation_taxonomy.csv", encoding="utf-8")))
by_id = {m["id"]: m for m in M}
ok = lambda b: "ok  " if b else "FAIL"
problems = 0


def report(name, bad, show=8):
    global problems
    problems += bool(bad)
    print(f"{ok(not bad)} {name}" + (f": {len(bad)}" if bad else ""))
    for b in list(bad)[:show]:
        print("       ", b)


print("A. The table itself:", len(M), "terms")
report("identifiers are unique", [k for k, n in collections.Counter(m["id"] for m in M).items() if n > 1])
report("no two terms with the same name in a facet", [k for k, n in collections.Counter((m["facet"], norm(m["term"])) for m in M).items() if n > 1])
report("every term has a name", [m["id"] for m in M if not m["term"].strip()])
report("every broader term exists and is in the same facet", [m["id"] for m in M if m["parent_id"] and (m["parent_id"] not in by_id or by_id[m["parent_id"]]["facet"] != m["facet"])])
bad = []
for m in M:
    seen, p, depth = {m["id"]}, m["parent_id"], 1
    while p:
        if p in seen:
            bad.append(m["id"]); break
        seen.add(p); depth += 1; p = by_id[p]["parent_id"]
    else:
        if str(depth) != m["level"]:
            bad.append((m["id"], "level", m["level"], "depth", depth))
report("no loop in the hierarchy, and the level is the depth", bad)
terms = {(m["facet"], norm(m["term"])): m for m in M}
syn_of = collections.defaultdict(list)
for m in M:
    for s in [s for s in m["synonyms"].split("; ") if s]:
        syn_of[(m["facet"], norm(s))].append(m)
report("no synonym that is also a term of the same facet", [f'{k[0]}: "{k[1]}" is a term and a synonym of "{v[0]["term"]}"' for k, v in syn_of.items() if k in terms and terms[k] is not v[0]])
two = [f'{k[0]}: "{k[1]}" under ' + " and ".join(x["term"] for x in v) for k, v in syn_of.items() if len({x["id"] for x in v}) > 1]
print(f"note a synonym listed under two terms of a facet in the sources, kept under both, for a person to decide: {len(two)}")
for t in two: print("       ", t)

print("\nB. Nothing lost: every row of the three sources is a term, a synonym, or left out by a written decision")
any_term = collections.defaultdict(list)
for m in M:
    any_term[norm(m["term"])].append(m)
    for s in [s for s in m["synonyms"].split("; ") if s]:
        any_term[norm(s)].append(m)
dropped = {(d["facet"], norm(d["term"])) for d in decisions if d["action"] == "drop"}
src = collections.Counter(); state = collections.Counter(); lost = []
for r in rows:
    if r["label"] in H:
        continue
    k = (r["facet"], norm(r["label"]))
    src[r["piece"]] += 1
    if k in terms or k in syn_of:
        state[(r["piece"], "term or synonym, same facet")] += 1
    elif norm(r["label"]) in any_term:
        state[(r["piece"], "term or synonym, moved to another facet")] += 1
    elif k in dropped:
        state[(r["piece"], "left out by a decision")] += 1
    else:
        lost.append((r["piece"], r["sheet"], r["facet"], r["label"]))
for p in (IMP, EFF, TPL):
    print(f"     {p}: {src[p]} rows ->", {s: n for (q, s), n in state.items() if q == p})
report("no source row unaccounted for", lost, 20)
n_groups = len([k for k in groups if k[1] not in (norm(H[0]), norm(H[1]))])
acts = collections.Counter(d["action"] for d in decisions)
left_h = sum(1 for m in M if m["term"] in H)
print(f"     count: {n_groups} distinct names in the sources - {acts['merge']} merged as synonyms - {acts['drop']} left out + {left_h} holding groups = "
      f"{n_groups - acts['merge'] - acts['drop'] + left_h}; the table has {len(M)}")
report("the count adds up", [] if n_groups - acts["merge"] - acts["drop"] + left_h == len(M) else ["difference"])

print("\nC. The structure of the implementation workbook is kept")
named = {(d["facet"], norm(d["term"])) for d in decisions if d["action"] in ("move", "merge", "drop")}
named |= {(d["facet"], norm(d["target"].split("::")[-1])) for d in decisions if d["action"] == "merge"}
same = moved_by_decision = 0; other = []
first_place = {}
for r in rows:
    if r["piece"] == IMP and not r["group_only"]:
        first_place.setdefault((r["facet"], norm(r["label"])), r)
for k, r in first_place.items():
    want = [p for p in r["parent"].split(" > ") if p]
    want = norm(want[-1]) if want else ""
    m = terms.get(k) or (syn_of[k][0] if k in syn_of else None)
    if m is None:
        continue                                                      # left out by a decision, counted in B
    if k not in terms:                                                # became a synonym: its place is the place of the term it joined
        moved_by_decision += 1; continue
    have = norm(by_id[m["parent_id"]]["term"]) if m["parent_id"] else ""
    if want == k[1]:                                                 # listed under its own name in the workbook: a top term
        want = ""
    if have == want or (want and by_id.get(m["parent_id"]) and want in [norm(s) for s in by_id[m["parent_id"]]["synonyms"].split("; ") if s]):
        same += 1
    elif k in named or (r["facet"], want) in named:
        moved_by_decision += 1
    else:
        other.append(f'{r["facet"]} / {r["label"]}: workbook under "{r["parent"] or "(top)"}", table under "{by_id[m["parent_id"]]["term"] if m["parent_id"] else "(top)"}"')
print(f"     {len(first_place)} terms of the workbook: {same} under the same group as in the workbook, {moved_by_decision} changed by a written decision (merge or move)")
report("no term of the workbook under another group without a decision", other, 20)

print("\nD. Lucy's sheets read cell by cell, without the merge script")
COLS = {"general": [3, 4], "scale": [4], "sector": [3, 4], "rationale_why": [1, 2, 3, 4], "strategy_how": [2, 3, 4, 5, 6], "actor_type": [4],
        "target_beneficiary": [4], "results": [2, 3], "evidence": [2, 3, 4], "determinants": [2, 3], "funding_mechanism": [1]}
drop_any = {norm(d["term"]) for d in decisions if d["action"] in ("drop", "merge")}
ALIAS = ns["ALIAS"]; missing = []; cells = 0
for sheet, cols in COLS.items():
    data = list(csv.reader(open(os.path.join(D, "dump", f"kw__{sheet}.csv"), encoding="utf-8")))
    head = data[0]
    for r in data[1:]:
        for c in cols:
            v = r[c].strip() if c < len(r) else ""
            if not v or (sheet == "general" and c == 4 and r[3].strip() in ("year", "timeframe")):
                continue
            cells += 1
            n = norm(v)
            if n not in any_term and n not in drop_any and not any(n == norm(a) for a in ALIAS):
                # words used twice in the strategy sheet were split into two terms (breeding of animals / of crops ...)
                if not any(t.startswith(n + " ") for t in any_term):
                    missing.append((sheet, head[c] if c < len(head) else c, v))
print(f"     {cells} filled cells in the term columns of the 11 sheets")
report("every cell is a term or a synonym of the table, or left out by a decision", sorted(set(missing)), 25)

print("\nE. Definitions of the workbooks are kept as they are")
changed = []
defined = {(d["facet"], norm(d["term"])) for d in decisions if d["action"] == "define"}
n_def = 0
for (facet, key), rs in groups.items():
    wd = sorted([r for r in rs if r["definition"]], key=lambda r: {IMP: 0, EFF: 1, TPL: 2}[r["piece"]])
    m = terms.get((facet, key))
    if not wd or m is None:
        continue
    n_def += 1
    if m["definition"] != wd[0]["definition"] and (facet, key) not in defined:
        changed.append(f'{facet} / {m["term"]}')
print(f"     {n_def} terms had a definition in a source workbook")
report("each of them still has that definition (the implementation workbook first, then effectiveness, then the template)", changed, 15)

print("\nF. The published files match the table")
dist = list(csv.DictReader(open(D + r"\adaptation-taxonomy\dist\adaptation-taxonomy.csv", encoding="utf-8-sig")))
pages = [f for f in os.listdir(D + r"\adaptation-taxonomy\docs\terms") if f.endswith(".html")]
tj = json.load(open(D + r"\adaptation-taxonomy\docs\data\terms.json", encoding="utf-8"))["concepts"]
report("download file, term pages and search data have the same terms",
       [] if {x["id"] for x in dist} == set(by_id) == {p[:-5] for p in pages} == {x["id"] for x in tj} else [(len(dist), len(pages), len(tj), len(M))])
print("\n" + ("ALL CHECKS PASSED" if not problems else f"{problems} CHECK(S) WITH FINDINGS"))
