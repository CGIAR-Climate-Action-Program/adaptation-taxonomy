# Adaptation Taxonomy (Adaptation Insights)

A controlled vocabulary for describing adaptation in agriculture, from the rationale through the
strategy to the results, with the actors, sectors, evidence and barriers. It is developed by
Adaptation Insights, at the Alliance of Bioversity International and CIAT.

**Version 0.1.0-draft. This is a working draft.** Definitions are being completed, the terms have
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

Rows with the same label in the same facet were merged into one term. A term of the second or
third piece that has no place in the structure of the first sits in a group named "to be placed".
No definition was written for this version: every definition comes from one of the three pieces,
and a term without one is marked "To be filled". The points the merge could not settle are listed
in `source/first_build/conflicts_to_solve.csv` and shown on the term pages.

## Link with the CGIAR Climate Taxonomy

The [CGIAR Climate Taxonomy](https://cgiar-climate-action-program.github.io/cgiar-climate-taxonomy/)
is a separate vocabulary with its own identifiers. Nothing in this vocabulary is taken from it. A
term that has the same label as a term published there carries a link to it; the links were found
by comparing labels and have not been checked one by one.

## Repository layout

| Folder or file | What it holds |
| --- | --- |
| `source/adaptation_taxonomy.csv` | The master table: one row per term. This is the file to edit |
| `source/facets.csv` | The facets, their order and their definitions |
| `source/first_build/` | The script that built the first master table from the three workbooks, and the list of points to solve. Kept as a record: once the master table is edited by hand, it is not run again |
| `build_site.R` | The one script that builds the vocabulary files and the web site from the master table |
| `templates/` | Page templates used by the build |
| `dist/` | The vocabulary files (SKOS in Turtle and JSON-LD, and a CSV) |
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
