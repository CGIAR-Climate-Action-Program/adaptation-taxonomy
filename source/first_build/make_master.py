# Builds the first master table of the Adaptation Taxonomy (Adaptation Insights).
# It merges three vocabulary pieces into one table and keeps the structure of the implementation workbook:
#   implementation  Implementation/Keywords_implementation and effectiveness_updated_042026.xlsx   (the backbone)
#   effectiveness   Effectiveness/Taxonomy/AdaptationTaxonomy.xlsx
#   template        Grey Literature/01_Protocol/grey_lit_control_vocab.xlsx
# Reads the sheet dumps in dump/. Nothing is taken from another taxonomy.
# Then applies the decisions of the check (adaptation-taxonomy/source/first_build/decisions.csv).
# Writes adaptation-taxonomy/source/adaptation_taxonomy.csv and facets.csv, and draft/ (long table, conflicts, summary).
# Usage: python make_master.py
import csv, os, re, sys, collections

HERE = os.path.dirname(os.path.abspath(__file__))
DUMP = os.path.join(HERE, "dump")
OUT = os.path.join(HERE, "draft")
REPO = os.path.join(HERE, "adaptation-taxonomy")
os.makedirs(OUT, exist_ok=True)
os.makedirs(os.path.join(REPO, "source"), exist_ok=True)


def rd(name):
    with open(os.path.join(DUMP, name), encoding="utf-8") as fh:
        return [[c.strip() for c in r] for r in csv.reader(fh)]


def g(row, i):
    return row[i] if i < len(row) else ""


ALIAS = {"ecological restauration": "ecological restoration", "behavioral": "behavioural",
         "ecosystem based": "ecosystem-based", "garantees": "guarantees",
         "governemental instruments": "governmental instruments", "aforestation": "afforestation",
         # spelling of the source sheets corrected
         "feed subsitution": "feed substitution", "beekeping": "beekeeping", "crop productvity": "crop productivity",
         "crop susceptbility": "crop susceptibility", "water for agiculture": "water for agriculture",
         "awarness raising": "awareness raising", "agroforesty pruning": "agroforestry pruning",
         "precison agriculture": "precision agriculture", "finitech": "fintech", "improved dranaige": "improved drainage",
         "community (unespecific)": "community (unspecific)", "cephalapod": "cephalopod",
         "drought forescasting system": "drought forecasting system", "articifical cooling systems": "artificial cooling systems"}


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


def syn_cell(cell):
    """The synonyms of a cell, separated by ; or , but not inside brackets ("organization (e.g. unions, federations)" is one).
    A sign alone, such as the dash some sheets use for "none", is not a synonym."""
    out, depth, cur = [], 0, ""
    for ch in cell or "":
        depth += (ch == "(") - (ch == ")" and depth > 0)
        if ch in ";," and depth == 0:
            out.append(cur); cur = ""
        else:
            cur += ch
    out.append(cur)
    return "; ".join(x.strip() for x in out if norm(x))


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
                     synonyms=syn_cell(synonyms),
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
    if g(r, 1) == "rationale-non-climate" and mid == "generic":       # its one generic keyword sits directly under the group
        mid = ""
    add(F_RAT, [g(r, 1), mid, g(r, 4)], "", "", IMP, "rationale_why")
dic = {norm(r[0]): r for r in rd("kw__dictionary.csv")[1:]}
seen_nodes = set()
# The strategy sheet uses some words twice for two different things: once under the breeding of animals and once under
# the genetic improvement of crops, and "vaccination programs" for people and for livestock. Each keeps its own term.
TWICE = {"conventional breeding": ("conventional breeding (livestock)", "conventional breeding (crops)"),
         "genome sequencing": ("genome sequencing (livestock)", "genome sequencing (crops)"),
         "phenotyping": ("phenotyping (livestock)", "phenotyping (crops)"),
         "disease resistant": ("disease resistant breeds", "disease resistant varieties"),
         "drought resistant": ("drought resistant breeds", "drought resistant varieties"),
         "heat resistant": ("heat resistant breeds", "heat resistant varieties")}


def apart(path):
    low = [x.lower() for x in path]
    out = list(path)
    if out[-1].lower() in TWICE and any(a in low for a in ("breeding/ genetic improvement", "genetic improvement")):
        out[-1] = TWICE[out[-1].lower()][0 if "breeding/ genetic improvement" in low else 1]
    if out[-1].lower() == "vaccination programs":
        out[-1] = "vaccination programs (livestock)" if "animals" in low else "vaccination programs (people)"
    return out


for r in rd("kw__strategy_how.csv")[1:]:                              # intervention > type > action > subaction > sub subaction
    path = apart([clean(x) for x in (g(r, 2), g(r, 3), g(r, 4), g(r, 5), g(r, 6)) if x])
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
for r in rd("kw__results.csv")[1:]:                                   # "market access" is listed as infrastructure and as an economic result
    label = "market access (infrastructure)" if (g(r, 2), g(r, 3)) == ("infrastructure", "market access") else g(r, 3)
    add(F_RES, [g(r, 2), label], "", "", IMP, "results", "", f"result_level={g(r,1)}" + (f"; note={g(r,5)}" if g(r, 5) else ""))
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
for r in rd("eff__Mechanisms.csv")[1:]:                               # "process" is also a result level
    add(F_OTH, ["rationale mechanism", "process (rationale mechanism)" if r[0] == "process" else r[0]], r[1], "", EFF, "Mechanisms")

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
    # Where the term comes from. A group name counts for the piece that uses it. The template lists were themselves built
    # from the two other pieces and from additions: a term the template shares with another piece comes from that piece;
    # the template is named only for a term found nowhere else, with what its own source column says.
    pieces = {r["piece"] for r in rs}
    tsrc = {r["status"] for r in rs if r["piece"] == TPL and not r["group_only"]}
    if pieces == {TPL}:
        if "Lucy vocabulary" in tsrc:
            origin = [IMP + " (as worded in the grey-literature template)"]
        elif "Andreea taxonomy" in tsrc:
            origin = [EFF + " (as worded in the grey-literature template)"]
        elif "vocab review" in tsrc:
            origin = ["grey literature (proposed from the review of the documents)"]
        else:
            origin = [TPL + " (list of the template)"]
    else:
        origin = sorted(pieces - {TPL}, key=lambda q: PIECE_ORDER[q])
    m["origin"] = "; ".join(origin)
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


# =============== 6. the decisions of the check ===============
# source/first_build/decisions.csv holds one line per decision taken when the merge was checked: where a term goes, which
# words are the same term, which entries are not terms, the definitions added with their source, and the links to the CGIAR
# Climate Taxonomy. Columns: action, facet, term, target, text, source, note. A target written Facet::label is in another facet.
DEC = os.path.join(REPO, "source", "first_build", "decisions.csv")
CGIAR_JSON = os.path.join(HERE, "cgiar-climate-taxonomy", "source", "taxonomy_v6.json")
done = collections.Counter()
for m in merged:
    m.update(placed_by="", cgiar_id="", cgiar_term="", cgiar_match="", cgiar_published="")


def find(facet, label):
    if "::" in label:
        facet, label = label.split("::", 1)
    m = index.get((facet, norm(label)))
    if m is None:
        raise SystemExit(f"decisions.csv: no term '{label}' in facet '{facet}'")
    return m


def subtree(m):
    out, todo = [m], [m]
    while todo:
        x = todo.pop()
        for c in merged:
            if c["parent_ref"] is x:
                out.append(c); todo.append(c)
    return out


def base(o):
    return o.split(" (")[0]


if os.path.exists(DEC):
    import json
    cg = {}
    if os.path.exists(CGIAR_JSON):
        cg = {c["id"]: c for c in json.load(open(CGIAR_JSON, encoding="utf-8"))["concepts"]}
    with open(DEC, encoding="utf-8") as fh:
        decisions = [d for d in csv.DictReader(fh) if d["action"] and not d["action"].startswith("#")]
    for d in decisions:
        a, f, t = d["action"], d["facet"], d["term"]
        done[a] += 1
        if a == "resolve":                                           # a point of the first merge that is settled
            for m in merged:
                if m["facet"] == f and (t == "*" or norm(m["label"]) == norm(t)):
                    m["conflict"] = ""
            continue
        m = find(f, t)
        if a == "move":                                              # the term, with all under it, goes under the target
            tf, tl = d["target"].split("::", 1) if "::" in d["target"] else (m["facet"], d["target"])
            tgt = find(tf, tl) if tl else None
            assert tgt is None or tgt not in subtree(m), (t, d["target"])
            m["parent_ref"], m["placed_by"] = tgt, "check of December 2026"
            if tf != m["facet"]:
                for x in subtree(m):
                    del index[(x["facet"], norm(x["label"]))]
                    assert (tf, norm(x["label"])) not in index, ("already in " + tf, x["label"])
                    x["facet"] = tf
                    index[(tf, norm(x["label"]))] = x
        elif a == "merge":                                           # the two are one term: the label becomes a synonym of the target
            tgt = find(f, d["target"])
            assert tgt is not m and tgt not in subtree(m), (t, d["target"])
            for c in merged:
                if c["parent_ref"] is m:
                    c["parent_ref"] = tgt
                    c["placed_by"] = c["placed_by"] or "check of December 2026"
            syn = collections.OrderedDict((norm(x), x) for x in tgt["synonyms"].split("; ") if x)
            for x in [m["label"]] + [x for x in m["synonyms"].split("; ") if x]:
                if norm(x) != norm(tgt["label"]):
                    syn.setdefault(norm(x), x)
            tgt["synonyms"] = "; ".join(syn.values())
            if m["definition"] and not tgt["definition"]:
                tgt["definition"], tgt["definition_source"] = m["definition"], m["definition_source"]
            core = [base(o) for o in tgt["origin"].split("; ") if base(o) in (IMP, EFF)]
            more = [base(o) for o in m["origin"].split("; ") if base(o) in (IMP, EFF) and base(o) not in core]
            if more:                                                 # a term shared with one of the two workbooks comes from it
                tgt["origin"] = "; ".join(sorted(core + more, key=lambda q: PIECE_ORDER[q]))
            if m["status"] == "validated":
                tgt["status"] = "validated"
            tgt["attributes"] = "; ".join(collections.OrderedDict((x, 1) for x in (tgt["attributes"] + "; " + m["attributes"]).split("; ") if x))
            merged.remove(m); del index[(m["facet"], norm(m["label"]))]
        elif a == "drop":                                            # not a term: an option of a form, or a heading of a source sheet
            for c in merged:
                if c["parent_ref"] is m:
                    c["parent_ref"] = m["parent_ref"]
            merged.remove(m); del index[(m["facet"], norm(m["label"]))]
        elif a == "define":
            m["definition"], m["definition_source"] = d["text"], d["source"]
        elif a == "flag":                                            # a point left for a person to decide
            m["conflict"] = d["text"]
        elif a == "link":                                            # the same concept in the CGIAR Climate Taxonomy
            c = cg.get(d["target"])
            assert c is not None, ("unknown CGIAR id", d["target"])
            m.update(cgiar_id=c["id"], cgiar_term=c["term"].strip(), cgiar_match=d["text"],
                     cgiar_published="yes" if c["tagging_role"] == "Stand-alone" else "no")
        else:
            raise SystemExit("decisions.csv: unknown action " + a)
    for m in [m for m in merged if m["label"] in (H_EFF, H_TPL)]:    # a holding group with nothing left in it goes
        if not any(c["parent_ref"] is m for c in merged):
            merged.remove(m); del index[(m["facet"], norm(m["label"]))]
# A word that is a term of a facet is not also a synonym of another term of that facet: the term stands. (In the sources this
# happens when the implementation workbook has the word as a keyword and the effectiveness taxonomy lists it as a synonym.)
term_keys = {(m["facet"], norm(m["label"])) for m in merged}
syn_removed = []
for m in merged:
    keep = []
    for x in [x for x in m["synonyms"].split("; ") if x]:
        if (m["facet"], norm(x)) in term_keys and norm(x) != norm(m["label"]):
            syn_removed.append(f'{x} (was also listed under {m["label"]})')
        else:
            keep.append(x)
    m["synonyms"] = "; ".join(keep)
# A synonym listed under two terms of a facet is kept under both, as in the sources; a person has to say which term it names.
syn_twice = collections.defaultdict(set)
for m in merged:
    for x in [x for x in m["synonyms"].split("; ") if x]:
        syn_twice[(m["facet"], norm(x))].add(m["label"])
syn_twice = {k: v for k, v in syn_twice.items() if len(v) > 1}
by_label = collections.defaultdict(set)
for m in merged:
    by_label[norm(m["label"])].add(m["facet"])
cross = {k: v for k, v in by_label.items() if len(v) > 1}
for m in merged:
    m["also_in_facets"] = "; ".join(sorted(cross.get(norm(m["label"]), set()) - {m["facet"]}))


def top(m):
    while m["parent_ref"] is not None:
        m = m["parent_ref"]
    return m["label"]


def placed_by(m):
    while m is not None:
        if m["placed_by"]:
            return m["placed_by"]
        m = m["parent_ref"]
    return ""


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
    m["placed_by"] = placed_by(m) if m["placed"] == "yes" else ""
    if m["label"] in (H_EFF, H_TPL):
        m["definition"] = "Holding group: terms of this piece that have no place yet in the structure of the implementation workbook."
        m["definition_source"] = "note written when the table was built; not a definition from one of the three pieces"

COLS = ["id", "facet", "level", "parent_id", "term", "definition", "definition_source", "synonyms", "review_status", "origin",
        "placed", "placed_by", "attributes", "note", "also_in_facets", "cgiar_id", "cgiar_term", "cgiar_match", "cgiar_published"]
with open(os.path.join(REPO, "source", "adaptation_taxonomy.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, COLS, extrasaction="ignore"); w.writeheader(); w.writerows(merged)
with open(os.path.join(REPO, "source", "facets.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(["facet", "prefix", "implementation_sheet", "definition"])
    w.writerows([f for f in FACETS if cnt[f[0]]])
# the links to the CGIAR Climate Taxonomy, as a file in the folder of that taxonomy: its term pages point back to the terms here
with open(os.path.join(HERE, "cgiar-climate-taxonomy", "source", "links_adaptation_taxonomy.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(["cgiar_id", "adaptation_id", "adaptation_term", "match"])
    w.writerows(sorted([m["cgiar_id"], m["id"], m["term"], m["cgiar_match"]] for m in merged if m["cgiar_id"]))
with open(os.path.join(OUT, "conflicts_to_solve.csv"), "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, ["facet", "label", "conflict", "places", "definitions"]); w.writeheader(); w.writerows(conflicts)
open_points = [m for m in merged if m["note"]]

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
P("decisions applied: " + str(dict(done)))
P(f"points still open after the decisions: {len(open_points)}: " + "; ".join(m["facet"] + " / " + m["label"] for m in open_points[:30]))
P(f"synonyms taken out because the word is itself a term of the facet: {len(syn_removed)}: " + "; ".join(syn_removed))
P(f"synonyms listed under two terms of a facet, kept as in the sources, for a person to decide: {len(syn_twice)}: "
  + "; ".join(f"{k[1]} ({' / '.join(sorted(v))})" for k, v in sorted(syn_twice.items())))
P(f"placed in the check: {sum(1 for m in merged if m['placed_by'])}; linked to a CGIAR term: {sum(1 for m in merged if m['cgiar_id'])} "
  f"(published there: {sum(1 for m in merged if m['cgiar_published'] == 'yes')})")
P("review status: " + str(dict(collections.Counter(m["review_status"] for m in merged))))
P("levels: " + str(dict(sorted(collections.Counter(m["level"] for m in merged).items()))))
P("template lists left out as template mechanics: " + ", ".join(f"{k} ({v})" for k, v in mech_n.items()))
open(os.path.join(OUT, "summary.txt"), "w", encoding="utf-8").write("\n".join(L))
print("\n".join(L))
