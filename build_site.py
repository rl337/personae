#!/usr/bin/env python3
"""Deterministic, metadata-driven Personae static catalogue."""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import posixpath
import re
import shutil
from collections import defaultdict
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
ID = re.compile(r"^[a-z][a-z0-9-]*:[a-z0-9][a-z0-9-]*$")
PROJECT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
MODES = ("private", "public-preview", "public")

def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))

def esc(value):
    return html.escape(str(value), quote=True)

def valid_url(url):
    try:
        u = urlsplit(url)
        return u.scheme == "https" and bool(u.netloc) and not u.username and not u.password
    except ValueError:
        return False

def rel(current, target):
    return posixpath.relpath(target, posixpath.dirname(current) or ".")

def person_path(person_id):
    if not ID.fullmatch(person_id):
        raise ValueError(f"Invalid persona identity: {person_id}")
    return "persona/" + person_id.replace(":", "/") + "/index.html"

def project_path(name):
    if not PROJECT.fullmatch(name) or name in {".", ".."}:
        raise ValueError(f"Invalid project name: {name}")
    return "projects/" + name + "/index.html"

def link(label, url):
    return f'<a href="{esc(url)}">{esc(label)}</a>' if valid_url(url) else esc(label)

def bullets(values):
    return "<ul>" + "".join("<li>" + esc(x) + "</li>" for x in values) + "</ul>" if values else '<p class="muted">Not recorded.</p>'

def structured(value):
    """Render source snapshots as escaped, readable data, never executable markup."""
    if value is None:
        return '<span class="muted">Unknown</span>'
    if isinstance(value, dict):
        return '<dl class="data">' + "".join(
            "<dt>" + esc(k.replace("_", " ")) + "</dt><dd>" + structured(v) + "</dd>"
            for k, v in value.items()
        ) + "</dl>"
    if isinstance(value, list):
        if not value:
            return '<span class="muted">None recorded</span>'
        return "<ul>" + "".join("<li>" + structured(v) + "</li>" for v in value) + "</ul>"
    if isinstance(value, str):
        return '<div class="text-value">' + esc(value) + "</div>"
    return esc(value)

def details(title, body):
    return "<details><summary>" + esc(title) + "</summary><div class=\"detail-body\">" + body + "</div></details>"

def block(title, body):
    return '<section class="panel"><h2>' + esc(title) + "</h2>" + body + "</section>"

def badge(label):
    return '<span class="badge">' + esc(label.replace("_", " ")) + "</span>"

def page(title, current, body, mode):
    nav = "".join(f'<a href="{esc(rel(current,p))}">{esc(label)}</a>' for label,p in [("Cast","index.html"),("Projects","projects/index.html"),("Schema","schema/index.html")])
    notice = {"private": "Private/local catalogue · source treatments and proposed casting", "public-preview": "PUBLICATION DRAFT · not approved or deployed", "public": "Reviewed public catalogue"}[mode]
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(title)} · Personae</title><link rel="stylesheet" href="{esc(rel(current,"style.css"))}"><script src="{esc(rel(current,"search.js"))}" defer></script></head>
<body><a class="skip" href="#main">Skip to content</a><header><div class="top"><a class="wordmark" href="{esc(rel(current,"index.html"))}">personae<span>.</span></a><nav aria-label="Main">{nav}</nav></div><div class="notice {esc(mode)}">{esc(notice)}</div></header><main id="main">{body}</main><footer>Personae · identity is shared, roles and presentations are project-specific. Generated from structured metadata.</footer></body></html>
'''

def source_display(ref, sources):
    item = sources.get(ref.get("source"), {})
    label = item.get("repository", item.get("description", ref.get("source",""))) + (" · " + item["path"] if item.get("path") else "")
    label += " · " + ref["locator"] if ref.get("locator") else ""
    return link(label, item.get("url",""))

def private_record(p, profile, registry, stories):
    identity = profile["identity"]
    sources = registry["sources"]
    projects = {}
    for r in profile["project_roles"]:
        projects[r["project"]] = {"name": r["project"], "role": r["description"], "source_visibility": sources[r["evidence"]["source"]]["visibility"]}
    for ref in profile["source_evidence"]:
        s = sources[ref["source"]]
        if s.get("repository"):
            project = s["repository"].split("/")[-1]
            projects.setdefault(project, {"name":project,"role":"Source treatment","source_visibility":s["visibility"]})
    return {"id":identity["id"],"name":identity["name"],"category":identity["category"],"summary":profile["background"]["overview"],"projects":list(projects.values()),"skills":[x["label"] for x in profile["documented_role_skills"]],"media":[],"profile":profile,"sources":sources,"stories":stories,"count":p["user_story_count"],"musical_casting":profile["musical_casting"]}

def load_private(root):
    registry = read(root/"registry.json")
    stories = {}
    for name in registry["story_evidence_paths"]:
        for r in read(root/name)["records"]:
            stories[r["id"]] = r
    return [private_record(p, read(root/p["profile_path"]), registry, stories) for p in registry["personas"]], "The complete individual cast and their source-backed project roles."

def load_public(root, mode):
    catalog_path=root/"publication"/("catalog.json" if mode=="public" else "catalog.draft.json")
    raw=catalog_path.read_bytes()
    catalog=json.loads(raw)
    if mode=="public":
        approval=read(root/"publication"/"approval.json")
        if catalog["status"]!="approved" or approval["catalog_sha256"]!=hashlib.sha256(raw).hexdigest():
            raise ValueError("Public catalogue approval missing or invalidated by content changes.")
        if any(p["review"]!="approved" for p in catalog["profiles"]):
            raise ValueError("Public catalogue contains an unapproved persona.")
    return catalog["profiles"],catalog["publication_note"]

def card(p,current):
    target=rel(current,person_path(p["id"]))
    names=" · ".join(x["name"] for x in p["projects"])
    tokens=" ".join([p["name"],p["id"],p["category"],p["summary"],names,*p["skills"]])
    secondary=f'<p class="muted">{esc(names)}</p>' if names else ""
    avatar='<div class="initial" aria-hidden="true">'+esc("".join(w[0] for w in p["name"].split()[:2]))+"</div>"
    return f'<article class="card" data-search="{esc(tokens.casefold())}" data-kind="{esc(p["category"])}"><div class="card-head">{avatar}<div>{badge(p["category"])}<h2><a href="{esc(target)}">{esc(p["name"])}</a></h2></div></div><p>{esc(p["summary"])}</p>{secondary}</article>'

def index(people, note, mode):
    current="index.html"
    total=len(people)
    count_text=f'{total} individual profiles'
    if mode=="private":
        count_text+=f" · {len({k for p in people for k in p['stories']})} source story records"
    intro=f'<div class="hero"><p class="eyebrow">A cross-project cast directory</p><h1>Characters with a history.</h1><p>{esc(note)}</p><p class="metric">{esc(count_text)}</p></div>'
    search='<section class="filters" aria-label="Filter personas"><label for="search">Search people, roles and projects</label><input id="search" type="search" placeholder="Jill, dragon, animator…"><label for="kind">Profile type</label><select id="kind"><option value="">All types</option><option value="character">Character</option><option value="design_persona">Design persona</option><option value="agent_persona">Agent persona</option></select><output id="result-count" aria-live="polite"></output></section>'
    cards='<div class="cards" id="cards">'+"".join(card(p,current) for p in sorted(people,key=lambda x:x["name"].casefold()))+"</div>"
    return page("Cast",current,intro+search+cards,mode)

def render_person(p,mode):
    current=person_path(p["id"])
    b=f'<a class="back" href="{esc(rel(current,"index.html"))}">← All personas</a><div class="hero small">{badge(p["category"])}<h1>{esc(p["name"])}</h1><p>{esc(p["summary"])}</p><code>{esc(p["id"])}</code></div>'
    roles='<ul class="roles">'+"".join(f'<li><a href="{esc(rel(current,project_path(x["name"])))}">{esc(x["name"])}</a><p>{esc(x["role"])}</p>{badge(x["source_visibility"]+" source")}</li>' for x in sorted(p["projects"],key=lambda x:x["name"].casefold()))+"</ul>"
    b+=block("Project references",roles or "<p>None recorded.</p>")
    b+=block("Role skills",bullets(p["skills"]))
    if mode=="private":
        pr=p["profile"];ident=pr["identity"];source_map=p["sources"]
        def source_context(e): return '<p class="source">'+source_display(e,source_map)+"</p>"
        identity_details=structured({k:v for k,v in ident.items() if k not in ("id","name","category")})
        b+=block("Identity and background",identity_details+"".join(details(x["kind"],structured(x["value"])+source_context(x["evidence"])) for x in pr["background"]["documented_details"]))
        grouped=""
        for g in pr["story_skill_families"]:
            linked=[]
            for sid in g["evidence"]:
                row=p["stories"][sid]
                linked.append("<li><strong>"+link(row["title"],row["source_url"])+"</strong><div class=\"muted\">"+esc(row["id"])+"</div><p>"+esc(row["human_goal"])+"</p></li>")
            grouped+=details(g["family"]+" ("+str(len(linked))+")","<p>"+esc(g["basis"].replace("_"," "))+"</p><ul>"+"".join(linked)+"</ul>")
        b+=block("Story-backed workflow competence",'<p class="muted">Inferred from named user-story participation; not an independently qualified skill.</p>'+grouped)
        b+=block("Musical casting",'<p class="muted">Proposed performance metadata, not canonical training or an implemented musical rig.</p>'+structured(pr["musical_casting"]))
        b+=block("Production references and qualification",details("NeoStudio metadata",structured(pr["neostudio_casting"])))
        b+=block("Source evidence","<ul>"+"".join("<li>"+source_display(x,source_map)+"</li>" for x in pr["source_evidence"])+"</ul>")
    else:
        if p["details"]:
            b+=block("Background",structured({x["label"]:x["value"] for x in p["details"]}))
        if p["musical_casting"] is not None:
            b+=block("Musical casting",structured(p["musical_casting"]))
        else:
            b+=block("Musical casting",'<p class="muted">No musical proficiency is published for this persona yet.</p>')
        if p["media"]:
            htmls=[]
            for a in p["media"]:
                src=rel(current,a["path"])
                content=(f'<img loading="lazy" src="{esc(src)}" alt="{esc(a["alt"])}">' if a["kind"]=="image" else f'<{a["kind"]} controls preload="none" src="{esc(src)}"></{a["kind"]}>')
                htmls.append(f'<figure>{content}<figcaption>{esc(a["alt"])} · {esc(a["attribution"])} · {esc(a["rights"])}</figcaption></figure>')
            b+=block("Approved reference media","".join(htmls))
        b+=block("Public source references","<ul>"+"".join("<li>"+link(x["label"],x["url"])+"</li>" for x in p["public_sources"])+"</ul>" if p["public_sources"] else '<p class="muted">No public source link supplied. Private source material is not distributed on this site.</p>')
    return page(p["name"],current,b,mode)

def project_pages(people,mode):
    groups=defaultdict(list)
    for p in people:
        for r in p["projects"]:
            groups[r["name"]].append((p,r))
    current="projects/index.html"
    out={current:page("Projects",current,'<div class="hero small"><h1>Project references</h1><p>Each entry links back to its individual persona identity.</p></div><div class="cards">'+"".join(f'<article class="card"><h2><a href="{esc(rel(current,project_path(name)))}">{esc(name)}</a></h2><p>{len(vals)} persona references</p></article>' for name,vals in sorted(groups.items(),key=lambda x:x[0].casefold()))+"</div>",mode)}
    for name,vals in groups.items():
        path=project_path(name)
        body=f'<a class="back" href="{esc(rel(path,current))}">← Projects</a><div class="hero small"><h1>{esc(name)}</h1><p>{len(vals)} persona references</p></div><div class="cards">'
        for p,r in sorted(vals,key=lambda y:y[0]["name"].casefold()):
            body+=f'<article class="card"><h2><a href="{esc(rel(path,person_path(p["id"])))}">{esc(p["name"])}</a></h2><p>{esc(r["role"])}</p>{badge(r["source_visibility"]+" source")}</article>'
        out[path]=page(name,path,body+"</div>",mode)
    return out

def schema_page(root, mode):
    current="schema/index.html"
    body='<div class="hero small"><h1>Metadata contracts</h1><p>Versioned, machine-readable identity, story evidence and publication schemas.</p></div>'
    out={}
    for p in sorted((root/"schemas").glob("*.schema.json")):
        schema=read(p); target="schema/"+p.name
        fields=[]
        for k,v in schema.get("properties",{}).items():
            fields.append(f'<tr><td><code>{esc(k)}</code></td><td>{esc(v.get("type",v.get("const","structured")))}</td><td>{"Required" if k in schema.get("required",[]) else "Optional"}</td><td>{esc(v.get("description",""))}</td></tr>')
        body+=block(schema["title"],f'<p>{esc(schema.get("description",""))}</p><p><a href="{esc(rel(current,target))}">JSON Schema</a></p><div class="table-wrap"><table><thead><tr><th>Field</th><th>Type</th><th>Presence</th><th>Meaning</th></tr></thead><tbody>'+"".join(fields)+"</tbody></table></div>")
        out[target]=p.read_text(encoding="utf-8")
    out[current]=page("Metadata contracts",current,body,mode)
    return out

def copy_media(root,out,people):
    base=(root/"publication").resolve()
    for p in people:
        for asset in p.get("media",[]):
            path=PurePosixPath(asset["path"])
            if path.is_absolute() or ".." in path.parts or not path.parts or path.parts[0]!="assets":
                raise ValueError("Invalid public asset path")
            src=(base/Path(*path.parts)).resolve()
            if not src.is_relative_to(base) or not src.is_file():
                raise ValueError(f"Missing or unsafe approved asset: {path}")
            if hashlib.sha256(src.read_bytes()).hexdigest()!=asset["sha256"]:
                raise ValueError(f"Asset content changed after review: {path}")
            dst=out/Path(*path.parts); dst.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(src,dst)

def build(root,out,mode):
    if mode not in MODES: raise ValueError("Unsupported build mode")
    root=root.resolve();out=out.resolve()
    if out.exists():
        raise ValueError("Output directory must be new to prevent stale private files from surviving.")
    if out==root or root.is_relative_to(out):
        raise ValueError("Refusing to write over project source.")
    people,note=load_private(root) if mode=="private" else load_public(root,mode)
    pages={"index.html":index(people,note,mode),**project_pages(people,mode),**schema_page(root,mode)}
    for p in people:
        path=person_path(p["id"])
        if path in pages: raise ValueError("Duplicate persona path")
        pages[path]=render_person(p,mode)
    pages["style.css"]=(root/"site"/"style.css").read_text(encoding="utf-8")
    pages["search.js"]=(root/"site"/"search.js").read_text(encoding="utf-8")
    pages[".nojekyll"]=""
    out.mkdir(parents=True)
    try:
        for path,content in pages.items():
            dest=out/Path(path);dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(content,encoding="utf-8")
        if mode!="private":
            copy_media(root,out,people)
    except Exception:
        # Remove only newly-created output owned by this build.
        shutil.rmtree(out)
        raise
    print(f"Built {len(people)} persona pages in {mode} mode; {len(pages)} generated files.")
    return len(people)
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode",choices=MODES,default="private")
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--root",type=Path,default=ROOT)
    args=parser.parse_args()
    build(args.root,args.output,args.mode)
if __name__=="__main__": main()
