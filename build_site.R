# build_site.R
# Publishes the Adaptation Taxonomy (Adaptation Insights) as a draft vocabulary.
# Reads source/adaptation_taxonomy.csv and source/facets.csv, writes dist/ (Turtle, JSON-LD, CSV) and docs/ (the site).
# Same steps as build_fair.R of the CGIAR Climate Taxonomy repository, with the fields of this vocabulary and its own page design.
# Run from this folder:   Rscript build_site.R

library(dplyr); library(purrr); library(tidyr); library(stringr); library(readr); library(jsonlite); library(glue)

# 0. Settings ---------------------------------------------------------------------------------
ORG        <- "CGIAR-Climate-Action-Program"                           # the GitHub organization
BASE_IRI   <- paste0("https://", str_to_lower(ORG), ".github.io/adaptation-taxonomy/")   # provisional
REPO       <- paste0("https://github.com/", ORG, "/adaptation-taxonomy")
CGIAR_SITE <- "https://cgiar-climate-action-program.github.io/cgiar-climate-taxonomy/"   # where the CGIAR Climate Taxonomy is served
VERSION    <- "0.1.0-draft"
STATUS     <- "working draft"
TITLE      <- "Adaptation Taxonomy"
CUSTODIAN  <- "Adaptation Insights (Andreea Nowak, Lucy Njuguna, Lolita Muller), Alliance of Bioversity International and CIAT"
PUBLISHED  <- "2026-12-10"
UPDATED    <- "2026-12-10"                                             # last change to the vocabulary itself; change by hand
BANNER     <- "Working draft, not final. Definitions are being completed and the terms have not been validated as a whole. Identifiers are provisional."
REVIEW     <- c("validated in the effectiveness review" = "Marked validated in the effectiveness taxonomy (rationale terms, September 2025).",
                "draft"                                 = "Taken from one of the three vocabulary pieces. Not validated.")
SCHEME    <- paste0(BASE_IRI, "scheme")
term_iri  <- function(id) paste0(BASE_IRI, "terms/", id)
cgiar_iri <- function(id) paste0(CGIAR_SITE, "terms/", id)

# 1. Read the taxonomy ------------------------------------------------------------------------
src <- read_csv("source/adaptation_taxonomy.csv", show_col_types = FALSE, col_types = cols(.default = col_character()), na = character())
split_list <- function(x) map(str_split(x, ";\\s*"), \(v) v[nzchar(v)])
concepts <- src |> transmute(
  id, term, synonyms = split_list(synonyms), facet, level = as.integer(level), parent_id = na_if(parent_id, ""),
  definition, source = definition_source, review = review_status, origin, placed, attributes = split_list(attributes), note,
  also = also_in_facets, cgiar_id, cgiar_term, cgiar_match)
stopifnot(!anyDuplicated(concepts$id), all(is.na(concepts$parent_id) | concepts$parent_id %in% concepts$id), all(concepts$review %in% names(REVIEW)))
children <- concepts |> filter(!is.na(parent_id)) |> summarise(kids = list(id), .by = parent_id)
facets   <- read_csv("source/facets.csv", show_col_types = FALSE) |>
  transmute(facet, facet_def = definition, slug = str_to_lower(facet) |> str_replace_all("[^a-z0-9]+", "-"))
stopifnot(all(concepts$facet %in% facets$facet))
cat(glue("Read {nrow(concepts)} terms in {nrow(facets)} facets; {sum(!nzchar(concepts$definition))} have no definition\n"))

# 2. Turtle -----------------------------------------------------------------------------------
esc <- function(x) x |> str_replace_all(fixed("\\"), "\\\\") |> str_replace_all(fixed('"'), '\\"') |> str_squish()
lit <- function(x) glue('"{esc(x)}"@en')
opt <- function(pred, values) if (length(values)) glue("{pred} {paste(values, collapse = ' , ')}") else character(0)
match_prop <- function(kind) "skos:closeMatch"      # links were found by comparing labels; none is confirmed as an exact match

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
    skos:note {lit(glue("Status: {STATUS}. {BANNER}"))} ;
    rdfs:seeAlso <{CGIAR_SITE}> .
')
concept_ttl <- function(id, term, synonyms, facet, parent_id, definition, source, review, origin, attributes, note, cgiar_id, cgiar_match, ...) {
  kids <- children$kids[match(id, children$parent_id)][[1]]
  body <- c(
    "a skos:Concept", glue("skos:inScheme <{SCHEME}>"), glue('skos:notation "{id}"'),
    glue("skos:prefLabel {lit(term)}"),
    opt("skos:altLabel", lit(synonyms)),
    if (nzchar(definition)) glue("skos:definition {lit(definition)}"),
    if (nzchar(source)) glue('dcterms:source "{esc(source)}"'),
    if (is.na(parent_id)) glue("skos:topConceptOf <{SCHEME}>") else glue("skos:broader at:{parent_id}"),
    opt("skos:narrower", glue("at:{kids}")),
    if (nzchar(cgiar_id)) glue("{match_prop(cgiar_match)} <{cgiar_iri(cgiar_id)}>"),
    if (nzchar(note)) glue("skos:editorialNote {lit(paste('To solve:', note))}"),
    glue('ai:reviewStatus "{review}"'),
    opt("ai:origin", glue('"{esc(str_split_1(origin, "; "))}"')),
    opt("ai:attribute", glue('"{esc(attributes)}"'))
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
  glue('ai:origin a owl:DatatypeProperty ; rdfs:label "origin"@en ; rdfs:comment {lit("The vocabulary piece or pieces the term comes from: implementation, effectiveness, grey-literature template.")} .'),
  glue('ai:attribute a owl:DatatypeProperty ; rdfs:label "attribute"@en ; rdfs:comment {lit("A detail carried over from the source sheet, written name=value (for example location=on farm).")} .'))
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
  member = iri_prop("skos:member"), closeMatch = iri_prop("skos:closeMatch"), exactMatch = iri_prop("skos:exactMatch"),
  reviewStatus = plain("ai:reviewStatus"), origin = plain("ai:origin"), attribute = plain("ai:attribute"))
concept_json <- function(id, term, synonyms, facet, parent_id, definition, source, review, origin, attributes, note, cgiar_id, cgiar_match, ...) {
  kids <- children$kids[match(id, children$parent_id)][[1]]
  x <- compact(list(
    id = paste0("at:", id), type = "skos:Concept", inScheme = SCHEME, notation = id, prefLabel = term,
    altLabel = if (length(synonyms)) I(synonyms), definition = if (nzchar(definition)) definition, source = if (nzchar(source)) source,
    topConceptOf = if (is.na(parent_id)) SCHEME, broader = if (!is.na(parent_id)) paste0("at:", parent_id),
    narrower = if (length(kids)) I(paste0("at:", kids)),
    editorialNote = if (nzchar(note)) paste("To solve:", note),
    reviewStatus = review, origin = I(str_split_1(origin, "; ")), attribute = if (length(attributes)) I(attributes)))
  if (nzchar(cgiar_id)) x[[str_remove(match_prop(cgiar_match), "skos:")]] <- cgiar_iri(cgiar_id)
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
            definition, definition_source = source, review_status = review, origin, placed,
            attributes = map_chr(attributes, paste, collapse = "; "), to_solve = note, also_in_facets = also,
            cgiar_id, cgiar_term, cgiar_match, cgiar_iri = if_else(nzchar(cgiar_id), cgiar_iri(cgiar_id), ""), version = VERSION) |>
  write_csv("dist/adaptation-taxonomy.csv", na = "")
cat("Wrote dist/adaptation-taxonomy.ttl, .jsonld and .csv\n")

# 5. Site ---------------------------------------------------------------------------------------
# Same functions as the CGIAR Climate Taxonomy site (search on every page, browse tree, one page per term, downloads,
# releases, proposal forms) with its own look, so that the two sites are not taken for one another.
# docs/style.css and docs/site.js are written by hand.
h <- function(x) x |> str_replace_all("&", "&amp;") |> str_replace_all("<", "&lt;") |> str_replace_all(">", "&gt;")
by_label <- function(ids) ids[order(str_to_lower(concepts$term[match(ids, concepts$id)]))]
link <- function(ids) glue('<a href="{ids}.html">{h(concepts$term[match(ids, concepts$id)])}</a>')
blk  <- function(title, html, class = "") glue('<section class="blk{class}"><h2>{title}</h2>{html}</section>')
change_url <- function(id, term) paste0(REPO, "/issues/new?template=change-term.yml&title=", URLencode(paste0("[Change] ", id, " ", term), reserved = TRUE), "&term_id=", id)
facets$no <- sprintf("%02d", seq_len(nrow(facets)))
facet_slug <- function(f) coalesce(facets$slug[match(f, facets$facet)], "")
TBF <- '<p><span class="tbf">To be filled</span></p>'

PAGE <- read_file("templates/page.html")
NAV  <- c(browse = "Browse", downloads = "Downloads", releases = "Releases", contribute = "Contribute", about = "About")
nav_html  <- function(pageid, depth) paste0('<a href="', depth, names(NAV), '.html"', if_else(names(NAV) == pageid, ' class="on"', ""), ">", NAV, "</a>", collapse = "")
band_html <- function(title, sub = "", crumbs = "") glue('<div class="title"><div class="in">{crumbs}<h1>{title}</h1>{if (nzchar(sub)) paste0("<p>", sub, "</p>") else ""}</div></div>')
page <- function(title, body, depth = "", pageid = "", band = band_html(h(title))) glue(PAGE, .open = "<<", .close = ">>")
template <- function(file) glue(read_file(file.path("templates", file)), .open = "<<", .close = ">>", .envir = globalenv())

# 5a. Data for the search box (read by docs/site.js)
dir.create("docs/data", showWarnings = FALSE, recursive = TRUE)
write_json(list(version = VERSION,
                concepts = pmap(list(concepts$id, concepts$term, concepts$synonyms, concepts$facet), \(id, t, s, f) compact(list(id = id, t = t, s = if (length(s)) I(s), f = f))),
                retired = list()), "docs/data/terms.json", auto_unbox = TRUE, null = "null")

# 5b. One page per term: the text on the left, a box with the identifier and the status on the right
term_band <- function(id, title, facet) {
  anc <- character(); p <- concepts$parent_id[concepts$id == id]
  while (length(p) && !is.na(p)) { anc <- c(p, anc); p <- concepts$parent_id[concepts$id == p] }
  crumbs <- paste(c(glue('<a href="../browse.html#facet-{facet_slug(facet)}">{h(facet)}</a>'),
                    if (length(anc)) glue('<a href="{anc}.html">{h(concepts$term[match(anc, concepts$id)])}</a>')), collapse = " / ")
  band_html(h(title), crumbs = glue('<div class="crumbs">{crumbs}</div>'))
}
unlink("docs/terms", recursive = TRUE); dir.create("docs/terms", showWarnings = FALSE, recursive = TRUE)
pwalk(concepts, function(id, term, synonyms, facet, level, parent_id, definition, source, review, origin, placed, attributes, note, also, cgiar_id, cgiar_term, cgiar_match) {
  kids <- by_label(children$kids[match(id, children$parent_id)][[1]])
  main <- c(
    blk("Definition", if (nzchar(definition)) glue('<p class="deftext">{h(definition)}</p><p class="src">Source: {if (nzchar(source)) h(source) else "not recorded"}</p>') else TBF),
    blk("Synonyms", glue("<p>{if (length(synonyms)) h(paste(synonyms, collapse = ', ')) else 'None recorded.'}</p>")),
    blk("Broader term", glue("<p>{if (is.na(parent_id)) 'None: this is a top term of the facet.' else link(parent_id)}</p>")),
    if (length(kids)) blk(glue("Narrower terms ({length(kids)})"), paste0('<ul class="cols">', paste0("<li>", link(kids), "</li>", collapse = ""), "</ul>")),
    if (length(attributes)) blk("Details from the source sheet", paste0("<p>", paste(h(str_replace(attributes, "=", ": ")), collapse = "<br>"), "</p>")),
    if (nzchar(also)) blk("Same label in another facet", glue("<p>{h(also)}</p>")),
    if (nzchar(note)) blk("To solve", glue("<p>{h(str_to_sentence(note))}.</p>"), " warn"),
    if (nzchar(cgiar_id)) blk("CGIAR Climate Taxonomy", glue('<p><a href="{cgiar_iri(cgiar_id)}">{h(cgiar_term)}</a> <code>{cgiar_id}</code></p><p class="src">Link found by comparing labels ({h(cgiar_match)}), not checked.</p>'))
  )
  side <- glue('<dl><dt>Identifier</dt><dd><code>{id}</code></dd>
<dt>Facet</dt><dd><a href="../browse.html#facet-{facet_slug(facet)}">{h(facet)}</a></dd>
<dt>Review status</dt><dd><span class="status{if (review == names(REVIEW)[1]) " ext" else ""}">{review}</span></dd>
<dt>Comes from</dt><dd>{h(str_replace_all(origin, "; ", ", "))}</dd>
{if (placed == "no") "<dt>Place</dt><dd>Not placed yet in the structure of the implementation workbook.</dd>" else ""}
<dt>Address</dt><dd class="addr">{term_iri(id)}<button class="copy" data-copy="{term_iri(id)}">Copy</button></dd></dl>
<a class="btn solid" href="../browse.html#{id}">Show in the tree</a><a class="btn" href="{change_url(id, term)}">Propose a change</a><a class="btn" href="../downloads.html">Download the vocabulary</a>')
  body <- glue('<div class="term"><div class="tmain">{paste(main, collapse = "\n")}</div><aside class="tside">{side}</aside></div>
<script type="application/ld+json">{toJSON(list("@context" = context, "@graph" = list(concept_json(id, term, synonyms, facet, parent_id, definition, source, review, origin, attributes, note, cgiar_id, cgiar_match))), auto_unbox = TRUE, null = "null")}</script>')
  write_file(page(term, body, "../", "browse", term_band(id, term, facet)), glue("docs/terms/{id}.html"))
})

# 5c. Values the main pages show
n_facet <- map_int(facets$facet, \(f) sum(concepts$facet == f))
home_tiles <- paste0('<a class="tile" href="browse.html#facet-', facets$slug, '"><span class="no">', facets$no, '</span><span class="tn">', h(facets$facet),
                     '</span><span class="td">', h(facets$facet_def), '</span><span class="tc">', n_facet, " terms</span></a>", collapse = "")
ways <- tribble(~href, ~title, ~text,
  "browse.html",     "Browse the terms",  "Every facet and its terms, as a tree.",
  "downloads.html",  "Download",          "The whole vocabulary as SKOS (Turtle, JSON-LD) and as a spreadsheet.",
  "contribute.html", "Propose a term",    "Add, change or retire a term, or report an error.",
  "releases.html",   "Release notes",     "What changed in each version.",
  "about.html",      "About this draft",  "What it holds, where it comes from and what is still to do.")
home_ways <- paste0('<li><a href="', ways$href, '">', ways$title, "</a><span>", ways$text, "</span></li>", collapse = "")
examples <- paste0(glue('<a href="terms/{ids}.html">{h(concepts$term[match(ids, concepts$id)])}</a>',
                        ids = concepts$id[match(c("drought", "agroforestry", "early warning systems", "smallholder farmer", "food security"), str_to_lower(concepts$term))] |> discard(is.na)), collapse = ", ")
review_defs <- paste0('<tr><td><span class="status', if_else(names(REVIEW) == names(REVIEW)[1], " ext", ""), '">', names(REVIEW), "</span></td><td>", h(REVIEW), '</td><td class="num">', map_int(names(REVIEW), \(r) sum(concepts$review == r)), "</td></tr>", collapse = "")
state <- concepts |> summarise(n = n(), wait = sum(placed == "no"), def = sum(nzchar(definition)), tbf = sum(!nzchar(definition)), .by = facet)
state <- state[match(facets$facet, state$facet), ]
state <- bind_rows(state, summarise(state, facet = "All", across(c(n, wait, def, tbf), sum)))
state_rows <- paste0("<tr><td>", h(state$facet), '</td><td class="num">', state$n, '</td><td class="num">', state$wait, '</td><td class="num">', state$def, '</td><td class="num">', state$tbf, "</td></tr>", collapse = "")
n_linked <- sum(nzchar(concepts$cgiar_id))

tree <- function(ids) {
  if (!length(ids)) return("")
  items <- map_chr(by_label(ids), function(i) {
    kids <- children$kids[match(i, children$parent_id)][[1]]; k <- match(i, concepts$id)
    a <- glue('<a href="terms/{i}.html" data-id="{i}">{h(concepts$term[k])}</a>{if (nzchar(concepts$definition[k])) "" else "<span class=\\"tbf-mark\\" title=\\"No definition yet\\">○</span>"}')
    if (length(kids)) glue('<li><details><summary>{a}</summary>{tree(kids)}</details></li>') else glue("<li>{a}</li>")
  })
  paste0("<ul>", paste(items, collapse = ""), "</ul>")
}
browse_index <- paste0('<a href="#facet-', facets$slug, '"><span class="no">', facets$no, "</span>", h(facets$facet), '<span class="ct">', n_facet, "</span></a>", collapse = "")
browse_tree <- paste(pmap_chr(list(facets$facet, facets$slug, facets$facet_def, facets$no), \(f, s, d, no) {
  glue('<details class="facet" id="facet-{s}"><summary><span class="no">{no}</span><span class="fname">{h(f)}</span><span class="fdef">{h(d)}</span></summary><div class="tree">{tree(concepts$id[concepts$facet == f & is.na(concepts$parent_id)])}</div></details>')
}), collapse = "")

downloads <- tribble(~file, ~format, ~what,
  "adaptation-taxonomy.ttl",    "SKOS, Turtle",  "The whole vocabulary: terms, labels, synonyms, definitions and sources, hierarchy, facets, and the link to the CGIAR Climate Taxonomy term where one was found.",
  "adaptation-taxonomy.jsonld", "SKOS, JSON-LD", "The same content as the Turtle file, for programs that read JSON.",
  "adaptation-taxonomy.csv",    "CSV",           "One row per term, for spreadsheets. Columns below.")
download_rows <- paste0('<tr><td><a href="dist/', downloads$file, '">', downloads$file, "</a></td><td>", downloads$format, "</td><td>", downloads$what,
                        '</td><td class="num">', round(file.size(file.path("dist", downloads$file)) / 1024), " KB</td></tr>", collapse = "")
csv_cols <- tribble(~col, ~meaning,
  "id", "Identifier, for example AI_RAT_0001. Provisional in this draft.", "iri", "Web address of the term.", "term", "Preferred label.",
  "synonyms", "Other words for the same term, separated by semicolons.", "facet", "The facet the term belongs to.", "level", "Depth in the hierarchy (1 = top term).",
  "parent_id", "Broader term.", "definition", "Definition. Empty when it is still to be filled.", "definition_source", "Where the definition comes from.",
  "review_status", "See the About page.", "origin", "The vocabulary piece or pieces the term comes from.",
  "placed", "no when the term has no place yet in the structure of the implementation workbook.",
  "attributes", "Details carried over from the source sheet, written name=value.", "to_solve", "A point the merge could not settle (definitions that differ, a term listed in more than one place).",
  "also_in_facets", "Other facets where the same label is used.", "cgiar_id", "Identifier of the term with the same label in the CGIAR Climate Taxonomy, when there is one.",
  "cgiar_term", "Its label there.", "cgiar_match", "How the link was found.", "cgiar_iri", "Web address of the CGIAR term.", "version", "Version of the vocabulary.")
csv_rows <- paste0("<tr><td><code>", csv_cols$col, "</code></td><td>", h(csv_cols$meaning), "</td></tr>", collapse = "")

forms <- tribble(~file, ~name, ~what,
  "term-request.yml", "New term",        "A term the taxonomy does not have yet.",
  "add-synonym.yml",  "Synonym",         "Another word for an existing term.",
  "change-term.yml",  "Change a term",   "A definition, a label or a position to correct.",
  "retire-term.yml",  "Retire a term",   "A term that should leave, or merge into another.",
  "report-error.yml", "Report an error", "A mistake in the data, a page or a download.")
form_rows <- paste0('<li><a href="', REPO, "/issues/new?template=", forms$file, '">', forms$name, "</a><span>", forms$what, "</span></li>", collapse = "")
release_rows <- glue('<section class="release"><h2>{VERSION}</h2><p class="src">{PUBLISHED}</p><p>First version in one table: the implementation keywords workbook, the effectiveness taxonomy and the lists of the grey-literature template, merged on the structure of the implementation workbook. {nrow(concepts)} terms, {sum(!nzchar(concepts$definition))} without a definition.</p></section>')

# 5d. Write the main pages
write_file(page("Home", template("index.html"), "", "home", ""), "docs/index.html")
write_file(page("Browse", template("browse.html"), "", "browse", band_html("Browse the taxonomy")), "docs/browse.html")
write_file(page("Downloads", template("downloads.html"), "", "downloads", band_html("Downloads")), "docs/downloads.html")
write_file(page("Releases", template("releases.html"), "", "releases", band_html("Releases")), "docs/releases.html")
write_file(page("Contribute", template("contribute.html"), "", "contribute", band_html("Contribute")), "docs/contribute.html")
write_file(page("About", template("about.html"), "", "about", band_html("About the taxonomy")), "docs/about.html")
invisible(file.create("docs/.nojekyll"))
dir.create("docs/dist", showWarnings = FALSE)
file.copy(list.files("dist", full.names = TRUE), "docs/dist", overwrite = TRUE) |> invisible()
cat(glue("Wrote {nrow(concepts)} term pages, 6 main pages and docs/data/terms.json\n"))
