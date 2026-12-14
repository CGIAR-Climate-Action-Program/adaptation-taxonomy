# Adaptation Taxonomy (Adaptation Insights)

A controlled vocabulary for describing adaptation in agriculture, from the rationale through the
strategy to the results, with the actors, sectors, evidence and barriers. It is developed by
Adaptation Insights, at the Alliance of Bioversity International and CIAT.

**Version 0.2.2-draft. This is a working draft.** Definitions are being completed, the terms have
not been validated as a whole, and the identifiers are provisional.

## Browse and search

https://cgiar-climate-action-program.github.io/adaptation-taxonomy/ : a search box on every page, a browser with the tree of each facet, and one page per term.

## What this version holds

Three vocabulary pieces of Adaptation Insights, put in one table:

| Piece | What it brings |
| --- | --- |
| Implementation keywords workbook (April 2026) | The structure: each facet is one of its sheets, with its groups. Strategies in five levels, rationale keywords, results, sector, evidence, determinants, actor types, target beneficiaries |
| Effectiveness taxonomy (September 2025) | Rationale terms with definitions, actors, outcomes, action groups, the list of crops and animals taken from ERA |
| Lists of the grey-literature extraction template (November 2026) | The lists used to code project documents, with definitions and synonyms |

Rows with the same label in the same facet are one term. In December 2026 the merge was checked:
terms of the second and third piece were placed in the structure of the first, keywords that are
the same term became synonyms, and entries that are not terms were taken out. A few terms still
sit in a group named "to be placed".

The definitions of the three pieces are kept. A term that had none received the definition of a
reference source when one defines it: the glossaries of the IPCC and of the OECD, the thesauri
AGROVOC (FAO) and NAL (USDA), then a peer-reviewed article that is highly cited. Where none
defines the term, it has a draft written for this taxonomy and marked as a draft. The names of crops and animals have no
definition. Where a term is the same concept as a term of the CGIAR Climate Taxonomy, or a close
one, the table gives that identifier.

Every decision of the check is one line of `source/first_build/decisions.csv`.

## Repository layout

| Folder or file | What it holds |
| --- | --- |
| `source/adaptation_taxonomy.csv` | The master table: one row per term. This is the file to edit |
| `source/facets.csv` | The facets, their order and their definitions |
| `source/first_build/` | `make_master.py` builds the master table from the three workbooks and then applies `decisions.csv`, the decisions of the check (placements, same-term merges, definitions added with their source, links). `verify_merge.py` checks the result against the three workbooks (nothing lost, the structure of the implementation workbook kept, the definitions of the workbooks unchanged, the published files the same as the table). Once the master table is edited by hand, the scripts are not run again |
| `build_site.R` | The one script that builds the vocabulary files and the web site from the master table |
| `templates/` | Page templates used by the build |
| `dist/` | The vocabulary files (SKOS in Turtle and JSON-LD, a CSV and an Excel file) |
| `docs/` | The web site (`docs/style.css` and `docs/site.js` are written by hand) |

To rebuild after a change to the master table: `Rscript build_site.R`.

## Contribute

Proposals to add, change or retire a term go through a [GitHub issue](https://github.com/CGIAR-Climate-Action-Program/adaptation-taxonomy/issues/new/choose).
Everyone follows the [code of conduct](CODE_OF_CONDUCT.md).

## Licence

To be decided.

## Contact

Open an [issue](https://github.com/CGIAR-Climate-Action-Program/adaptation-taxonomy/issues). Andreea Nowak, Lucy Njuguna and Lolita Muller, Alliance of
Bioversity International and CIAT.
