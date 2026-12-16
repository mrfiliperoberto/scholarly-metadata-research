# Data Rights: Project 2 (OpenAlex + Crossref)

Full audit: [../../DATA_RIGHTS_AUDIT.md](../../DATA_RIGHTS_AUDIT.md) (verified 2026-12-16).

| Item | Status | Note |
|---|---|---|
| Crossref API access | PERMITTED | "Anyone can access the REST API, no signup or registration is required." |
| Crossref bibliographic metadata (title, dates, type, authors, container, ISSN, publisher, reference counts) | PERMITTED for use; redistribution stated as unrestricted | licensing table: "Facts, not subject to copyright" |
| Crossref abstracts | EXCLUDED | "subject to publisher or author copyright"; removed by whitelist before caching; guard |
| Crossref reference lists | NOT STORED | only counts kept (minimisation) |
| OpenAlex single-work records | as Project 1 | redistribution REQUIRES_REVIEW |
| Author names / ORCIDs (≤100 records) | STORED LOCALLY ONLY | needed for author agreement; publication of record-level author data REQUIRES_REVIEW |
| Owner's e-mail to Crossref (`mailto`) | NOT SENT | public pool used; owner may opt in via `CROSSREF_MAILTO` |
| General Crossref API terms of use | REQUIRES_REVIEW | no general terms page found; documentation pages only |
| Publication of results | REQUIRES_REVIEW | bundled with the OpenAlex decision |
