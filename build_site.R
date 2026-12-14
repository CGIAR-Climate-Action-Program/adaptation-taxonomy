# build_site.R
# Publishes the Adaptation Taxonomy (Adaptation Insights) as a draft vocabulary.
# Reads source/adaptation_taxonomy.csv and source/facets.csv, writes dist/ (Turtle, JSON-LD, CSV) and docs/ (the site).
# Run from this folder:   Rscript build_site.R

library(dplyr); library(purrr); library(tidyr); library(stringr); library(readr); library(jsonlite); library(glue)

# 0. Settings ---------------------------------------------------------------------------------
ORG        <- "CGIAR-Climate-Action-Program"                           # the GitHub organization
BASE_IRI   <- paste0("https://", str_to_lower(ORG), ".github.io/adaptation-taxonomy/")   # provisional
REPO       <- paste0("https://github.com/", ORG, "/adaptation-taxonomy")
CGIAR_TERMS <- "https://cgiar-climate-action-program.github.io/cgiar-climate-taxonomy/terms/"   # pages of the terms the CGIAR Climate Taxonomy publishes
VERSION    <- "0.2.2-draft"
STATUS     <- "working draft"
TITLE      <- "Adaptation Taxonomy"
CUSTODIAN  <- "Adaptation Insights (Andreea Nowak, Lucy Njuguna, Lolita Muller), Alliance of Bioversity International and CIAT"
PUBLISHED  <- "2026-12-14"
UPDATED    <- "2026-12-14"                                             # last change to the vocabulary itself; change by hand
BANNER     <- "Working draft, not final. Definitions are being completed and the terms have not been validated as a whole. Identifiers are provisional."
REVIEW     <- c("validated in the effectiveness review" = "Marked validated in the effectiveness taxonomy (rationale terms, September 2025).",
                "draft"                                 = "Taken from one of the three vocabulary pieces, with its definition from the source named on the page. Not validated.")
SCHEME    <- paste0(BASE_IRI, "scheme")
term_iri  <- function(id) paste0(BASE_IRI, "terms/", id)

# 1. Read the taxonomy ------------------------------------------------------------------------
src <- read_csv("source/adaptation_taxonomy.csv", show_col_types = FALSE, col_types = cols(.default = col_character()), na = character())
split_list <- function(x) map(str_split(x, ";\\s*"), \(v) v[nzchar(v)])
concepts <- src |> transmute(
  id, term, synonyms = split_list(synonyms), facet, level = as.integer(level), parent_id = na_if(parent_id, ""),
  definition, source = definition_source, review = review_status, origin, placed, attributes = split_list(attributes), note,
  also = also_in_facets, placed_by, cgiar_id, cgiar_term, cgiar_match, cgiar_published)
stopifnot(!anyDuplicated(concepts$id), all(is.na(concepts$parent_id) | concepts$parent_id %in% concepts$id), all(concepts$review %in% names(REVIEW)))
children <- concepts |> filter(!is.na(parent_id)) |> summarise(kids = list(id), .by = parent_id)
facets   <- read_csv("source/facets.csv", show_col_types = FALSE) |>
  transmute(facet, facet_def = definition, slug = str_to_lower(facet) |> str_replace_all("[^a-z0-9]+", "-"))
stopifnot(all(concepts$facet %in% facets$facet))
# order of display: the pathway (why, how, who, what changes, how we know), then what describes the context and the project
PATHWAY_FACETS <- c("Rationale", "Strategy", "Actor type", "Target beneficiary", "Results", "Evidence")
CONTEXT_FACETS <- c("Determinants", "Sector", "Scale", "Funding mechanism", "Project information", "Other lists")
facets <- facets[match(intersect(c(PATHWAY_FACETS, CONTEXT_FACETS, facets$facet), facets$facet), facets$facet), ]
cat(glue("Read {nrow(concepts)} terms in {nrow(facets)} facets; {sum(!nzchar(concepts$definition))} have no definition\n"))

# 2. Turtle -----------------------------------------------------------------------------------
esc <- function(x) x |> str_replace_all(fixed("\\"), "\\\\") |> str_replace_all(fixed('"'), '\\"') |> str_squish()
lit <- function(x) glue('"{esc(x)}"@en')
opt <- function(pred, values) if (length(values)) glue("{pred} {paste(values, collapse = ' , ')}") else character(0)

prefixes <- glue('
@prefix skos:    <http://www.w3.org/2004/02/skos/core#> .
@prefix dcterms: <http://purl.org/dc/terms/> .
@prefix owl:     <http://www.w3.org/2002/07/owl#> .
@prefix rdfs:    <http://www.w3.org/2000/01/rdf-schema#> .
@prefix xsd:     <http://www.w3.org/2001/XMLSchema#> .
@prefix at:      <{BASE_IRI}terms/> .
@prefix ai:      <{BASE_IRI}properties/> .
')
scheme_ttl <- glue('
<{SCHEME}> a skos:ConceptScheme ;
    dcterms:title {lit(TITLE)} ;
    dcterms:description {lit("Controlled vocabulary for describing adaptation in agriculture, from the rationale through the strategy to the results, with the actors, sectors, evidence and barriers. Built from three vocabulary pieces of Adaptation Insights, on the structure of the implementation keywords workbook.")} ;
    dcterms:creator {lit(CUSTODIAN)} ;
    dcterms:modified "{UPDATED}"^^xsd:date ;
    owl:versionInfo "{VERSION}" ;
    skos:note {lit(glue("Status: {STATUS}. {BANNER}"))} .
')
# the link to the CGIAR Climate Taxonomy: its identifier always; its address only when the term is published there
cgiar_prop <- function(match) if (match == "same concept") "skos:exactMatch" else "skos:closeMatch"
concept_ttl <- function(id, term, synonyms, facet, parent_id, definition, source, review, origin, attributes, note, cgiar_id, cgiar_match, cgiar_published, ...) {
  kids <- children$kids[match(id, children$parent_id)][[1]]
  body <- c(
    "a skos:Concept", glue("skos:inScheme <{SCHEME}>"), glue('skos:notation "{id}"'),
    glue("skos:prefLabel {lit(term)}"),
    opt("skos:altLabel", lit(synonyms)),
    if (nzchar(definition)) glue("skos:definition {lit(definition)}"),
    if (nzchar(source)) glue('dcterms:source "{esc(source)}"'),
    if (is.na(parent_id)) glue("skos:topConceptOf <{SCHEME}>") else glue("skos:broader at:{parent_id}"),
    opt("skos:narrower", glue("at:{kids}")),
    if (nzchar(note)) glue("skos:editorialNote {lit(paste('To solve:', note))}"),
    glue('ai:reviewStatus "{review}"'),
    opt("ai:origin", glue('"{esc(str_split_1(origin, "; "))}"')),
    opt("ai:attribute", glue('"{esc(attributes)}"')),
    if (nzchar(cgiar_id)) glue('ai:cgiarClimateTaxonomyId "{cgiar_id}"'),
    if (nzchar(cgiar_id)) glue('ai:cgiarClimateTaxonomyMatch "{cgiar_match}"'),
    if (cgiar_published == "yes") glue("{cgiar_prop(cgiar_match)} <{CGIAR_TERMS}{cgiar_id}>")
  )
  paste0("at:", id, " ", paste(body, collapse = " ;\n    "), " .\n")
}
concepts_ttl <- pmap_chr(concepts, concept_ttl)
collections_ttl <- pmap_chr(facets, \(facet, facet_def, slug) glue('
at:facet-{slug} a skos:Collection ;
    skos:inScheme <{SCHEME}> ;
    skos:prefLabel {lit(facet)} ;
    skos:definition {lit(facet_def)} ;
    skos:member {paste0("at:", concepts$id[concepts$facet == facet], collapse = " , ")} .
'))
properties_ttl <- c(
  glue('ai:reviewStatus a owl:DatatypeProperty ; rdfs:label "review status"@en ; rdfs:comment {lit(paste0(names(REVIEW), ": ", REVIEW, collapse = " "))} .'),
  glue('ai:origin a owl:DatatypeProperty ; rdfs:label "origin"@en ; rdfs:comment {lit("Where the term comes from: the implementation keywords workbook, the effectiveness taxonomy, or the grey-literature work (a list of the extraction template, or a term proposed from the review of the documents).")} .'),
  glue('ai:attribute a owl:DatatypeProperty ; rdfs:label "attribute"@en ; rdfs:comment {lit("A detail carried over from the source sheet, written name=value (for example location=on farm).")} .'),
  glue('ai:cgiarClimateTaxonomyId a owl:DatatypeProperty ; rdfs:label "CGIAR Climate Taxonomy identifier"@en ; rdfs:comment {lit("Identifier of the same or a close concept in the CGIAR Climate Taxonomy.")} .'),
  glue('ai:cgiarClimateTaxonomyMatch a owl:DatatypeProperty ; rdfs:label "CGIAR Climate Taxonomy match"@en ; rdfs:comment {lit("same concept, or close concept (broader, narrower, or the same thing at another place of the pathway).")} .'))
dir.create("dist", showWarnings = FALSE)
write_lines(c(prefixes, scheme_ttl, properties_ttl, collections_ttl, concepts_ttl), "dist/adaptation-taxonomy.ttl")

# 3. JSON-LD -----------------------------------------------------------------------------------
iri_prop <- function(x) list("@id" = x, "@type" = "@id")
plain    <- function(x) list("@id" = x, "@language" = NULL)
context <- list("@language" = "en", skos = "http://www.w3.org/2004/02/skos/core#", dcterms = "http://purl.org/dc/terms/",
  owl = "http://www.w3.org/2002/07/owl#", rdfs = "http://www.w3.org/2000/01/rdf-schema#",
  at = paste0(BASE_IRI, "terms/"), ai = paste0(BASE_IRI, "properties/"), id = "@id", type = "@type",
  prefLabel = "skos:prefLabel", altLabel = "skos:altLabel", definition = "skos:definition", editorialNote = "skos:editorialNote", note = "skos:note",
  notation = plain("skos:notation"), source = plain("dcterms:source"), inScheme = iri_prop("skos:inScheme"),
  topConceptOf = iri_prop("skos:topConceptOf"), broader = iri_prop("skos:broader"), narrower = iri_prop("skos:narrower"),
  member = iri_prop("skos:member"), exactMatch = iri_prop("skos:exactMatch"), closeMatch = iri_prop("skos:closeMatch"),
  reviewStatus = plain("ai:reviewStatus"), origin = plain("ai:origin"), attribute = plain("ai:attribute"),
  cgiarClimateTaxonomyId = plain("ai:cgiarClimateTaxonomyId"), cgiarClimateTaxonomyMatch = plain("ai:cgiarClimateTaxonomyMatch"))
concept_json <- function(id, term, synonyms, facet, parent_id, definition, source, review, origin, attributes, note, cgiar_id, cgiar_match, cgiar_published, ...) {
  kids <- children$kids[match(id, children$parent_id)][[1]]
  x <- compact(list(
    id = paste0("at:", id), type = "skos:Concept", inScheme = SCHEME, notation = id, prefLabel = term,
    altLabel = if (length(synonyms)) I(synonyms), definition = if (nzchar(definition)) definition, source = if (nzchar(source)) source,
    topConceptOf = if (is.na(parent_id)) SCHEME, broader = if (!is.na(parent_id)) paste0("at:", parent_id),
    narrower = if (length(kids)) I(paste0("at:", kids)),
    editorialNote = if (nzchar(note)) paste("To solve:", note),
    reviewStatus = review, origin = I(str_split_1(origin, "; ")), attribute = if (length(attributes)) I(attributes),
    cgiarClimateTaxonomyId = if (nzchar(cgiar_id)) cgiar_id, cgiarClimateTaxonomyMatch = if (nzchar(cgiar_id)) cgiar_match))
  if (cgiar_published == "yes") x[[str_remove(cgiar_prop(cgiar_match), "skos:")]] <- paste0(CGIAR_TERMS, cgiar_id)
  x
}
graph <- c(
  list(list(id = SCHEME, type = "skos:ConceptScheme", "dcterms:title" = TITLE, "dcterms:creator" = CUSTODIAN,
            "owl:versionInfo" = VERSION, "dcterms:modified" = UPDATED, note = paste("Status:", STATUS))),
  pmap(facets, \(facet, facet_def, slug) list(id = paste0("at:facet-", slug), type = "skos:Collection", prefLabel = facet,
                                              definition = facet_def, member = I(paste0("at:", concepts$id[concepts$facet == facet])))),
  pmap(concepts, concept_json))
write_json(list("@context" = context, "@graph" = graph), "dist/adaptation-taxonomy.jsonld", auto_unbox = TRUE, pretty = TRUE, null = "null")

# 4. Flat CSV -----------------------------------------------------------------------------------
concepts |>
  transmute(id, iri = term_iri(id), term, synonyms = map_chr(synonyms, paste, collapse = "; "), facet, level, parent_id,
            definition, definition_source = source, review_status = review, origin, placed, placed_by,
            attributes = map_chr(attributes, paste, collapse = "; "), to_solve = note, also_in_facets = also,
            cgiar_id, cgiar_term, cgiar_match, cgiar_published, version = VERSION) |>
  write_csv("dist/adaptation-taxonomy.csv", na = "")

# 4b. The same table as an Excel file, for reading and review: readable headings, and the path of each term from the top of its facet
path_of <- function(id) { p <- concepts$parent_id[match(id, concepts$id)]; out <- character()
  while (!is.na(p)) { out <- c(concepts$term[match(p, concepts$id)], out); p <- concepts$parent_id[match(p, concepts$id)] }
  paste(out, collapse = " > ") }
xl_terms <- concepts |>
  transmute(ID = id, Facet = facet, Level = level, `Broader terms, from the top` = map_chr(id, path_of), Term = term, Definition = definition,
            `Definition source` = source, Synonyms = map_chr(synonyms, paste, collapse = "; "), `Review status` = review, `Comes from` = origin,
            `Placed in the structure` = placed, `Placed by` = placed_by, Details = map_chr(attributes, paste, collapse = "; "), `To solve` = note,
            `Same label also in` = also, `CGIAR Climate Taxonomy ID` = cgiar_id, `CGIAR Climate Taxonomy term` = cgiar_term, `CGIAR match` = cgiar_match,
            Address = term_iri(id))
xl_about <- tibble(Item = c("Vocabulary", "Version", "Published", "Status", "Address", "Terms", "With a definition", "Sheets", "Read first"),
                   Value = c(TITLE, VERSION, PUBLISHED, "Working draft, not final. Definitions are being completed and the terms have not been validated as a whole. Identifiers are provisional.",
                             BASE_IRI, as.character(nrow(concepts)), as.character(sum(nzchar(concepts$definition))),
                             "Terms: one row per term. Facets: the twelve facets with their definition.",
                             "This file is written by the build from source/adaptation_taxonomy.csv. Do not correct it by hand: propose the change on the Contribute page of the site, or tell the custodian."))
xl_facets <- facets |> left_join(count(concepts, facet, name = "Terms"), by = "facet") |> transmute(Facet = facet, Terms, Definition = facet_def)
# writexl, not openxlsx: openxlsx 4.2.8 writes a file that Excel opens and Python (pandas, openpyxl) refuses
writexl::write_xlsx(list(Terms = xl_terms, Facets = xl_facets, About = xl_about), "dist/adaptation-taxonomy.xlsx", format_headers = TRUE)
cat("Wrote dist/adaptation-taxonomy.ttl, .jsonld, .csv and .xlsx\n")

# 5. Site ---------------------------------------------------------------------------------------
# A calm layout (a band under the header, one search box,
# few things on a page, facets closed until opened). docs/style.css and docs/site.js are written by hand.
h <- function(x) x |> str_replace_all("&", "&amp;") |> str_replace_all("<", "&lt;") |> str_replace_all(">", "&gt;")
by_label <- function(ids) ids[order(str_to_lower(concepts$term[match(ids, concepts$id)]))]
link <- function(ids) glue('<a href="{ids}.html">{h(concepts$term[match(ids, concepts$id)])}</a>')
links <- function(ids) if (length(ids)) paste(link(ids), collapse = ", ") else "none"
mrow <- function(k, v) glue("<tr><th>{k}</th><td>{v}</td></tr>")
change_url <- function(id, term) paste0(REPO, "/issues/new?template=change-term.yml&title=", URLencode(paste0("[Change] ", id, " ", term), reserved = TRUE), "&term_id=", id)
facet_slug <- function(f) coalesce(facets$slug[match(f, facets$facet)], "")

# the stylesheet and the script are linked with a stamp that changes when they change, so a browser never shows an old look
ASSET_V <- str_sub(paste0(tools::md5sum("docs/style.css"), tools::md5sum("docs/site.js")), 1, 8)
PAGE <- read_file("templates/page.html")
NAV  <- c(browse = "Browse", downloads = "Downloads", releases = "Releases", contribute = "Contribute", about = "About")
nav_html  <- function(pageid, depth) paste0('<a href="', depth, names(NAV), '.html"', if_else(names(NAV) == pageid, ' class="on"', ""), ">", NAV, "</a>", collapse = "")
band_html <- function(title, sub = "", crumbs = "") glue('<section class="band"><div class="wrap">{crumbs}<h1>{title}</h1>{if (nzchar(sub)) paste0("<p>", sub, "</p>") else ""}</div></section>')
page <- function(title, body, depth = "", pageid = "", band = band_html(h(title))) glue(PAGE, .open = "<<", .close = ">>")
template <- function(file) glue(read_file(file.path("templates", file)), .open = "<<", .close = ">>", .envir = globalenv())

# 5a. Data for the search box (read by docs/site.js)
dir.create("docs/data", showWarnings = FALSE, recursive = TRUE)
write_json(list(version = VERSION,
                concepts = pmap(list(concepts$id, concepts$term, concepts$synonyms, concepts$facet), \(id, t, s, f) compact(list(id = id, t = t, s = if (length(s)) I(s), f = f))),
                retired = list()), "docs/data/terms.json", auto_unbox = TRUE, null = "null")

# 5b. One page per term: the definition first, then the buttons, then a table of the term's details
term_band <- function(id, title, facet) {
  anc <- character(); p <- concepts$parent_id[concepts$id == id]
  while (length(p) && !is.na(p)) { anc <- c(p, anc); p <- concepts$parent_id[concepts$id == p] }
  crumbs <- paste(c(glue('<a href="../browse.html#facet-{facet_slug(facet)}">{h(facet)}</a>'),
                    if (length(anc)) glue('<a href="{anc}.html">{h(concepts$term[match(anc, concepts$id)])}</a>')), collapse = " › ")
  band_html(h(title), crumbs = glue('<div class="crumbs">{crumbs}</div>'))
}
unlink("docs/terms", recursive = TRUE); dir.create("docs/terms", showWarnings = FALSE, recursive = TRUE)
pwalk(concepts, function(id, term, synonyms, facet, level, parent_id, definition, source, review, origin, placed, attributes, note, also, placed_by, cgiar_id, cgiar_term, cgiar_match, cgiar_published) {
  kids <- by_label(children$kids[match(id, children$parent_id)][[1]])
  cgiar_name <- if (cgiar_published == "yes") paste0('<a href="', CGIAR_TERMS, cgiar_id, '.html">', h(cgiar_term), "</a>") else h(cgiar_term)
  cgiar_cell <- paste0(cgiar_name, " <code>", cgiar_id, '</code> <span class="src">', cgiar_match,
                       if (cgiar_published == "yes") "" else "; the term is not on the published site of that taxonomy", "</span>")
  # the definition is a field of the table like the others, with its source under it; addresses in the source are links
  src_html <- str_replace_all(h(if (nzchar(source)) source else "not recorded"), "(https?://[^\\s)<;]*[^\\s)<;.,])", '<a href="\\1">\\1</a>')
  def_cell <- if (nzchar(definition)) paste0(h(definition), '<div class="src">Source: ', src_html, "</div>") else '<span class="src">To be filled.</span>'
  rows <- c(
    mrow("ID", glue("<code>{id}</code>")),
    mrow("Address", glue('<a href="{term_iri(id)}">{term_iri(id)}</a><button class="copy" data-copy="{term_iri(id)}">Copy</button>')),
    mrow("Definition", def_cell),
    mrow("Synonyms", if (length(synonyms)) h(paste(synonyms, collapse = ", ")) else "none"),
    mrow("Facet", glue('<a href="../browse.html#facet-{facet_slug(facet)}">{h(facet)}</a>')),
    mrow("Broader", if (is.na(parent_id)) "Top term of the facet" else link(parent_id)),
    mrow("Narrower", links(kids)),
    mrow("Review status", glue('<span class="status{if (review == names(REVIEW)[1]) " ext" else ""}">{review}</span> <span class="src">{h(REVIEW[[review]])}</span>')),
    mrow("Comes from", h(str_replace_all(origin, "; ", ", "))),
    if (placed == "no") mrow("Place", "Not placed yet in the structure of the implementation workbook.")
    else if (nzchar(placed_by)) mrow("Place", glue("Placed here in the {placed_by}, to confirm.")),
    if (length(attributes)) mrow("Details", paste(h(str_replace(attributes, "=", ": ")), collapse = "<br>")),
    if (nzchar(also)) mrow("Same label also in", h(also)),
    if (nzchar(note)) mrow("To solve", glue('<span class="status">{h(note)}</span>')),
    if (nzchar(cgiar_id)) mrow("CGIAR Climate Taxonomy", cgiar_cell)
  )
  body <- glue('<div class="actions"><a class="btn primary" href="../browse.html#{id}">Show in the tree</a><a class="btn" href="{change_url(id, term)}">Propose a change</a><a class="btn" href="../downloads.html">Download the vocabulary</a></div>
<table class="meta">{paste(rows, collapse = "\n")}</table>
<script type="application/ld+json">{toJSON(list("@context" = context, "@graph" = list(concept_json(id, term, synonyms, facet, parent_id, definition, source, review, origin, attributes, note, cgiar_id, cgiar_match, cgiar_published))), auto_unbox = TRUE, null = "null")}</script>')
  write_file(page(term, body, "../", "browse", term_band(id, term, facet)), glue("docs/terms/{id}.html"))
})

# 5c. Values the main pages show
# the home page: the destinations as one bar in five parts. Browse is filled; each part takes its colour of the scale
# when pointed at, so that moving along the bar shows the scale from dark to light (the pathway is on the browse page)
acts <- tribble(~href, ~title, ~text,
  "browse.html",     "Browse",         glue("All {nrow(facets)} facets and their terms, as a tree"),
  "downloads.html",  "Download",       "SKOS (Turtle, JSON-LD) and a spreadsheet",
  "contribute.html", "Propose a term", "Add, change or retire a term",
  "releases.html",   "Release notes",  "What changed in each version",
  "about.html",      "About",          "What this draft holds and what is still to do") |>
  mutate(c = c("#254262", "#1c7088", "#149DA5", "#51E4BA", "#8CF1A3"),        # the colour each part takes when pointed at: the four colours of the site, dark to light, with one step between the first two
         t = c("#ffffff", "#ffffff", "#0f2438", "#14283d", "#14283d"),        # its title on that colour
         d = c("#cbdbe9", "#d5e9ee", "#0f2438", "#1c3a50", "#1c3a50"))        # its description on that colour
home_acts <- paste0('<a href="', acts$href, '"', if_else(seq_len(nrow(acts)) == 1, ' class="on"', ""), ' style="--c:', acts$c, ";--t:", acts$t, ";--d:", acts$d,
                    '"><span class="t">', acts$title, '</span><span class="d">', acts$text, "</span></a>", collapse = "")
examples <- paste0(glue('<a href="terms/{ids}.html">{h(concepts$term[match(ids, concepts$id)])}</a>',
                        ids = concepts$id[match(c("drought", "agroforestry", "early warning systems", "smallholder farmer", "food security"), str_to_lower(concepts$term))] |> discard(is.na)), collapse = " · ")
review_defs <- paste0('<tr><td><span class="status', if_else(names(REVIEW) == names(REVIEW)[1], " ext", ""), '">', names(REVIEW), "</span></td><td>", h(REVIEW), '</td><td class="num">', map_int(names(REVIEW), \(r) sum(concepts$review == r)), "</td></tr>", collapse = "")
state <- concepts |> summarise(n = n(), wait = sum(placed == "no"), def = sum(nzchar(definition)), tbf = sum(!nzchar(definition)), .by = facet)
state <- state[match(facets$facet, state$facet), ]
state <- bind_rows(state, summarise(state, facet = "All", across(c(n, wait, def, tbf), sum)))
state_rows <- paste0("<tr><td>", h(state$facet), '</td><td class="num">', state$n, '</td><td class="num">', state$wait, '</td><td class="num">', state$def, '</td><td class="num">', state$tbf, "</td></tr>", collapse = "")

is_hold <- function(ids) str_starts(concepts$term[match(ids, concepts$id)], "to be placed")
tree_order <- function(ids) ids[order(is_hold(ids), str_to_lower(concepts$term[match(ids, concepts$id)]))]
tree <- function(ids) {
  if (!length(ids)) return("")
  has_kids <- ids %in% children$parent_id
  items <- map_chr(tree_order(ids), function(i) {
    kids <- children$kids[match(i, children$parent_id)][[1]]
    cls <- if (is_hold(i)) ' class="hold"' else ""
    a <- glue('<a href="terms/{i}.html" data-id="{i}"{cls}>{h(concepts$term[match(i, concepts$id)])}</a>')
    if (length(kids)) glue('<li><details><summary>{a}<span class="n">{length(kids)}</span></summary>{tree(kids)}</details></li>') else glue("<li>{a}</li>")
  })
  paste0(if (!any(has_kids) && length(ids) > 10) '<ul class="ends">' else "<ul>", paste(items, collapse = ""), "</ul>")
}
facet_card <- function(f) {
  k <- match(f, facets$facet)
  glue('<details class="facet" id="facet-{facets$slug[k]}"><summary><span class="fname">{h(f)}</span><span class="fdef">{h(facets$facet_def[k])}</span></summary><div class="tree">{tree(concepts$id[concepts$facet == f & is.na(concepts$parent_id)])}</div></details>')
}
# the facets of the pathway are shown as steps: a question, a point on a line that runs down the page, and the facet
PATHWAY_Q <- c("Rationale" = "Why", "Strategy" = "How", "Actor type" = "Who", "Target beneficiary" = "For whom", "Results" = "What changes", "Evidence" = "How we know")
step <- function(f) glue('<div class="step"><span class="q">{PATHWAY_Q[[f]]}</span><span class="node"></span>{facet_card(f)}</div>')
browse_tree <- paste0(
  '<h2 class="sec">The adaptation pathway</h2><div class="steps">', paste(map_chr(intersect(PATHWAY_FACETS, facets$facet), step), collapse = ""), "</div>",
  '<h2 class="sec">Context and project</h2>', paste(map_chr(setdiff(facets$facet, PATHWAY_FACETS), facet_card), collapse = ""))

downloads <- tribble(~file, ~format, ~what,
  "adaptation-taxonomy.ttl",    "SKOS, Turtle",  "The whole vocabulary: terms, labels, synonyms, definitions and sources, hierarchy and facets.",
  "adaptation-taxonomy.jsonld", "SKOS, JSON-LD", "The same content as the Turtle file, for programs that read JSON.",
  "adaptation-taxonomy.csv",    "CSV",           "One row per term, for programs and spreadsheets. Columns below.",
  "adaptation-taxonomy.xlsx",   "Excel",         "One row per term with readable headings and the path of each term from the top of its facet, for reading and review.")
download_rows <- paste0('<tr><td><a href="dist/', downloads$file, '">', downloads$file, "</a></td><td>", downloads$format, "</td><td>", downloads$what,
                        '</td><td class="num">', round(file.size(file.path("dist", downloads$file)) / 1024), " KB</td></tr>", collapse = "")
csv_cols <- tribble(~col, ~meaning,
  "id", "Identifier, for example AI_RAT_0001. Provisional in this draft.", "iri", "Web address of the term.", "term", "Preferred label.",
  "synonyms", "Other words for the same term, separated by semicolons.", "facet", "The facet the term belongs to.", "level", "Depth in the hierarchy (1 = top term).",
  "parent_id", "Broader term.", "definition", "Definition. Empty when it is still to be filled.", "definition_source", "Where the definition comes from.",
  "review_status", "See the About page.", "origin", "The vocabulary piece or pieces the term comes from.",
  "placed", "no when the term has no place yet in the structure of the implementation workbook.",
  "placed_by", "Filled when the term was placed in the check of December 2026 and not by the implementation workbook itself.",
  "attributes", "Details carried over from the source sheet, written name=value.", "to_solve", "A point left for a person to decide.",
  "also_in_facets", "Other facets where the same label is used.",
  "cgiar_id", "Identifier of the same or a close concept in the CGIAR Climate Taxonomy, when there is one.", "cgiar_term", "Its label there.",
  "cgiar_match", "same concept or close concept.", "cgiar_published", "yes when that term is on the published site of the CGIAR Climate Taxonomy.",
  "version", "Version of the vocabulary.")
csv_rows <- paste0("<tr><td><code>", csv_cols$col, "</code></td><td>", h(csv_cols$meaning), "</td></tr>", collapse = "")

forms <- tribble(~file, ~name, ~what,
  "term-request.yml", "New term",        "A term the taxonomy does not have yet.",
  "add-synonym.yml",  "Synonym",         "Another word for an existing term.",
  "change-term.yml",  "Change a term",   "A definition, a label or a position to correct.",
  "retire-term.yml",  "Retire a term",   "A term that should leave, or merge into another.",
  "report-error.yml", "Report an error", "A mistake in the data, a page or a download.")
# the same bar as on the home page: the first part is filled, each part takes its colour when pointed at
form_bar <- paste0('<a href="', REPO, "/issues/new?template=", forms$file, '"', if_else(seq_len(nrow(forms)) == 1, ' class="on"', ""),
                   ' style="--c:', acts$c, ";--t:", acts$t, ";--d:", acts$d, '"><span class="t">', forms$name, '</span><span class="d">', forms$what, "</span></a>", collapse = "")
n_drafted <- sum(str_starts(concepts$source, "Drafted")); n_thes <- sum(str_detect(concepts$source, "^AGROVOC|^NAL Thesaurus"))
n_gloss <- sum(str_detect(concepts$source, "^IPCC|^OECD")); n_paper <- sum(str_detect(concepts$source, "Peer-reviewed article"))
release_rows <- glue('<section class="release"><h2>{VERSION}</h2><p class="src">Published {PUBLISHED}</p><p>The merge of the three pieces was checked against the source workbooks, row by row and cell by cell: every row of the sources is a term, a synonym or left out by a written decision, and the definitions of the workbooks are unchanged. The check found faults in the synonyms of ten terms, now corrected: a word that is itself a term of the facet is no longer listed as a synonym of another term (food shortage, hunger, windstorm, non-governmental organization, bilateral development agency, think tank, equity), a dash was stored as a synonym of two terms, and synonyms with a list in brackets were cut at the commas. No term was added or removed and no identifier changed. The vocabulary can now also be downloaded as an Excel file. {nrow(concepts)} terms, {sum(!nzchar(concepts$definition))} without a definition.</p></section>
<section class="release"><h2>0.2.1-draft</h2><p class="src">Published 2026-12-14</p><p>The definitions drafted for version 0.2.0 were looked up in reference sources, and a draft was replaced each time one of them defines the term: the glossaries of the IPCC and of the OECD, the thesauri AGROVOC (FAO) and NAL (USDA), then peer-reviewed articles that are highly cited. 29 definitions now come from the IPCC or the OECD, 264 from AGROVOC or the NAL Thesaurus and 6 from articles; 225 remain drafts. The page of each term names the entry or the article. 1616 terms, 264 without a definition.</p></section>
<section class="release"><h2>0.2.0-draft</h2><p class="src">Published 2026-12-14</p><p>The merge was checked. Terms of the effectiveness taxonomy and of the template lists were placed in the structure of the implementation workbook (302 terms carry the mark of this check; 29 still wait for a place). Keywords that are the same term became synonyms, and entries that are not terms were taken out. Definitions were added to terms that had none: 243 taken from AGROVOC (FAO) or the NAL Thesaurus (USDA), 268 drafted and marked as drafts. 193 terms carry the identifier of the same or a close concept in the CGIAR Climate Taxonomy. Identifiers were renumbered. 1616 terms, 277 without a definition.</p></section>
<section class="release"><h2>0.1.0-draft</h2><p class="src">Published 2026-12-10</p><p>First version in one table: the implementation keywords workbook, the effectiveness taxonomy and the lists of the grey-literature template, merged on the structure of the implementation workbook. 1,698 terms, 864 without a definition.</p></section>')

# 5d. Write the main pages
hero <- glue('<section class="hero"><div class="wrap"><h1>{h(TITLE)}</h1><p>A controlled vocabulary for describing adaptation in agriculture, from the rationale through the strategy to the results.</p></div></section>')
write_file(page("Home", template("index.html"), "", "home", hero), "docs/index.html")
write_file(page("Browse", template("browse.html"), "", "browse", band_html("Browse the taxonomy")), "docs/browse.html")
write_file(page("Downloads", template("downloads.html"), "", "downloads", band_html("Downloads")), "docs/downloads.html")
write_file(page("Releases", template("releases.html"), "", "releases", band_html("Releases")), "docs/releases.html")
write_file(page("Contribute", template("contribute.html"), "", "contribute", band_html("Contribute")), "docs/contribute.html")
write_file(page("About", template("about.html"), "", "about", band_html("About the taxonomy")), "docs/about.html")
invisible(file.create("docs/.nojekyll"))
dir.create("docs/dist", showWarnings = FALSE)
file.copy(list.files("dist", full.names = TRUE), "docs/dist", overwrite = TRUE) |> invisible()
cat(glue("Wrote {nrow(concepts)} term pages, 6 main pages and docs/data/terms.json\n"))
