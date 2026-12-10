# Builds the first master table of the Adaptation Taxonomy (Adaptation Insights).
# It merges three vocabulary pieces into one table and keeps the structure of the implementation workbook:
#   implementation  Implementation/Keywords_implementation and effectiveness_updated_042026.xlsx   (the backbone)
#   effectiveness   Effectiveness/Taxonomy/AdaptationTaxonomy.xlsx
#   template        Grey Literature/01_Protocol/grey_lit_control_vocab.xlsx
# Reads the sheet dumps in dump/ and, only to record links, master_v6.csv of the CGIAR Climate Taxonomy.
# No term and no definition is taken from the CGIAR Climate Taxonomy.
# Writes adaptation-taxonomy/source/adaptation_taxonomy.csv and facets.csv, and draft/ (long table, conflicts, summary).
# Usage: python make_master.py <path to master_v6.csv>
import csv, os, re, sys, collections

HERE = os.path.dirname(os.path.abspath(__file__))
DUMP = os.path.join(HERE, "dump")
OUT = os.path.join(HERE, "draft")
REPO = os.path.join(HERE, "adaptation-taxonomy")
MASTER = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
os.makedirs(os.path.join(REPO, "source"), exist_ok=True)


def rd(name):
    with open(os.path.join(DUMP, name), encoding="utf-8") as fh:
        return [[c.strip() for c in r] for r in csv.reader(fh)]


def g(row, i):
    return row[i] if i < len(row) else ""


ALIAS = {"ecological restauration": "ecological restoration", "behavioral": "behavioural",
         "ecosystem based": "ecosystem-based", "garantees": "guarantees",
         "governemental instruments": "governmental instruments", "aforestation": "afforestation"}


def clean(label):
    s = re.sub(r"\s+", " ", label.replace("\n", " ")).strip()
    return ALIAS.get(s.lower(), s)


def norm(label):
    s = clean(label).lower()
    s = s.replace("&", " and ").replace("/", " ").replace("-", " ").replace("‑", " ")
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    words = []
    for w in s.split(" "):
        if len(w) > 4 and w.endswith("ies"):
            w = w[:-3] + "y"
        elif len(w) > 3 and w.endswith("s") and not w.endswith("ss") and not w.endswith("us") and not w.endswith("is"):
            w = w[:-1]
        words.append(w)
    return " ".join(words)


IMP, EFF, TPL = "implementation", "effectiveness", "grey-literature template"
H_EFF = "to be placed (from the effectiveness piece)"
H_TPL = "to be placed (from the grey-literature template)"
rows, SEEN = [], set()


def add(facet, path, definition="", synonyms="", piece="", sheet="", status="", attrs="", def_source="", rank=None):
    """path = labels from the top of the facet down to the term. rank = how far the row decides the position
    (0 the implementation workbook, 1 a list that updates an implementation sheet, 2 a row waiting for a place)."""
    path = [clean(p) for p in path if p and p.strip()]
    if not path:
        return
    if rank is None:
        rank = 0 if piece == IMP else (2 if path[0] in (H_EFF, H_TPL) else 1)
    for i in range(1, len(path)):                       # a group named only as the parent of other rows becomes a term too
        if (facet, norm(path[i - 1])) not in SEEN:
            SEEN.add((facet, norm(path[i - 1])))
            rows.append(dict(facet=facet, label=path[i - 1], parent=" > ".join(path[:i - 1]), definition="", definition_source="",
                             synonyms="", piece=piece, sheet=sheet, status="", attributes="", rank=rank, group_only=True))
    SEEN.add((facet, norm(path[-1])))
    rows.append(dict(facet=facet, label=path[-1], parent=" > ".join(path[:-1]),
                     definition=re.sub(r"\s+", " ", definition).strip(), definition_source=def_source,
                     synonyms=re.sub(r"\s*[;,]\s*", "; ", synonyms).strip("; ").strip() if synonyms else "",
                     piece=piece, sheet=sheet, status=status, attributes=attrs, rank=rank, group_only=False))


def tpl(sheet):
    return rd(f"gl__{sheet}.csv")[1:]


# =============== 1. the implementation workbook, sheet by sheet: this is the structure ===============
F_PRJ, F_SCA, F_SEC, F_RAT, F_STR = "Project information", "Scale", "Sector", "Rationale", "Strategy"
F_ACT, F_BEN, F_RES, F_EVD, F_DET, F_FUN, F_OTH = "Actor type", "Target beneficiary", "Results", "Evidence", "Determinants", "Funding mechanism", "Other lists"

for r in rd("kw__general.csv")[1:]:                                   # general: project information
    values_only = g(r, 3) in ("year", "timeframe")                    # 2000-2025 is a value, not a term
    add(F_PRJ, [g(r, 3)] if values_only or not g(r, 4) else [g(r, 3), g(r, 4)],
        g(r, 5) if g(r, 3) == "evidence depth" else "", "", IMP, "general")
for r in rd("kw__scale.csv")[1:]:
    add(F_SCA, [g(r, 4)], "", "", IMP, "scale")
for r in rd("kw__sector.csv")[1:]:
    add(F_SEC, [g(r, 3), g(r, 4)], "", "", IMP, "sector", "", f"keyword_type={g(r,2)}")
for r in rd("kw__rationale_why.csv")[1:]:                             # group > generic or specific, or the subtype > keyword
    mid = g(r, 2) if g(r, 3) in ("generic", "specific") else g(r, 3)
    add(F_RAT, [g(r, 1), mid, g(r, 4)], "", "", IMP, "rationale_why")
dic = {norm(r[0]): r for r in rd("kw__dictionary.csv")[1:]}
seen_nodes = set()
for r in rd("kw__strategy_how.csv")[1:]:                              # intervention > type > action > subaction > sub subaction
    path = [clean(x) for x in (g(r, 2), g(r, 3), g(r, 4), g(r, 5), g(r, 6)) if x]
    for i in range(1, len(path) + 1):
        key = tuple(norm(p) for p in path[:i])
        leaf = (i == len(path))
        if key in seen_nodes and not leaf:
            continue
        d = ds = syn = ""
        if leaf:
            d, ds = g(r, 7), g(r, 12)
            if g(r, 11).lower().startswith("definition from gpt"):
                ds = (ds + " (definition from GPT, as noted in the workbook)").strip()
        if not d and norm(path[i - 1]) in dic:
            dd = dic[norm(path[i - 1])]
            d, syn, ds = g(dd, 2), g(dd, 3), g(dd, 4)
        if key in seen_nodes and leaf and not d:
            continue
        seen_nodes.add(key)
        add(F_STR, path[:i], d, syn, IMP, "strategy_how", "", f"location={g(r,1)}" if leaf else "", ds)
for r in rd("kw__actor_type.csv")[1:]:
    add(F_ACT, [g(r, 4)], g(r, 5), "", IMP, "actor_type")
for r in rd("kw__target_beneficiary.csv")[1:]:
    add(F_BEN, [g(r, 4)], g(r, 5), "", IMP, "target_beneficiary")
for r in rd("kw__results.csv")[1:]:
    add(F_RES, [g(r, 2), g(r, 3)], "", "", IMP, "results", "", f"result_level={g(r,1)}" + (f"; note={g(r,5)}" if g(r, 5) else ""))
for r in rd("kw__evidence.csv")[1:]:
    add(F_EVD, [g(r, 2), g(r, 3), g(r, 4)], "", "", IMP, "evidence")
cur = ""
for r in rd("kw__determinants.csv")[1:]:
    if g(r, 2):
        cur = g(r, 2)
        add(F_DET, [cur], "", "", IMP, "determinants")
    if g(r, 3):
        add(F_DET, [cur, g(r, 3)], "", "", IMP, "determinants")
for r in rd("kw__funding_mechanism.csv")[1:]:
    add(F_FUN, [g(r, 1)], "", "", IMP, "funding_mechanism")

# =============== 2. the effectiveness workbook, placed in that structure ===============
for r in rd("eff__Rationale_why_.csv")[1:]:
    dom, cat = r[0], r[2]
    attrs = f"domain={dom}; code={r[4]}; mechanism={r[8]}; temporal_profile={r[1]}"
    if dom == "climate":                                             # under the climate keyword of the same name when there is one
        add(F_RAT, ["rationale-climate", "specific", cat, r[3]], r[5], r[6], EFF, "Rationale(why)", r[11], attrs, rank=1)
    else:
        group = ("perceived benefits-" if "benefit" in dom else "stressors-") + cat
        add(F_RAT, ["rationale-non-climate", group, r[3]], r[5], r[6], EFF, "Rationale(why)", r[11], attrs, rank=1)
cur = ""
for r in rd("eff__Actions_how_.csv")[1:]:
    if g(r, 1):
        cur = g(r, 1)
        add(F_STR, [H_EFF, cur], "", "", EFF, "Actions(how)")
    if g(r, 2):
        add(F_STR, [H_EFF, cur, g(r, 2)], "", "", EFF, "Actions(how)", "", "listed as keyword of the action")
for r in rd("eff__Actors_who_.csv")[2:]:
    if not g(r, 3):
        continue
    facet = F_BEN if g(r, 1).strip() == "beneficiary" else F_ACT
    add(facet, [H_EFF, g(r, 2), g(r, 3)], g(r, 5), g(r, 6), EFF, "Actors(who)", "under revision",
        f"adaptation_role={g(r,0)}; effectiveness_role={g(r,1)}")
for r in rd("eff__Outcomes_what_.csv")[1:]:
    if not g(r, 3):
        continue
    add(F_RES, [H_EFF, g(r, 1), g(r, 2), g(r, 3)], g(r, 4), g(r, 5), EFF, "Outcomes(what)", "under revision",
        f"indicator={g(r,6)}" if g(r, 6) else "")
for r in rd("eff__Sheet1.csv"):
    if g(r, 0) == "product":
        add(F_SEC, [H_EFF, "product", g(r, 1), g(r, 2), g(r, 3)], "", "", EFF, "Sheet1 (products, from ERA)")
    else:
        add(F_SEC, [H_EFF] + [x for x in (g(r, 1), g(r, 2), g(r, 3)) if x], "", "", EFF, "Sheet1 (systems)")
for r in rd("eff__Mechanisms.csv")[1:]:
    add(F_OTH, ["rationale mechanism", r[0]], r[1], "", EFF, "Mechanisms")

# =============== 3. the lists of the grey-literature template ===============
def tpl_add(facet, sheet, prefix):
    for r in tpl(sheet):
        add(facet, prefix + [r[0]], r[1], r[2], TPL, sheet, g(r, 4), "", g(r, 4))

tpl_add(F_ACT, "actor_type", [])                                      # lists that update a sheet of the implementation workbook
tpl_add(F_BEN, "target_beneficiary", [])
tpl_add(F_SCA, "project_scale", [])
tpl_add(F_FUN, "funding_mechanism", [])
tpl_add(F_SEC, "subsector_type", [])
tpl_add(F_PRJ, "document_type", ["document type"])
tpl_add(F_PRJ, "evidence_depth", ["evidence depth"])
tpl_add(F_BEN, "GESI_groups", [H_TPL, "GESI group"])                   # lists with no sheet in the implementation workbook
tpl_add(F_EVD, "evidence_methodology", [H_TPL, "evidence methodology"])
for r in tpl("result_metric"):
    add(F_RES, [H_TPL, "result metric", r[0]], r[1], g(r, 3), TPL, "result_metric", g(r, 5), f"example_units={g(r,2)}", g(r, 5))
tpl_add(F_OTH, "adaptation_framing", ["adaptation framing"])
tpl_add(F_OTH, "GESI_approaches", ["GESI approaches"])
tpl_add(F_OTH, "result_level", ["result level"])
MECHANICS = ["budget_basis", "coordinate_type", "countries", "currency", "disaggregation", "finance_reporting_status",
             "location_type", "project_status", "qa_status", "result_direction", "text_type", "yes_no"]
mech_n = {sh: len(tpl(sh)) for sh in MECHANICS}

FIELDS = ["facet", "label", "parent", "definition", "definition_source", "synonyms", "piece", "sheet", "status", "attributes"]
with open(os.path.join(OUT, "insights_terms_long.csv"), "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, FIELDS, extrasaction="ignore"); w.writeheader(); w.writerows(r for r in rows if not r["group_only"])

# =============== 4. one term per label in a facet ===============
PIECE_ORDER = {IMP: 0, EFF: 1, TPL: 2}
groups = collections.OrderedDict()
for r in rows:
    groups.setdefault((r["facet"], norm(r["label"])), []).append(r)
merged, conflicts = [], []
for (facet, key), rs in groups.items():
    pos = sorted(rs, key=lambda r: (r["rank"], PIECE_ORDER[r["piece"]]))[0]          # the place: the implementation workbook first
    with_def = sorted([r for r in rs if r["definition"]], key=lambda r: PIECE_ORDER[r["piece"]])
    m = dict(pos)
    if with_def:
        m["definition"], m["definition_source"] = with_def[0]["definition"], with_def[0]["definition_source"]
        if not m["definition_source"]:
            m["definition_source"] = {IMP: "implementation keywords workbook", EFF: "effectiveness taxonomy", TPL: "grey-literature template"}[with_def[0]["piece"]]
    defs = collections.OrderedDict()
    for r in with_def:
        defs.setdefault(norm(r["definition"])[:80], (r["piece"], r["definition"]))
    real = [r for r in rs if not r["group_only"]] or rs
    parents = collections.OrderedDict((r["parent"], 1) for r in real if r["rank"] == pos["rank"])
    syns = collections.OrderedDict()
    for r in rs:
        for s in r["synonyms"].split("; "):
            if s and norm(s) != key:
                syns.setdefault(norm(s), s)
        if r["label"].lower() != pos["label"].lower():
            syns.setdefault(r["label"].lower(), r["label"])
    m["synonyms"] = "; ".join(syns.values())
    m["origin"] = "; ".join(sorted({r["piece"] for r in rs}, key=lambda p: PIECE_ORDER[p]))      # a group name counts for the piece that uses it
    m["status"] = "validated" if any(r["status"] == "validated" for r in rs) else ""
    m["attributes"] = "; ".join(collections.OrderedDict((a, 1) for r in rs for a in r["attributes"].split("; ") if a))
    m["conflict"] = ""
    if len(defs) > 1:
        m["conflict"] = "definitions differ between pieces"
    if len(parents) > 1:
        m["conflict"] = (m["conflict"] + "; " if m["conflict"] else "") + "listed in more than one place"
    if m["conflict"]:
        conflicts.append(dict(facet=facet, label=pos["label"], conflict=m["conflict"], places=" | ".join(p or "(top)" for p in parents),
                              definitions=" | ".join(f"[{p}] {d}" for p, d in defs.values())))
    merged.append(m)

by_label = collections.defaultdict(set)
for m in merged:
    by_label[norm(m["label"])].add(m["facet"])
cross = {k: v for k, v in by_label.items() if len(v) > 1}
for m in merged:
    m["also_in_facets"] = "; ".join(sorted(cross.get(norm(m["label"]), set()) - {m["facet"]}))

# =============== 5. hierarchy ===============
index = {(m["facet"], norm(m["label"])): m for m in merged}
for m in merged:
    m["parent_ref"] = None
    path = [p for p in m["parent"].split(" > ") if p]
    while path:
        cand = index.get((m["facet"], norm(path[-1])))
        if cand is not None and cand is not m:
            m["parent_ref"] = cand
            break
        path.pop()
n_cycles = 0
for m in merged:
    seen, p = {id(m)}, m["parent_ref"]
    while p is not None:
        if id(p) in seen:
            m["parent_ref"] = None; n_cycles += 1
            m["conflict"] = (m["conflict"] + "; " if m["conflict"] else "") + "position in the hierarchy to check"
            break
        seen.add(id(p)); p = p["parent_ref"]


def top(m):
    while m["parent_ref"] is not None:
        m = m["parent_ref"]
    return m["label"]


# =============== 6. links to the CGIAR Climate Taxonomy (the link only: no term and no definition is taken) ===============
with open(MASTER, encoding="utf-8-sig") as fh:
    master = [{k: (v or "").strip() for k, v in t.items()} for t in csv.DictReader(fh)]
m_label, m_syn = {}, {}
for t in master:
    m_label.setdefault(norm(t["Term"]), t)
    for s in t["Synonyms"].split(";"):
        if s.strip():
            m_syn.setdefault(norm(s), t)
linked = set()
for m in merged:
    k = norm(m["label"]); hit, kind = None, ""
    if m["label"] in (H_EFF, H_TPL):
        pass
    elif k in m_label:
        hit, kind = m_label[k], "same label"
    elif k in m_syn:
        hit, kind = m_syn[k], "synonym in the CGIAR taxonomy"
    else:
        for s in m["synonyms"].split("; "):
            if s and norm(s) in m_label:
                hit, kind = m_label[norm(s)], "synonym in this taxonomy"
                break
    if hit and hit["Tagging role"] != "Stand-alone":       # the CGIAR site publishes only its stand-alone terms
        hit = None
    m["cgiar_id"], m["cgiar_term"], m["cgiar_match"] = (hit["ID"], hit["Term"], kind) if hit else ("", "", "")
    if hit:
        linked.add(hit["ID"])

# =============== 7. identifiers, levels, files ===============
FACETS = [
    (F_PRJ, "PRJ", "general", "What describes a project or a document: document type and evidence depth."),
    (F_SCA, "SCA", "scale", "The scale at which a project works."),
    (F_SEC, "SEC", "sector", "The agri-food sector and its farming systems, with the keywords that name them."),
    (F_RAT, "RAT", "rationale_why", "Why adaptation takes place: climate rationale (generic and specific) and non-climate rationale (stressors and perceived benefits)."),
    (F_STR, "STR", "strategy_how", "How adaptation is done: intervention, intervention type, action, sub-action and sub-sub-action."),
    (F_ACT, "ACT", "actor_type", "Who implements or supports adaptation."),
    (F_BEN, "BEN", "target_beneficiary", "Who the adaptation is meant to benefit."),
    (F_RES, "RES", "results", "What changes: results grouped as equity, infrastructure, ecosystem, systemic, finance, technology, social and economic."),
    (F_EVD, "EVD", "evidence", "How a result is known: qualitative, quantitative and mixed evidence."),
    (F_DET, "DET", "determinants", "Barriers that influence whether adaptation happens."),
    (F_FUN, "FUN", "funding_mechanism", "How the adaptation is financed."),
    (F_OTH, "OTH", "(none)", "Lists of the other two pieces that have no sheet in the implementation workbook."),
]
PFX = {f: p for f, p, _, _ in FACETS}
cnt = collections.Counter()
for m in merged:
    cnt[m["facet"]] += 1
    m["id"] = f"AI_{PFX[m['facet']]}_{cnt[m['facet']]:04d}"
for m in merged:
    lvl, p = 1, m["parent_ref"]
    while p is not None:
        lvl += 1; p = p["parent_ref"]
    m["level"] = lvl
    m["parent_id"] = m["parent_ref"]["id"] if m["parent_ref"] is not None else ""
    m["review_status"] = "validated in the effectiveness review" if m["status"] == "validated" else "draft"
    m["term"], m["note"] = m["label"], m["conflict"]
    m["placed"] = "no" if top(m) in (H_EFF, H_TPL) else "yes"
    if m["label"] in (H_EFF, H_TPL):
        m["definition"] = "Holding group: terms of this piece that have no place yet in the structure of the implementation workbook."
        m["definition_source"] = ""

COLS = ["id", "facet", "level", "parent_id", "term", "definition", "definition_source", "synonyms", "review_status", "origin",
        "placed", "attributes", "note", "also_in_facets", "cgiar_id", "cgiar_term", "cgiar_match"]
with open(os.path.join(REPO, "source", "adaptation_taxonomy.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, COLS, extrasaction="ignore"); w.writeheader(); w.writerows(merged)
with open(os.path.join(REPO, "source", "facets.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(["facet", "prefix", "implementation_sheet", "definition"])
    w.writerows([f for f in FACETS if cnt[f[0]]])
with open(os.path.join(OUT, "conflicts_to_solve.csv"), "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, ["facet", "label", "conflict", "places", "definitions"]); w.writeheader(); w.writerows(conflicts)

# =============== 8. summary ===============
L = []
P = L.append
real = [r for r in rows if not r["group_only"]]
P(f"rows read from the three pieces: {len(real)}")
for k, v in collections.Counter(r["piece"] for r in real).items(): P(f"  {k}: {v}")
P(f"terms in the master: {len(merged)} (of which {sum(1 for m in merged if m['label'] in (H_EFF, H_TPL))} holding groups); hierarchy cycles cut: {n_cycles}")
P("")
P("facet | terms | in the implementation structure | waiting for a place | with a definition | to be filled")
for f, _, _, _ in FACETS:
    ms = [m for m in merged if m["facet"] == f]
    if ms:
        P(f"  {f} | {len(ms)} | {sum(1 for m in ms if m['placed']=='yes')} | {sum(1 for m in ms if m['placed']=='no')} | {sum(1 for m in ms if m['definition'])} | {sum(1 for m in ms if not m['definition'])}")
P(f"  ALL | {len(merged)} | {sum(1 for m in merged if m['placed']=='yes')} | {sum(1 for m in merged if m['placed']=='no')} | {sum(1 for m in merged if m['definition'])} | {sum(1 for m in merged if not m['definition'])}")
P("")
P("terms by origin: " + str(dict(collections.Counter(m["origin"] for m in merged))))
P("definitions by source piece: " + str(dict(collections.Counter(
    ("GPT, as noted in the workbook" if "GPT" in m["definition_source"] else m["origin"].split("; ")[0] if m["definition"] else "none") for m in merged))))
nd = [m for m in merged if not m["definition"]]
P(f"without a definition: {len(nd)}; of which ERA products (sheet of crops and animals): {sum(1 for m in nd if 'products' in m['sheet'])}")
P(f"conflicts to solve: {len(conflicts)} ({sum(1 for x in conflicts if 'definitions differ' in x['conflict'])} with definitions that differ, "
  f"{sum(1 for x in conflicts if 'more than one place' in x['conflict'])} listed in more than one place); labels used in more than one facet: {len(cross)}")
P(f"terms with a link to a CGIAR Climate Taxonomy term: {sum(1 for m in merged if m['cgiar_id'])} ({len(linked)} distinct CGIAR terms): "
  + str(dict(collections.Counter(m['cgiar_match'] for m in merged if m['cgiar_id']))))
P("review status: " + str(dict(collections.Counter(m["review_status"] for m in merged))))
P("levels: " + str(dict(sorted(collections.Counter(m["level"] for m in merged).items()))))
P("template lists left out as template mechanics: " + ", ".join(f"{k} ({v})" for k, v in mech_n.items()))
open(os.path.join(OUT, "summary.txt"), "w", encoding="utf-8").write("\n".join(L))
print("\n".join(L))
