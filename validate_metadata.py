#!/usr/bin/env python3
"""Validate Personae's structure and cross-file references offline."""
import argparse
import hashlib
import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

ROOT=Path(__file__).resolve().parent
def read(path):return json.loads(path.read_text(encoding="utf-8"))
def validate_document(root, schema_name, path):
    schema=read(root/"schemas"/schema_name)
    Draft202012Validator.check_schema(schema)
    doc=read(path)
    errors=sorted(Draft202012Validator(schema,format_checker=FormatChecker()).iter_errors(doc),key=lambda e:tuple(str(x) for x in e.path))
    if errors:
        raise ValueError(f"{path.relative_to(root)}: "+"; ".join(f"{'/'.join(map(str,e.path)) or '/'} {e.message[:200]}" for e in errors[:10]))
    return doc
def validate_public(root, approved=False):
    name="catalog.json" if approved else "catalog.draft.json"
    path=root/"publication"/name
    cat=validate_document(root,"public-catalog.schema.json",path)
    ids=[p["id"] for p in cat["profiles"]]
    if len(set(ids))!=len(ids):raise ValueError("duplicate public persona ID")
    if approved:
        approval=validate_document(root,"public-approval.schema.json",root/"publication"/"approval.json")
        if cat["status"]!="approved" or any(p["review"]!="approved" for p in cat["profiles"]):raise ValueError("publication approval missing")
        if approval["catalog_sha256"]!=hashlib.sha256(path.read_bytes()).hexdigest():raise ValueError("public approval digest mismatch")
    return len(ids)
def validate_private(root):
    reg=validate_document(root,"registry.schema.json",root/"registry.json")
    for p in reg["personas"]:validate_document(root,"profile.schema.json",root/p["profile_path"])
    for rel in reg["story_evidence_paths"]:validate_document(root,"story-evidence.schema.json",root/rel)
    # Existing cross-file semantic validator. Use the actual CLI repository root.
    if root.resolve()==ROOT:
        from validate_registry import validate
        validate()
    if (root/"publication"/"catalog.draft.json").is_file():validate_public(root)
    return len(reg["personas"])
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mode",choices=["private","public-preview","public"],default="private")
    p.add_argument("--root",type=Path,default=ROOT)
    args=p.parse_args();root=args.root.resolve()
    count=validate_private(root) if args.mode=="private" else validate_public(root,args.mode=="public")
    print(f"Validated {count} {args.mode} profiles against versioned JSON Schemas.")
if __name__=="__main__":main()
