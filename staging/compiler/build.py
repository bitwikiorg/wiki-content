#!/usr/bin/env python3
"""Build a read-only, inspectable staging projection of BITwiki MediaWiki source."""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import shutil
import urllib.parse
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from project_portal import STYLESHEET as PROJECT_PORTAL_STYLESHEET, render_project_portal
from static_query_preview import QUERY_SOURCE as STATIC_QUERY_SOURCE, query_key, result_markup

ROOT = Path(__file__).resolve().parents[2]
FRONTEND_ROOT = ROOT / "staging" / "frontend"
DEFAULT_OUT = ROOT / "build" / "staging"

HEADING_RE = re.compile(r"^(=+)\s*(.*?)\s*\1\s*$", re.MULTILINE)
WIKILINK_RE = re.compile(r"\[\[([^\[\]]+)\]\]")
# Match literal opening names without consuming nested invocations. An
# opening triple brace is a parameter, not a template.
TEMPLATE_RE = re.compile(r"(?<!\{)\{\{(?!\{)\s*([^{}|\n]+)")
CORE_MAGIC_PREFIXES = {"displaytitle", "defaultsort"}
CORE_MAGIC_VARIABLES = {"pagename"}
SMW_PREDEFINED_PROPERTIES = {"Property:Has type", "Property:Imported from", "Property:Property description"}
INVOKE_RE = re.compile(r"\{\{\s*#invoke\s*:\s*([^|}\n]+)", re.IGNORECASE)
CATEGORY_RE = re.compile(r"\[\[Category:([^\]|]+)(?:\|[^\]]*)?\]\]", re.IGNORECASE)
COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
# A reuse closes at "/>" and must not swallow prose up to a later </ref>.
REF_TAG_RE = re.compile(r"<ref\b([^>]*?)(?:>(.*?)</ref\s*>|/\s*>)", re.IGNORECASE | re.DOTALL)
LITERAL_BLOCK_RE = re.compile(
    r"<(pre|nowiki|source|syntaxhighlight)\b[^>]*>.*?</\1\s*>",
    re.IGNORECASE | re.DOTALL,
)


@dataclass(frozen=True)
class NamespaceSpec:
    directory: str
    title_prefix: str
    content_model: str
    kind: str


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def stable_id(title: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", title.casefold()).strip("-") or "page"
    digest = hashlib.sha1(title.encode("utf-8")).hexdigest()[:8]
    return f"{base}-{digest}"


def namespace_specs(manifest: dict[str, Any]) -> list[NamespaceSpec]:
    """Return each repository source surface exactly once."""
    specs: list[NamespaceSpec] = []
    seen_dirs: set[str] = set()

    for namespace, mapping in manifest["mediawiki_substrate"]["source_control_mappings"].items():
        directory = mapping["path"].rstrip("/")
        if directory in seen_dirs:
            continue
        seen_dirs.add(directory)
        specs.append(
            NamespaceSpec(
                directory=directory,
                title_prefix="" if namespace == "Main" else f"{namespace}:",
                content_model=mapping.get("content_model", "wikitext"),
                kind=mapping.get("kind", "namespace"),
            )
        )

    # Some projected title spaces (currently Portal/) are also represented in
    # source_control_mappings. Directory identity wins so transport metadata
    # cannot duplicate staged knowledge objects.
    for namespace, raw_directory in manifest.get("title_projection_paths", {}).items():
        directory = raw_directory.rstrip("/")
        if directory in seen_dirs:
            continue
        seen_dirs.add(directory)
        specs.append(NamespaceSpec(directory, f"{namespace}:", "wikitext", "title projection"))

    return specs


def title_from_path(spec: NamespaceSpec, path: Path) -> str:
    relative = path.relative_to(ROOT / spec.directory)
    local = urllib.parse.unquote(str(relative.with_suffix("")).replace("\\", "/"))
    return f"{spec.title_prefix}{local}"


def content_model_for(spec: NamespaceSpec, path: Path) -> str:
    suffix = path.suffix.casefold()
    if suffix == ".lua":
        return "Scribunto/Lua"
    if suffix == ".css":
        return "CSS"
    if suffix == ".js":
        return "JavaScript"
    if spec.content_model == "smw/schema":
        return "smw/schema"
    return "wikitext"


def split_template_params(raw: str) -> dict[str, str]:
    params: dict[str, str] = {}
    for piece in raw.split("|")[1:]:
        if "=" not in piece:
            continue
        key, value = piece.split("=", 1)
        params[key.strip()] = value.strip()
    return params


def parse_knowledge_object(source: str) -> dict[str, str]:
    match = re.search(r"\{\{\s*Knowledge object\b(.*?)\}\}", source, re.IGNORECASE | re.DOTALL)
    return split_template_params("|" + match.group(1)) if match else {}


def clean_target(target: str) -> str:
    return target.strip().replace("_", " ")


def classify_wikilink(raw: str) -> tuple[str, str | None, str | None]:
    target_part, *label_parts = raw.split("|", 1)
    label = label_parts[0].strip() if label_parts else None
    if "::" in target_part:
        prop, target = target_part.split("::", 1)
        return clean_target(target), prop.strip(), label
    return clean_target(target_part), None, label


def empty_parse() -> dict[str, Any]:
    return {
        "identity": {},
        "headings": [],
        "categories": [],
        "templates": [],
        "transclusions": [],
        "modules": [],
        "properties": [],
        "semantic": [],
        "wikilinks": [],
    }


def semantic_source(source: str) -> str:
    """Remove text MediaWiki treats as literal before semantic extraction.

    Examples inside <pre>, <nowiki>, <source>, or <syntaxhighlight> are source
    documentation, not executable template calls or semantic assertions.
    """
    text = COMMENT_RE.sub("", source)
    return LITERAL_BLOCK_RE.sub("", text)


SMW_QUERY_START_RE = re.compile(r"(?<!\{)\{\{\s*#(?:ask|show|compound_query)\s*:", re.I)


def smw_query_spans(text: str):
    """Find balanced SMW query invocations, without interpreting arguments."""
    search = 0
    while match := SMW_QUERY_START_RE.search(text, search):
        stack = [2]
        pos = match.end()
        while pos < len(text) and stack:
            if text.startswith("{{{", pos):
                stack.append(3)
                pos += 3
            elif text.startswith("{{", pos):
                stack.append(2)
                pos += 2
            elif text.startswith("}" * stack[-1], pos):
                pos += stack.pop()
            else:
                pos += 1
        if stack:
            # Leave malformed source unchanged rather than hiding assertions.
            search = match.end()
            continue
        yield match.start(), pos
        search = pos


def exclude_smw_queries(text: str) -> str:
    """Leave assertion extraction outside balanced SMW query invocations."""
    chunks = []
    cursor = 0
    for start, stop in smw_query_spans(text):
        chunks.append(text[cursor:start])
        cursor = stop
    chunks.append(text[cursor:])
    return " ".join(chunks)


def prepare_read_queries(text: str, projections: dict[str, str]) -> tuple[str, dict[str, str]]:
    literal_spans = [match.span() for match in LITERAL_BLOCK_RE.finditer(text)]
    marker = "@@SMW-PREVIEW"
    while marker in text:
        marker += "-"
    chunks, rendered = [], {}
    cursor = 0
    for start, stop in smw_query_spans(text):
        if any(lo <= start < hi for lo, hi in literal_spans):
            continue
        left = text[text.rfind("\n", 0, start) + 1:start]
        next_line = text.find("\n", stop)
        right = text[stop:len(text) if next_line < 0 else next_line]
        supported = projections.get(query_key(text[start:stop])) if not left.strip() and not right.strip() else None
        token = f"{marker}{len(rendered)}@@"
        chunks.extend((text[cursor:start], "\n" + token + "\n"))
        rendered[token] = supported or '<p class="wikitext-query-note">Semantic MediaWiki query not executed in this static preview. See Source for the query.</p>'
        cursor = stop
    chunks.append(text[cursor:])
    return "".join(chunks), rendered


def parse_page(source: str, relationship_names: set[str]) -> dict[str, Any]:
    text = semantic_source(source)
    identity = parse_knowledge_object(text)
    headings = [
        {"level": len(m.group(1)), "title": re.sub(r"''+", "", m.group(2)).strip()}
        for m in HEADING_RE.finditer(text)
    ]
    categories = sorted({clean_target(item) for item in CATEGORY_RE.findall(text)})

    transclusions = set()
    transclusions.update(clean_target(x) for x in re.findall(r"^\s*\{\{\s*:\s*([^{}|]+?)\s*\}\}\s*$", text, re.MULTILINE))
    transclusions.update(clean_target(x) for x in re.findall(r"^\s*\{\{\s*#lsth\s*:\s*([^{}|]+?)\s*\|[^{}|]+\}\}\s*$", text, re.MULTILINE | re.IGNORECASE))
    templates: set[str] = set()
    for match in TEMPLATE_RE.finditer(text):
        name = match.group(1).strip()
        prefix, colon, _arg = name.partition(":")
        if not name or name.startswith(("#", "!", ":")):
            continue
        if (colon and prefix.strip().casefold() in CORE_MAGIC_PREFIXES) or name.casefold() in CORE_MAGIC_VARIABLES:
            continue
        templates.add(name if ":" in name else f"Template:{name}")

    modules = sorted({f"Module:{clean_target(name)}" for name in INVOKE_RE.findall(text)})
    semantic: list[dict[str, Any]] = []
    wikilinks: set[str] = set()
    # Both declarations and query constraints use property definitions.
    # Only assertions outside queries belong in the semantic edge list.
    properties = {
        f"Property:{prop}"
        for raw in WIKILINK_RE.findall(text)
        for target, prop, _ in [classify_wikilink(raw.strip())]
        if target and prop
    }

    for match in WIKILINK_RE.finditer(exclude_smw_queries(text)):
        target, prop, _label = classify_wikilink(match.group(1).strip())
        if not target:
            continue
        if prop:
            semantic.append(
                {
                    "property": prop,
                    "target": target,
                    "is_relationship": str(prop in relationship_names).lower(),
                }
            )
            continue
        lowered = target.casefold()
        if lowered.startswith(("category:", "file:", "image:")):
            continue
        wikilinks.add(target.lstrip(":"))

    return {
        "identity": identity,
        "headings": headings,
        "categories": categories,
        "templates": sorted(templates),
        "transclusions": sorted(transclusions),
        "modules": modules,
        "properties": sorted(properties),
        "semantic": semantic,
        "wikilinks": sorted(wikilinks),
    }


def inline_markup(
    text: str, relationships: frozenset[str] = frozenset(), known_titles: frozenset[str] = frozenset()
) -> str:
    """Render a deliberately bounded subset of inline wikitext, escaping HTML."""
    escaped = html.escape(text, quote=False)
    escaped = re.sub(r"'''''(.*?)'''''", r"<strong><em>\1</em></strong>", escaped)
    escaped = re.sub(r"'''(.*?)'''", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"''(.*?)''", r"<em>\1</em>", escaped)

    def wiki_link(match: re.Match[str]) -> str:
        target, prop, label = classify_wikilink(html.unescape(match.group(1)))
        if target.casefold().startswith("category:"):
            return ""
        # Links to a section must still locate the canonical page.
        title, _, fragment = target.lstrip(":").partition("#")
        if prop:
            # A labeled assertion using an agreed Page relationship can
            # present the same verified internal anchor as wiki rendering.
            if not label or prop not in relationships or title not in known_titles:
                return html.escape(label or target)
        section = f' data-section="{html.escape(fragment, quote=True)}"' if fragment else ""
        if not title:
            if not fragment:
                return html.escape(label or fragment)
            return f'<a href="#" data-local-section{section}>{html.escape(label or fragment)}</a>'
        return f'<a href="#/page/{stable_id(title)}"{section}>{html.escape(label or title)}</a>'

    escaped = re.sub(r"\[\[([^\[\]]+)\]\]", wiki_link, escaped)

    def external_link(match: re.Match[str]) -> str:
        url = html.unescape(match.group(1))
        label = html.unescape(match.group(2) or url)
        if not url.startswith(("https://", "http://")):
            return html.escape(label)
        return f'<a href="{html.escape(url, quote=True)}" target="_blank" rel="noopener noreferrer">{html.escape(label)}</a>'

    escaped = re.sub(r"\[(https?://[^\s\]]+)(?:\s+([^\]]+))?\]", external_link, escaped)
    # Known inert formatting tags are restored, but arbitrary source HTML stays escaped.
    for tag in ("sub", "sup", "small", "code", "kbd", "samp", "em", "strong", "br"):
        escaped = escaped.replace(f"&lt;{tag}&gt;", f"<{tag}>")
        escaped = escaped.replace(f"&lt;/{tag}&gt;", f"</{tag}>")
    escaped = escaped.replace("&lt;br /&gt;", "<br>").replace("&lt;br/&gt;", "<br>")
    return escaped


def strip_static_metadata(source: str) -> str:
    """Hide known article metadata templates, without pretending to execute templates."""
    text = COMMENT_RE.sub("", source)
    for name in ("Source status", "Knowledge object", "Reading depth"):
        text = re.sub(
            r"\{\{\s*" + re.escape(name) + r"\b.*?\}\}\s*",
            "", text, flags=re.IGNORECASE | re.DOTALL,
        )
    text = re.sub(r"<noinclude>.*?</noinclude>", "", text, flags=re.IGNORECASE | re.DOTALL)
    text = CATEGORY_RE.sub("", text)
    return text


def search_body(source: str) -> str:
    """Derive a searchable plain-text projection; do not change canonical wikitext."""
    text = strip_static_metadata(source)
    text = REF_TAG_RE.sub(" ", text)
    text = re.sub(r"\{\{[^{}]*\}\}", " ", text, flags=re.DOTALL)
    text = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", r"\2", text)
    text = re.sub(r"\[\[([^\]]+)\]\]", r"\1", text)
    text = re.sub(r"\[(https?://[^\s\]]+)(?:\s+([^\]]+))?\]", lambda m: m.group(2) or "", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"''+", "", text)
    return " ".join(text.split())[:12000]



def extract_section(source: str, heading: str) -> str | None:
    """Return a heading's body using bounded heading-level structure."""
    matches = list(HEADING_RE.finditer(source))
    for i, match in enumerate(matches):
        label = re.sub(r"''+", "", match.group(2)).strip()
        if label.casefold() != heading.strip().casefold():
            continue
        end = len(source)
        for later in matches[i + 1:]:
            if len(later.group(1)) <= len(match.group(1)):
                end = later.start()
                break
        return source[match.end():end].strip()
    return None


def expand_static_transclusions(
    source: str, current_title: str, lookup: dict[str, str],
    depth: int = 0, ancestors: frozenset[str] = frozenset(),
) -> str:
    """Preview only standalone canonical page and named-section composition.

    Does not run templates, SMW, Cargo, Lua, parser functions or remote MediaWiki.
    Do not expand example syntax inside pre/nowiki/source blocks.
    """
    if depth >= 4:
        return source
    result: list[str] = []
    literal: str | None = None
    ancestor_set = ancestors | {current_title}

    for line in source.splitlines(keepends=True):
        if literal:
            result.append(line)
            if re.search(r"</" + literal + r"\s*>", line, re.IGNORECASE):
                literal = None
            continue

        opener = re.search(r"<(pre|nowiki|source|syntaxhighlight)\b[^>]*>", line, re.IGNORECASE)
        if opener:
            result.append(line)
            tag = opener.group(1)
            if not re.search(r"</" + tag + r"\s*>", line[opener.end():], re.IGNORECASE):
                literal = tag
            continue

        full = re.fullmatch(r"\s*\{\{\s*:\s*([^{}|]+?)\s*\}\}\s*", line)
        section = re.fullmatch(
            r"\s*\{\{\s*#lsth\s*:\s*([^{}|]+?)\s*\|\s*([^{}|]+?)\s*\}\}\s*",
            line, re.IGNORECASE,
        )
        if not full and not section:
            result.append(line)
            continue

        title = clean_target((full or section).group(1))
        target_source = lookup.get(title)
        if not target_source or title in ancestor_set:
            result.append(f"''Preview cannot resolve transclusion from [[{title}]].''\n")
            continue

        if section:
            heading = section.group(2).strip()
            fragment = extract_section(target_source, heading)
            if fragment is None:
                result.append(f"''Preview cannot find section {heading} in [[{title}]].''\n")
                continue
            result.append(f"\n''Static section preview from [[{title}]] — {heading}:''\n")
            selection = fragment
        else:
            # Core inclusion tags determine what material is transcluded.
            selection = re.sub(r"<noinclude\b[^>]*>.*?</noinclude\s*>", "", target_source, flags=re.IGNORECASE | re.DOTALL)
            only = re.findall(r"<onlyinclude\b[^>]*>(.*?)</onlyinclude\s*>", selection, flags=re.IGNORECASE | re.DOTALL)
            if only:
                selection = "\n".join(only)
            else:
                selection = re.sub(r"</?onlyinclude\s*>", "", selection, flags=re.IGNORECASE)
            selection = re.sub(r"</?includeonly\s*>", "", selection, flags=re.IGNORECASE)
            result.append(f"\n''Static preview transcluded from [[{title}]]:''\n")
        result.append(expand_static_transclusions(selection, title, lookup, depth + 1, ancestor_set))
        result.append("\n")
    return "".join(result)


def render_preview(
    source: str, content_model: str, relationships: frozenset[str] = frozenset(),
    known_titles: frozenset[str] = frozenset(),
    query_projections: dict[str, str] | None = None,
) -> str:
    """Build a readable static preview, not an execution of MediaWiki, SMW or Lua."""
    if content_model != "wikitext":
        return f'<pre class="source-code">{html.escape(source)}</pre>'

    def render_inline(value: str) -> str:
        return inline_markup(value, relationships, known_titles)

    # Keep source examples literal even when they resemble a link, query,
    # reference or metadata template. Restore only escaped text, never markup.
    marker = "@@LITERAL-PREVIEW"
    while marker in source:
        marker += "-"
    nowiki: dict[str, str] = {}
    code_blocks: dict[str, str] = {}

    def protect_literal(match: re.Match[str]) -> str:
        if match.group(1) is None:  # Ordinary comment outside a literal block.
            return ""
        tag = match.group(1).lower()
        if tag not in ("nowiki", "source", "syntaxhighlight"):
            return match[0]
        if tag != "nowiki":
            # Inline forms remain outside this deliberately small renderer.
            line_start = source.rfind("\n", 0, match.start()) + 1
            line_end = source.find("\n", match.end())
            line_end = len(source) if line_end < 0 else line_end
            if source[line_start:match.start()].strip() or source[match.end():line_end].strip():
                return match[0]
        token = f"{marker}{len(nowiki) + len(code_blocks)}@@"
        opening_end = match[0].index(">") + 1
        closing_start = match[0].rfind("<")
        literal = match[0][opening_end:closing_start]
        if tag == "nowiki":
            nowiki[token] = html.escape(literal)
        else:
            literal = literal.removeprefix("\n").removesuffix("\n")
            code_blocks[token] = f'<pre class="source-code"><code>{html.escape(literal)}</code></pre>'
        return token

    source = re.sub(COMMENT_RE.pattern + "|" + LITERAL_BLOCK_RE.pattern,
                    protect_literal, source, flags=re.IGNORECASE | re.DOTALL)
    text, projected_queries = prepare_read_queries(strip_static_metadata(source), query_projections or {})
    refs: list[str] = []
    ref_names: dict[str, int] = {}

    def render_ref(match: re.Match[str]) -> str:
        attributes, content = match.group(1) or "", match.group(2)
        name_match = re.search(r'\bname\s*=\s*["\']([^"\']+)["\']', attributes)
        name = name_match.group(1) if name_match else None
        if content is None:
            index = ref_names.get(name or "")
            return f"@@CITE{index}@@" if index else "[unresolved reference]"
        if name and name in ref_names:
            index = ref_names[name]
        else:
            refs.append(content.strip())
            index = len(refs)
            if name:
                ref_names[name] = index
        return f"@@CITE{index}@@"

    text = REF_TAG_RE.sub(render_ref, text)
    text = re.sub(r"<references\s*/\s*>", "@@REFERENCE_LIST@@", text, flags=re.IGNORECASE)

    output: list[str] = []
    paragraph: list[str] = []
    in_list = False
    in_pre = False
    heading_number = 0

    def flush_paragraph() -> None:
        nonlocal paragraph
        if paragraph:
            joined = " ".join(part.strip() for part in paragraph if part.strip())
            if joined:
                output.append(f"<p>{render_inline(joined)}</p>")
            paragraph = []

    def close_list() -> None:
        nonlocal in_list
        if in_list:
            output.append("</ul>")
            in_list = False

    for raw_line in text.splitlines():
        line = raw_line.rstrip()
        if line.strip() == "<pre>":
            flush_paragraph()
            close_list()
            output.append('<pre class="source-code">')
            in_pre = True
            continue
        if line.strip() == "</pre>":
            output.append("</pre>")
            in_pre = False
            continue
        if in_pre:
            output.append(html.escape(line) + "\n")
            continue

        if line.strip() in code_blocks:
            flush_paragraph()
            close_list()
            output.append(line.strip())
            continue

        if line.strip() in projected_queries:
            flush_paragraph()
            close_list()
            output.append(projected_queries[line.strip()])
            continue

        heading = re.match(r"^(=+)\s*(.*?)\s*\1\s*$", line)
        if heading:
            flush_paragraph()
            close_list()
            heading_number += 1
            level = min(max(len(heading.group(1)) + 1, 2), 6)
            output.append(f'<h{level} id="section-{heading_number}">{render_inline(heading.group(2))}</h{level}>')
            continue

        if re.match(r"^\*+\s+", line):
            flush_paragraph()
            if not in_list:
                output.append("<ul>")
                in_list = True
            output.append(f"<li>{render_inline(re.sub(r'^\*+\s+', '', line))}</li>")
            continue

        if line.startswith(("{|", "|-", "|}", "!", "|")):
            flush_paragraph()
            close_list()
            output.append(f'<div class="wikitext-raw-line">{render_inline(line)}</div>')
            continue

        if not line.strip():
            flush_paragraph()
            close_list()
            continue
        paragraph.append(line)

    flush_paragraph()
    close_list()
    markup = "\n".join(output)
    for number in range(1, len(refs) + 1):
        markup = markup.replace(
            f"@@CITE{number}@@",
            f'<sup class="citation"><a href="#reference-{number}" aria-label="Reference {number}">[{number}]</a></sup>',
        )
    if refs:
        citations = '<ol class="references">' + "".join(
            f'<li id="reference-{i}">{render_inline(value)}</li>'
            for i, value in enumerate(refs, 1)
        ) + "</ol>"
        if "@@REFERENCE_LIST@@" in markup:
            markup = markup.replace("<p>@@REFERENCE_LIST@@</p>", citations)
            markup = markup.replace("@@REFERENCE_LIST@@", citations)
        else:
            markup += '\n<h3>References</h3>\n' + citations
    markup = markup.replace("<p>@@REFERENCE_LIST@@</p>", "").replace("@@REFERENCE_LIST@@", "")
    for token, value in (nowiki | code_blocks).items():
        markup = markup.replace(token, value)
    return markup


def namespace_name(title: str) -> str:
    return title.split(":", 1)[0] if ":" in title else "Main"


def resolve_target(raw_target: str, known_titles: set[str]) -> str | None:
    target = clean_target(raw_target).lstrip(":")
    if target in known_titles:
        return target
    if target:
        candidate = target[0].upper() + target[1:]
        if candidate in known_titles:
            return candidate
    return None


def validate_identity(identity: dict[str, str], schema: dict[str, Any]) -> list[dict[str, str]]:
    # Mirror the source-controlled Lua contract: missing metadata is valid;
    # novel type/domain terms request review, while an asserted invalid
    # epistemic standing is an error. This does not evaluate evidential truth.
    issues: list[dict[str, str]] = []
    controlled = {
        "entity_type": set(schema.get("entity_types", [])),
        "domain": set(schema.get("domains", [])),
        "status": set(schema.get("epistemic_statuses", [])),
    }
    for field, allowed in controlled.items():
        value = (identity.get(field) or "").strip()
        values = [item.strip() for item in value.split(",")] if field == "domain" else [value]
        severity = "error" if field == "status" else "warning"
        for item in values:
            if item and item not in allowed:
                issues.append({"severity": severity, "code": "invalid_controlled_value", "field": field, "value": item})
    return issues


def collect_pages(manifest: dict[str, Any], schema: dict[str, Any]) -> list[dict[str, Any]]:
    relationships = set(schema.get("relationships", {}).keys())
    pages: list[dict[str, Any]] = []
    allowed_suffixes = {".mediawiki", ".lua", ".css", ".js"}

    for spec in namespace_specs(manifest):
        directory = ROOT / spec.directory
        if not directory.exists():
            continue
        for path in sorted(p for p in directory.rglob("*") if p.is_file() and p.suffix.casefold() in allowed_suffixes):
            title = title_from_path(spec, path)
            source = path.read_text(encoding="utf-8")
            model = content_model_for(spec, path)
            parsed = parse_page(source, relationships) if model == "wikitext" else empty_parse()
            issues = validate_identity(parsed["identity"], schema)
            pages.append(
                {
                    "id": stable_id(title),
                    "title": title,
                    "namespace": namespace_name(title),
                    "source_path": str(path.relative_to(ROOT)).replace("\\", "/"),
                    "content_model": model,
                    "projection_kind": spec.kind,
                    "source": source,
                    "preview_html": render_preview(source, model),
                    "parsed": parsed,
                    "validation": {
                        "status": "error" if any(issue["severity"] == "error" for issue in issues) else "pass",
                        "issues": issues,
                    },
                }
            )

    # Render authored reusable sections from repository source, not from a second truth store.
    source_by_title = {page["title"]: page["source"] for page in pages if page["content_model"] == "wikitext"}
    known_titles = frozenset(page["title"] for page in pages)
    link_properties = frozenset(relationships)
    headings_by_title = {page["title"]: {h["title"] for h in page["parsed"]["headings"]} for page in pages}
    for page in pages:
        if page["title"] == "Portal:BITwiki":
            page["preview_html"] = render_project_portal(
                page["source"], source_by_title["Template:BITwiki portal"],
                source_by_title["Template:BITwiki portal/Panel"], known_titles, headings_by_title,
            )
            continue
        if page["content_model"] == "wikitext":
            read_source = page["source"]
            if page["title"] == "Main Page" and "{{Main page layout" in read_source:
                # The static app does not execute native templates or special pages.
                read_source = (ROOT / "staging/compiler/main-page-preview.wikitext").read_text(encoding="utf-8")
            expanded = expand_static_transclusions(read_source, page["title"], source_by_title)
            page["preview_html"] = render_preview(expanded, "wikitext", link_properties, known_titles)

    ids = [page["id"] for page in pages]
    titles = [page["title"] for page in pages]
    paths = [page["source_path"] for page in pages]
    if len(ids) != len(set(ids)) or len(titles) != len(set(titles)) or len(paths) != len(set(paths)):
        raise RuntimeError("staging projection produced duplicate page ids, titles, or source paths")
    return pages


def build_graph(pages: list[dict[str, Any]], relationships: set[str]) -> dict[str, Any]:
    known_titles = {page["title"] for page in pages}
    id_by_title = {page["title"]: page["id"] for page in pages}
    edges: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str, str]] = set()

    def add(source: str, target_title: str, edge_type: str, layer: str, resolved: bool) -> None:
        key = (source, target_title, edge_type, layer)
        if key in seen:
            return
        seen.add(key)
        target_id = id_by_title.get(target_title)
        edges.append(
            {
                "source": source,
                "target": target_id,
                "target_title": target_title,
                "type": edge_type,
                "layer": layer,
                "resolved": bool(target_id) and resolved,
            }
        )

    for page in pages:
        source_id = page["id"]
        parsed = page["parsed"]
        for target in parsed["wikilinks"]:
            resolved = resolve_target(target, known_titles)
            add(source_id, resolved or target, "Wiki link", "structural", bool(resolved))
        for category in parsed["categories"]:
            target = f"Category:{category}"
            add(source_id, target, "Category", "structural", target in known_titles)
        for template in parsed["templates"]:
            add(source_id, template, "Template", "runtime", template in known_titles)
        for transclusion in parsed["transclusions"]:
            resolved = resolve_target(transclusion, known_titles)
            add(source_id, resolved or transclusion, "Transcludes", "runtime", bool(resolved))
        for module in parsed["modules"]:
            add(source_id, module, "Invokes", "runtime", module in known_titles)
        for prop in parsed["properties"]:
            # Built-in declarations still belong in parsed source metadata,
            # but no repository Property page is required to install them.
            if prop in known_titles or prop not in SMW_PREDEFINED_PROPERTIES:
                add(source_id, prop, "Uses property", "runtime", prop in known_titles)
        for semantic in parsed["semantic"]:
            if semantic["property"] in relationships:
                resolved = resolve_target(semantic["target"], known_titles)
                add(source_id, resolved or semantic["target"], semantic["property"], "semantic", bool(resolved))

    nodes = [
        {
            "id": page["id"],
            "title": page["title"],
            "namespace": page["namespace"],
            "entity_type": page["parsed"]["identity"].get("entity_type"),
            "domain": page["parsed"]["identity"].get("domain"),
        }
        for page in pages
    ]
    return {"nodes": nodes, "edges": edges}


def promotion_model(page: dict[str, Any], manifest: dict[str, Any]) -> dict[str, Any]:
    mapping = manifest["mediawiki_substrate"]["source_control_mappings"].get(page["namespace"])
    parsed = page["parsed"]
    return {
        "target_title": page["title"],
        "namespace": page["namespace"],
        "content_model": page["content_model"],
        "source_path": page["source_path"],
        "deployable": bool(mapping and mapping.get("kind") == "namespace"),
        "validation_status": page["validation"]["status"],
        "dependencies": sorted(set(parsed["templates"] + parsed["modules"] + parsed["properties"])),
        "deployment_executor": manifest["mediawiki_substrate"]["deployment_contract"]["executor"],
        "write_policy": manifest["mediawiki_substrate"]["deployment_contract"]["existing_page_policy"],
        "live_comparison": "not evaluated by static staging build",
    }



def apply_static_query_previews(pages: list[dict[str, Any]], graph: dict, relationships: frozenset[str]) -> None:
    """Attach exact read views after constructing the existing source graph."""
    sources = {p["title"]: p["source"] for p in pages if p["content_model"] == "wikitext"}
    domains = {p["title"]: p["parsed"]["identity"].get("domain", "") for p in pages}
    for page in pages:
        title = page["title"]
        if title not in STATIC_QUERY_SOURCE or title not in sources:
            continue
        expanded = expand_static_transclusions(sources[title], title, sources)
        page["preview_html"] = render_preview(
            expanded, "wikitext", relationships, frozenset(sources),
            query_projections=result_markup(title, graph, domains),
        )


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def build(
    out_dir: Path, *, evidence_subject: str | None = None, evidence_ledgers: list[Path] | None = None,
) -> dict[str, Any]:
    manifest = load_json(ROOT / "manifest.json")
    schema = load_json(ROOT / "bitwiki-runtime-schema.json")
    pages = collect_pages(manifest, schema)
    relationships = frozenset(schema.get("relationships", {}).keys())
    graph = build_graph(pages, relationships)
    apply_static_query_previews(pages, graph, relationships)

    evidence = None
    if evidence_subject is not None or evidence_ledgers:
        if not evidence_subject or not evidence_ledgers:
            raise ValueError("evidence subject and at least one ledger must be provided together")
        from evidence_preview import collect_preview, write_preview
        # Reject bad inputs before replacing any generated output.
        evidence = collect_preview(ROOT, graph, evidence_subject, evidence_ledgers)

    site = out_dir / "site"
    data_dir = site / "data"
    if out_dir.exists():
        shutil.rmtree(out_dir)
    data_dir.mkdir(parents=True, exist_ok=True)

    page_index: list[dict[str, Any]] = []
    ontology: list[dict[str, Any]] = []
    for page in pages:
        write_json(data_dir / "page" / f"{page['id']}.json", {**page, "promotion": promotion_model(page, manifest)})
        page_index.append(
            {
                "id": page["id"],
                "title": page["title"],
                "namespace": page["namespace"],
                "source_path": page["source_path"],
                "content_model": page["content_model"],
                "knowledge_object": "Template:Knowledge object" in page["parsed"]["templates"],
                "entity_type": page["parsed"]["identity"].get("entity_type"),
                "domain": page["parsed"]["identity"].get("domain"),
                "status": page["parsed"]["identity"].get("status"),
                "validation_status": page["validation"]["status"],
            }
        )
        if page["parsed"]["identity"]:
            ontology.append(
                {
                    "id": page["id"],
                    "title": page["title"],
                    **page["parsed"]["identity"],
                    "semantic": page["parsed"]["semantic"],
                }
            )

    write_json(data_dir / "pages.json", page_index)
    write_json(data_dir / "ontology.json", {"schema": schema, "objects": ontology})
    write_json(data_dir / "graph.json", graph)
    write_json(
        data_dir / "search.json",
        [
            {
                "id": page["id"],
                "title": page["title"],
                "namespace": page["namespace"],
                "headings": [h["title"] for h in page["parsed"]["headings"]],
                "entity_type": page["parsed"]["identity"].get("entity_type"),
                "domain": page["parsed"]["identity"].get("domain"),
                "body": search_body(page["source"]) if page["content_model"] == "wikitext" else "",
            }
            for page in pages
        ],
    )

    for name in ("index.html", "styles.css", "app.js"):
        shutil.copy2(FRONTEND_ROOT / name, site / name)
    shutil.copy2(ROOT / "Template" / PROJECT_PORTAL_STYLESHEET, site / "bitwiki-project-portal.css")
    # Publish only the reviewed standalone Ophanim study, not arbitrary repository HTML.
    ophanim_source = ROOT / "assets" / "ophanim"
    ophanim_site = site / "ophanim"
    ophanim_site.mkdir()
    for name in ("ophanim-8.html", "BITwiki Ophanim recursive geometry.svg"):
        shutil.copy2(ophanim_source / name, ophanim_site / name)
    common_css = ROOT / "MediaWiki" / "Common.css"
    if common_css.exists():
        shutil.copy2(common_css, site / "mediawiki-common.css")
    else:
        (site / "mediawiki-common.css").write_text("", encoding="utf-8")

    meta = {
        "project": "BITwiki staging workbench",
        "source_repository": manifest["repository"],
        "source_sha": os.environ.get("GITHUB_SHA", "local"),
        "page_count": len(pages),
        "ontology_object_count": len(ontology),
        "graph_node_count": len(graph["nodes"]),
        "graph_edge_count": len(graph["edges"]),
        "authority": "inspection projection only; MediaWiki source remains unchanged",
    }
    if evidence is not None:
        write_preview(site, *evidence)
        meta["evidence_preview"] = "evidence/index.html"
    write_json(data_dir / "build-meta.json", meta)
    (site / ".nojekyll").write_text("", encoding="utf-8")
    return meta


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--evidence-subject", help="opt in to a single article evidence preview")
    parser.add_argument("--evidence-ledger", action="append", type=Path,
                        help="reviewed JSON ledger from data/reference-audit/; repeat as needed")
    args = parser.parse_args()
    try:
        meta = build(args.out.resolve(), evidence_subject=args.evidence_subject,
                     evidence_ledgers=args.evidence_ledger)
    except (ValueError, OSError) as err:
        parser.exit(2, f"Staging build failed: {err}\n")
    print(json.dumps(meta, indent=2))
    if meta["page_count"] == 0:
        raise SystemExit("staging compiler found no source pages")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
