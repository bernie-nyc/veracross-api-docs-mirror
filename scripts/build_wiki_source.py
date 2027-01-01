#!/usr/bin/env python3
"""
build_wiki_source.py — generate the complete GitHub Wiki tree for the
Veracross API docs mirror from the current mirror state (docs/ + reference/).

Replaces the frozen wiki-source.tar.gz: the wiki becomes a pure function of
the repo contents, so the publish workflow can regenerate it on every sync.

Page grammar (reverse-engineered byte-for-byte from the October 2026 wiki;
validated by regenerating the 484-page tarball-era wiki from the ed762f1
mirror state — see the diff test in the project notes):

  * Every page: NAV line + ">" + breadcrumb + "---" + H1 + body, ending in
    "\\n\\n\\n---\\n\\n" + footer + "\\n".
  * Articles (Concepts/, Guides/, Diagrams/): wrapper + "# <filename stem>"
    + a title paragraph (the Stoplight node title, verbatim) + the article
    body with its leading H1 stripped.
  * Changelogs (Changelog/): wrapper + "# <service>" + title paragraph
    ("<service> - Recent Changelog") + docs/changelogs/<X>.recent.md minus
    its H1. The recent article is a 20-entry sliding window; that is expected.
  * Overviews (<service>.md at root): one "### <tag>" section per tag in
    spec-path first-appearance order, operations within a tag in spec order;
    then "### Schemas" in components.schemas order. Count line:
    operations + models "groups" = tags + 1 (the Schemas section).
  * Operation pages (<service>/<summary>.md): render_wiki_op.render_operation
    (byte-validated against the committed pages).
  * Model pages (<service>/<schema>.md): "Schema definition:" field table +
    nested <details> blocks + a "Raw JSON Schema" details block containing
    json.dumps(schema, indent=2) with `$schema` injected last (the original
    build rendered from Stoplight node data, which kept it; the mirror strips
    it from the specs).
  * Home.md: menu order taken from the Stoplight ToC; spec/op counts computed
    from the specs themselves.
  * Support.md: root page from docs/support.md (131215 project menu node).

Slug rules (GitHub wikis resolve links by FLAT basename):

  * slug = filename stem, spaces -> hyphens (colons and underscores kept).
  * A basename that collides across folders gets EVERY colliding page renamed
    to "<folder-slug>-<stem>" (post -> data-api-post / files-api-post).
  * In-body links are rewritten: article->article links resolve to slugs;
    reference/<spec>.yaml/paths/... Stoplight deep links become GitHub blob
    URLs of the spec file; docs/... links become GitHub blob URLs.

Usage:
  python3 scripts/build_wiki_source.py [--repo DIR] [--out DIR]
"""
import argparse
import json
import os
import posixpath
import re
import sys

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render_wiki_op as rw

REPO = "bernie-nyc/veracross-api-docs-mirror"
REPO_URL = f"https://github.com/{REPO}"
BLOB = f"{REPO_URL}/blob/main"
SOURCE = "https://api-docs.veracross.com/"
METHODS = ("get", "post", "put", "patch", "delete")

NAV = ("> [Home](Home) · [Concepts](General-Principles) · "
       "[Guides](Making-a-Data-API-Request) · [Diagrams](OAuth-SSO-Login-Flow) · "
       "[Changelog](Data-API-Changelog) · [Data API](Data-API) · "
       "[Authorization API](Authorization-API) · [Files API](Files-API) · "
       "[OneRoster Rostering](OneRoster-Rostering) · [OneRoster Gradebook](OneRoster-Gradebook)")

FOOTER = "*Auto-mirrored from [https://api-docs.veracross.com/](https://api-docs.veracross.com/).*"
# Overview footer: "." (not ".*") after the first link — the op-page footer
# variant is "*...*. Raw OpenAPI spec: ..."; the overview drops the asterisk.
FOOTER_REPO = ("*Auto-mirrored from [https://api-docs.veracross.com/](https://api-docs.veracross.com/). "
               "Raw OpenAPI spec: [repo](https://github.com/bernie-nyc/veracross-api-docs-mirror).*")

# (wiki folder name, spec file). Order = nav/service-list order.
SERVICES = [
    ("Data API", "Data-API.yaml"),
    ("Authorization API", "Authorization-API.yaml"),
    ("Files API", "Files-API.yaml"),
    ("OneRoster Rostering", "OneRoster-Rostering.yaml"),
    ("OneRoster Gradebook", "OneRoster-Gradebook.yaml"),
]

# Menu order from the Stoplight ToC (project 47509). Unknown slugs are
# appended alphabetically; new menu items go here when Veracross adds them.
CONCEPT_ORDER = ["general-principles", "glossary", "breaking-changes-policy",
                 "using-the-data-api", "access-tokens", "errors", "pagination",
                 "rate-limiting", "value-lists"]
GUIDE_ORDER = ["creating-an-sso-integration", "making-a-data-api-request",
               "making-a-files-api-request", "student-logistics-requests",
               "integrating-with-admission-endpoints"]
DIAGRAM_STEMS = {"api-request": "Data API Request",
                 "oauth-sso-login-flow": "OAuth SSO Login Flow"}
# ToC order (unknown diagram slugs append alphabetically after these).
DIAGRAM_ORDER = ["oauth-sso-login-flow", "api-request"]
# (docs path, Concepts/ filename stem) — menu article from project 131215.
CONCEPT_EXTRA = ("using-the-oneroster-api.md", "Using the OneRoster API")
CHANGELOG_SERVICES = [("Authorization-API", "Authorization API"),
                      ("Data-API", "Data API"),
                      ("Files-API", "Files API")]

SMALL_WORDS = {"a", "an", "the", "and", "or", "with", "of", "to", "in", "for", "vs"}
# Acronyms keep their canonical casing in menu titles (Using the Data API,
# Creating an SSO Integration, ...).
ACRONYMS = {"api": "API", "sso": "SSO", "oauth": "OAuth", "oidc": "OIDC",
            "jwks": "JWKS", "url": "URL", "urn": "URN", "json": "JSON",
            "id": "ID", "ids": "IDs", "http": "HTTP", "rest": "REST", "xml": "XML"}

LINK_RE = re.compile(r"\]\(([^)\s]+)\)")


# ------------------------------------------------------------------- helpers
def title_case(stem):
    """Slug -> menu title: 'making-a-files-api-request' -> 'Making a Files API Request'."""
    words = stem.split("-")
    out = []
    for i, w in enumerate(words):
        lw = w.lower()
        if i and lw in SMALL_WORDS:
            out.append(lw)
        elif lw in ACRONYMS:
            out.append(ACRONYMS[lw])
        else:
            out.append(lw.capitalize())
    return " ".join(out)


def op_stem(summary):
    """Operation summary -> page filename stem. Parentheses are stripped in
    FILENAMES/slugs but kept in H1/breadcrumb/link text (JWKS precedent).
    Slides become hyphens so 'Blocks/Periods' / 'Staff/Faculty' don't create
    subdirectories."""
    return (summary.replace("(", "").replace(")", "")
                 .replace("/", "-"))


def slug(stem):
    return stem.replace(" ", "-").replace("/", "-")


def folder_slug(folder):
    return folder.lower().replace(" ", "-")


def strip_h1(text):
    lines = text.split("\n")
    if lines and lines[0].startswith("# "):
        lines = lines[1:]
    return "\n".join(lines).lstrip("\n")


def wrap(crumb):
    return f"{NAV}\n>\n> {crumb} · [source site]({SOURCE})\n\n---\n\n\n"


def finish(body, footer=FOOTER):
    return body.rstrip("\n") + "\n\n\n---\n\n" + footer + "\n"


# ------------------------------------------------------------- link rewriting
def rewrite_links(text, srcdir, doc2slug, report):
    """Rewrite in-body links to flat wiki slugs / GitHub blob URLs."""
    def repl(m):
        t = m.group(1)
        if t.startswith(("http://", "https://", "mailto:", "#")):
            return m.group(0)
        # 1) Stoplight spec deep link -> blob URL of the spec file
        mm = re.search(r"reference/([A-Za-z0-9._-]+\.yaml)", t)
        if mm:
            report["spec_blob"] += 1
            return f"]({BLOB}/reference/{mm.group(1)})"
        # 2) resolve relative/absolute paths against the source doc's dir.
        # Base order matters: faithful join first, then ../-stripped (op
        # descriptions link ../../../../docs/...), then srcdir without the
        # docs/ prefix (guides link ../docs/diagrams/... from docs/guides).
        p = t.split("#")[0]
        if p.startswith("/"):
            bases = [p.lstrip("/")]
        else:
            no_dots = re.sub(r"^(\.\./)+", "", p)
            bases = [posixpath.normpath(posixpath.join(srcdir, p)),
                     posixpath.normpath(posixpath.join(srcdir, no_dots)),
                     posixpath.normpath(posixpath.join(
                         srcdir.removeprefix("docs/"), p))]
        cands = []
        for resolved in bases:
            cands.append(resolved)
            cands.append(resolved[:-3] if resolved.endswith(".md")
                         else resolved + ".md")
        for c in cands:
            if c in doc2slug:
                report["slug_links"] += 1
                return f"]({doc2slug[c]})"
        # 3) last resort: unique-basename match across all docs (the mirror's
        # file layout doesn't always mirror the site's folder structure —
        # e.g. using-the-oneroster-api.md links bare access-tokens.md)
        base = posixpath.basename(p)
        if base.endswith(".md"):
            matches = [c for c in doc2slug if posixpath.basename(c) == base]
            if len(matches) == 1:
                report["slug_links"] += 1
                return f"]({doc2slug[matches[0]]})"
        # 4) unresolvable docs/... link (full changelogs etc.) -> blob URL
        mm = re.search(r"(^|.*?)(docs/.+\.md)$", t)
        if mm:
            report["docs_blob"] += 1
            return f"]({BLOB}/{mm.group(2)})"
        return m.group(0)

    return LINK_RE.sub(repl, text)


# ------------------------------------------------------------- page emitters
def article_page(folder, stem, title, doc, srcdir, doc2slug, report):
    title = rewrite_links(title, srcdir, doc2slug, report)
    body = rewrite_links(doc, srcdir, doc2slug, report)
    body = strip_h1(body)
    return wrap(f"{folder} / {stem}") + f"# {stem}\n\n\n{title}\n\n" + finish(body)


def changelog_page(svc, title, doc, doc2slug, report):
    body = rewrite_links(doc, "docs/changelogs", doc2slug, report)
    body = strip_h1(body)
    return wrap(f"Changelog / {svc}") + f"# {svc}\n\n\n{title}\n\n" + finish(body)


def model_page(folder, name, schema):
    s = dict(schema)
    s.setdefault("$schema", "http://json-schema.org/draft-07/schema#")
    table = rw.render_schema(schema).rstrip("\n")
    raw = json.dumps(s, indent=2)
    raw_block = (f"<details><summary>Raw JSON Schema</summary>\n\n"
                 f"```json\n{raw}\n```\n\n</details>")
    return (wrap(f"{folder} / Schemas / {name}")
            + f"# {name}\n\n\nSchema definition:\n\n\n"
            + table + "\n\n" + raw_block
            + "\n\n\n---\n\n" + FOOTER + "\n")


def overview_page(name, spec, op_slug, model_slug):
    paths = spec.get("paths") or {}
    buckets = {}  # tag -> [(method, path, summary)] in spec order
    for p, item in paths.items():
        if not isinstance(item, dict):
            continue
        for meth in item:
            if meth not in METHODS:
                continue
            op = item[meth] or {}
            tag = (op.get("tags") or [""])[0]
            buckets.setdefault(tag, []).append((meth, p, op.get("summary", "")))
    schemas = (spec.get("components") or {}).get("schemas") or {}
    n_ops = sum(len(v) for v in buckets.values())

    parts = [f"# Overview: {name}\n\n\n"
             f"This service documents **{n_ops + len(schemas)}** operations/schemas "
             f"across **{len(buckets) + 1}** groups.\n\n\n"]
    for tag, ops in buckets.items():
        sec = f"### {tag}\n\n\n"
        sec += "\n".join(f"- [{s}]({op_slug[(name, m, p)]}) `{m.upper()}`  "
                         for m, p, s in ops)
        parts.append(sec)
    sec = "### Schemas\n\n\n"
    sec += "\n".join(f"- [{n}]({model_slug[(name, n)]})  " for n in schemas)
    parts.append(sec)
    return wrap(name) + "\n\n\n".join(parts) + "\n\n\n---\n\n" + FOOTER_REPO + "\n"


def home_page(concept_items, guide_items, diagram_items, changelog_items,
              service_items, n_specs, n_ops):
    h = wrap("Home")
    h += "# Veracross API Documentation (mirror)\n\n\n"
    h += (f"A static mirror of the [Veracross API docs]({SOURCE}) left menu — "
          f"every menu node is a page here, nested the same way the sidebar is. "
          f"The OpenAPI reference (the {n_specs} YAML specs and all {n_ops} "
          f"operations) lives in the [GitHub repo]({REPO_URL}).\n\n\n")
    for title, items in (("Concepts", concept_items), ("Guides", guide_items),
                         ("Diagrams", diagram_items), ("Changelog", changelog_items)):
        h += f"## {title}\n\n\n" + "\n".join(items) + "\n\n\n"
    h += "## API services\n\n\n" + "\n\n".join(service_items) + "\n\n\n---\n\n" + FOOTER + "\n"
    return h


# --------------------------------------------------------------------- build
def build(repo, out, report):
    # manifest titles (doc path -> Stoplight node title)
    titles = {}
    mpath = os.path.join(repo, "mirror_manifest.json")
    if os.path.exists(mpath):
        man = json.load(open(mpath))
        for a in man.get("articles", []):
            titles[a["path"]] = a.get("title", "")
    def title_of(docpath, fallback):
        return titles.get(docpath, fallback)

    # load specs
    specs = {}
    for folder, specfile in SERVICES:
        p = os.path.join(repo, "reference", specfile)
        if not os.path.exists(p):
            report["warnings"].append(f"missing spec {specfile}")
            continue
        specs[folder] = yaml.safe_load(open(p))

    # ---- article inventory (doc path -> (folder, stem))
    doc2page = {}          # docs path -> (folder, stem)
    slug2doc = {}          # (folder, stem) -> docs path (for link resolution)
    concepts_dir = os.path.join(repo, "docs", "concepts")
    have = set()
    if os.path.isdir(concepts_dir):
        have = {f for f in os.listdir(concepts_dir) if f.endswith(".md")}
    ordered = [s for s in CONCEPT_ORDER if s + ".md" in have]
    ordered += sorted(s[:-3] for s in have if s[:-3] not in CONCEPT_ORDER)
    concept_stems = []
    for s in ordered:
        stem = title_case(s)
        concept_stems.append(stem)
        doc2page[f"docs/concepts/{s}.md"] = ("Concepts", stem)
    # extra concept article from project 131215
    extra_doc, extra_stem = CONCEPT_EXTRA
    if os.path.exists(os.path.join(repo, "docs", extra_doc)):
        concept_stems.append(extra_stem)
        doc2page[f"docs/{extra_doc}"] = ("Concepts", extra_stem)

    guides_dir = os.path.join(repo, "docs", "guides")
    ghave = {f for f in os.listdir(guides_dir) if f.endswith(".md")} if os.path.isdir(guides_dir) else set()
    gordered = [s for s in GUIDE_ORDER if s + ".md" in ghave]
    gordered += sorted(s[:-3] for s in ghave if s[:-3] not in GUIDE_ORDER)
    guide_stems = []
    for s in gordered:
        stem = title_case(s)
        guide_stems.append(stem)
        doc2page[f"docs/guides/{s}.md"] = ("Guides", stem)

    diag_dir = os.path.join(repo, "docs", "diagrams")
    dhave = {f for f in os.listdir(diag_dir) if f.endswith(".md")} if os.path.isdir(diag_dir) else set()
    dslugs = [s for s in DIAGRAM_ORDER if s + ".md" in dhave]
    dslugs += sorted(s[:-3] for s in dhave if s[:-3] not in DIAGRAM_ORDER)
    diagram_stems = []
    for s in dslugs:
        stem = DIAGRAM_STEMS.get(s)
        if stem is None:  # unknown diagram: title-case fallback
            stem = title_case(s)
        diagram_stems.append(stem)
        doc2page[f"docs/diagrams/{s}.md"] = ("Diagrams", stem)

    for spec_key, svc in CHANGELOG_SERVICES:
        # display name (H1/breadcrumb) is svc; the FILE stem is "<svc> Changelog"
        doc2page[f"docs/changelogs/{spec_key}.recent.md"] = ("Changelog", f"{svc} Changelog")

    if os.path.exists(os.path.join(repo, "docs", "support.md")):
        doc2page["docs/support.md"] = ("", "Support")

    for docpath, (folder, stem) in doc2page.items():
        slug2doc[(folder, stem)] = docpath

    # ---- service page inventory (operations + models)
    op_pages = {}    # (folder, method, path) -> (summary, spec)
    model_pages = {}  # (folder, schema name) -> schema dict
    for folder, spec in specs.items():
        paths = spec.get("paths") or {}
        for p, item in paths.items():
            if not isinstance(item, dict):
                continue
            for meth in item:
                if meth not in METHODS:
                    continue
                op = item[meth] or {}
                op_pages[(folder, meth, p)] = (op.get("summary", ""), spec)
        schemas = (spec.get("components") or {}).get("schemas") or {}
        for name, sch in schemas.items():
            model_pages[(folder, name)] = sch

    # ---- slug map with flat-namespace collision resolution
    inventory = [("root", "Home")]
    inventory += [("", name) for name in specs]           # overview pages
    inventory += [(folder, stem) for (folder, stem) in doc2page.values()]
    inventory += [(folder, op_stem(summary)) for (folder, m, p), (summary, s) in op_pages.items()]
    inventory += [(folder, name) for (folder, name) in model_pages]

    counts = {}
    for folder, stem in inventory:
        counts.setdefault(slug(stem), []).append((folder, stem))
    final_slug = {}   # (folder, stem) -> slug
    final_file = {}   # (folder, stem) -> filename stem
    for s, owners in counts.items():
        if len(owners) == 1:
            final_slug[owners[0]] = s
            final_file[owners[0]] = owners[0][1]
        else:
            for folder, stem in owners:
                pref = folder_slug(folder) if folder else "page"
                new = slug(f"{pref}-{stem}")
                final_slug[(folder, stem)] = new
                final_file[(folder, stem)] = new
                report["renamed"].append(f"{folder or '(root)'}/{stem} -> {new}")
    if len(set(final_slug.values())) != len(final_slug):
        raise SystemExit("FATAL: slug collision survived renaming")

    # doc2slug for link resolution (final slugs)
    doc2slug = {}
    for docpath, (folder, stem) in doc2page.items():
        doc2slug[docpath] = final_slug[(folder, stem)]

    # ---- emit
    os.makedirs(out, exist_ok=True)
    written = 0

    def write(relpath, text):
        nonlocal written
        full = os.path.join(out, relpath)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w") as f:
            f.write(text)
        written += 1

    # articles
    for docpath, (folder, stem) in sorted(doc2page.items()):
        if folder == "Changelog":
            continue  # emitted below (needs title)
        doc = open(os.path.join(repo, docpath)).read()
        title = title_of(docpath, stem)
        srcdir = posixpath.dirname(docpath)
        page = article_page(folder, stem, title, doc, srcdir, doc2slug, report)
        write(f"{folder + '/' if folder else ''}{final_file[(folder, stem)]}.md", page)

    # changelogs
    for spec_key, svc in CHANGELOG_SERVICES:
        docpath = f"docs/changelogs/{spec_key}.recent.md"
        if docpath not in doc2page:
            report["warnings"].append(f"missing {docpath}")
            continue
        doc = open(os.path.join(repo, docpath)).read()
        page = changelog_page(svc, title_of(docpath, f"{svc} - Recent Changelog"),
                              doc, doc2slug, report)
        write(f"Changelog/{final_file[('Changelog', f'{svc} Changelog')]}.md", page)

    # support (root page)
    if ("", "Support") in slug2doc:
        doc = open(os.path.join(repo, "docs/support.md")).read()
        body = strip_h1(rewrite_links(doc, "docs", doc2slug, report))
        page = wrap("Support") + "# Support\n\n\nSupport\n\n" + finish(body)
        write(f"{final_file[('', 'Support')]}.md", page)

    # service pages: operations + models + overview
    rw.NAV = NAV  # render_operation reads the module global at call time
    for folder, spec in specs.items():
        for (f2, meth, p), (summary, sp) in op_pages.items():
            if f2 != folder:
                continue
            page = rw.render_operation(sp, meth, p, folder)
            page = rewrite_links(page, "", doc2slug, report)
            write(f"{folder}/{final_file[(folder, op_stem(summary))]}.md", page)
        schemas = (spec.get("components") or {}).get("schemas") or {}
        for name in schemas:
            page = model_page(folder, name, schemas[name])
            write(f"{folder}/{final_file[(folder, name)]}.md", page)
        op_slug = {(f, m, p): final_slug[(f, op_stem(op_pages[(f, m, p)][0]))]
                   for (f, m, p) in op_pages if f == folder}
        model_slug = {(f, n): final_slug[(f, n)] for (f, n) in model_pages if f == folder}
        write(f"{final_file[('', folder)]}.md",
              overview_page(folder, spec, op_slug, model_slug))

    # Home — menu order (Stoplight ToC), not alphabetical
    def item(folder, stem):
        return f"- [{stem}]({final_slug[(folder, stem)]})  "
    concept_items = [item("Concepts", s) for s in concept_stems]
    guide_items = [item("Guides", s) for s in guide_stems]
    diagram_items = [item("Diagrams", s) for s in diagram_stems]
    changelog_items = [f"- [{svc}]({final_slug[('Changelog', f'{svc} Changelog')]})  "
                       for _, svc in CHANGELOG_SERVICES]
    service_items = [f"- [{folder}]({final_slug[('', folder)]})" for folder in specs]
    n_ops = len(op_pages)
    write("Home.md", home_page(concept_items, guide_items, diagram_items,
                               changelog_items, service_items, len(specs), n_ops))

    report["pages"] = written
    report["ops"] = n_ops
    report["services"] = list(specs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    report = {"pages": 0, "ops": 0, "renamed": [], "spec_blob": 0, "docs_blob": 0,
              "slug_links": 0, "warnings": [], "services": []}
    build(args.repo, args.out, report)
    print(f"pages written: {report['pages']}  (ops: {report['ops']}, services: {', '.join(report['services'])})")
    print(f"link rewrites: slug={report['slug_links']} spec_blob={report['spec_blob']} docs_blob={report['docs_blob']}")
    if report["renamed"]:
        print(f"collision renames ({len(report['renamed'])}):")
        for r in report["renamed"]:
            print(f"  {r}")
    for w in report["warnings"]:
        print(f"WARNING: {w}")


if __name__ == "__main__":
    main()