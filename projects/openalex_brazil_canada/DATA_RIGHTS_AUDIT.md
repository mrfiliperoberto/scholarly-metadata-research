# Data Rights: Project 1 (OpenAlex)

Full audit with quotes, URLs and dates: [../../DATA_RIGHTS_AUDIT.md](../../DATA_RIGHTS_AUDIT.md) (verified 2026-12-16).

| Item | Status | Note |
|---|---|---|
| API access without registration | PERMITTED | ToS: no registration required for most features |
| Local collection and analysis of metadata | PERMITTED | ToS licence "to access and use … the Database, Data"; CC0 |
| Abstracts / full text | EXCLUDED | never requested (`select`), guard on every write |
| Author names | NOT STORED | minimisation; author IDs only |
| Public redistribution of records (raw/processed) | **REQUIRES_REVIEW** | ToS clause prohibits "unauthorized … distribution or republication of the Data" without written consent; help pages say CC0 and that the ToS does not govern reuse |
| Publication of aggregates, figures and reports | **REQUIRES_REVIEW** | same conflict; low risk in the assistant's reading, but this is a human decision |
| Commercial use | not planned; REQUIRES_REVIEW if ever considered | |
| Attribution | not required; provided anyway | "Data from OpenAlex (openalex.org), CC0"; Priem et al. 2022 |
| Rate/budget limits | RESPECTED | keyless daily budget ($0.10/day for keyless use, as documented by OpenAlex on 2026-12-12; the pricing page updated on 2026-12-16 no longer mentions keyless usage); ≈$0.055 used; throttle ≤4 req/s; reserve guard |
