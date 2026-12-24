# Metadata contracts

The source of the public website is `publication/catalog.json`, not generated HTML. The JSON Schema contracts use Draft 2020-12 and versioned schema identifiers. The public release contains only the reviewed catalogue, not private source records.

## Consumption

Load the catalogue, resolve `profiles[].id` (namespace-qualified, stable), and pin a Git revision. Display names are not unique IDs. A profile has category, summary, details, project roles, skills, public links, reviewed assets and optional musical casting. Null means not recorded or not released; do not invent missing facts. Project roles are overlays, not separate people. Human and dragon forms can be represented as distinct presentations of one identity. Extensions are optional, namespaced and forward-compatible.

## Schemas

- [Public catalogue](../schemas/public-catalog.schema.json): publishable identities, project cross-references, skills, approved media and casting.
- [Approval](../schemas/public-approval.schema.json): review scope and SHA-256 of the exact catalogue bytes.
- [Registry](../schemas/registry.schema.json), [profile](../schemas/profile.schema.json), [story evidence](../schemas/story-evidence.schema.json): shared upstream contract definitions; private source instances are not shipped.

## Publication

Review the exact candidate content and rights for each public field, URL and media item. Set the catalogue and individual review states to approved only after review; update approval metadata with the exact SHA-256. Validate with `python validate_metadata.py --mode public` and build with `python build_site.py --mode public --output build/public`. The output directory must be new. Generated pages include a cast index, individual pages, project reverse index and schema documentation. No private data should be placed in public Git history, even if not linked by HTML.

Changes to approved data invalidate the digest. Run the manually dispatched Pages workflow only after that revision is reviewed.
