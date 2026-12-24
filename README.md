# Personae

Richard’s shared project persona universe. Personae is an agent-friendly, versioned registry of individual identities, project roles, backgrounds and documented skills for user stories and production casting.

This first public edition contains 82 reviewed individuals. It is a deliberately curated projection, not a dump of private source treatments. Reference media and proposed musical casting remain separate until approved.

- [Public catalogue metadata](publication/catalog.json)
- [Metadata contracts and usage](docs/metadata-schema.md)
- [JSON Schemas](schemas/)
- [Publication approval](publication/approval.json)

## Local preview

```sh
python -m pip install -r requirements-dev.txt
python validate_metadata.py --mode public
python build_site.py --mode public --output build/public
python -m http.server 8000 --directory build/public
```

Use namespace-qualified IDs, not display names, to resolve identities. Consumers should pin a revision, preserve unknown extensions, and keep project-specific role overlays separate from shared identity. A documented skill is not a real-world credential or authorization. Only reviewed additions go into the public catalogue. The publication digest must match the reviewed metadata exactly.

The Pages workflow is manually dispatched after review.
