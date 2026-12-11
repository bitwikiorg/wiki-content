"""Render the BITwiki project portal's fixed template contract, not arbitrary wikitext."""

import html
import re
from urllib.parse import urlencode, quote

STYLESHEET = "BITwiki portal/styles.css"
PARAM = re.compile(r"\{\{\{(\w+)\|[^{}]*\}\}\}")
PANEL = re.compile(r"\{\{BITwiki portal/Panel\n(.*?)^\}\}\s*", re.M | re.S)
LINK = re.compile(r"\[\[([^\[\]|]+)(?:\|([^\[\]|]+))?\]\]")


def template_body(source):
    head, tag, tail = source.partition("<includeonly>")
    body, end, _ = tail.partition("</includeonly>")
    if not tag or not end or head.strip():
        raise ValueError("Project portal template requires an includeonly body")
    return body


def fill(template, params):
    return PARAM.sub(lambda match: params[match[1]], template)


def fields(source):
    return dict(re.findall(r"^\|(\w+)=([^\n]*)$", source, re.M))


def render_project_portal(source, shell, component, known_titles, headings_by_title):
    source = re.sub(r"\[\[Category:Portals\]\]\s*$", "", source).strip()
    if not source.startswith("{{BITwiki portal\n") or not source.endswith("\n}}"):
        raise ValueError("Expected the dedicated BITwiki portal invocation")
    outer, paths, library, other = re.split(r"^\|(?:paths|library|other)=\n", source[:-3], flags=re.M)
    main = fields(outer)
    templates = template_body(shell), template_body(component)
    main = {k: html.escape(main[k]) for k in ("title", "intro")}

    def link(target, label):
        target, sep, fragment = target.lstrip(":").partition("#")
        if target not in known_titles:
            raise ValueError(f"Unresolved project portal link: {target}")
        if sep and fragment not in headings_by_title.get(target, set()):
            raise ValueError(f"Unresolved project portal heading: {target}#{fragment}")
        href = "#/wiki/" + quote(target.replace(" ", "_"), safe="")
        if sep:
            href += "?" + urlencode({"section": fragment})
        return f'<a href="{html.escape(href, quote=True)}">{html.escape(label)}</a>'

    for name, group in zip(("paths", "library", "other"), (paths, library, other)):
        matches = list(PANEL.finditer(group))
        if not matches or PANEL.sub("", group).strip():
            raise ValueError(f"Expected only project portal panels in {name}")
        panels = []
        for match in matches:
            data, link_lines = match[1].split("|links=\n", 1)
            params = {k: html.escape(fields(data)[k]) for k in ("label", "title", "summary")}
            items = []
            for line in link_lines.splitlines():
                m = LINK.fullmatch(line.removeprefix("* "))
                if not line.startswith("* ") or not m:
                    raise ValueError(f"Project portal panels require one wiki link per bullet: {line}")
                target, label = m.groups()
                items.append(f"<li>{link(target, label or target.lstrip(':').split(':', 1)[-1])}</li>")
            params["links"] = "<ul>" + "".join(items) + "</ul>"
            panels.append(fill(templates[1], params))
        main[name] = "\n".join(panels)

    output = fill(templates[0], main)
    output = re.sub(r"<templatestyles [^>]+/>|__NOTOC__", "", output)
    output = re.sub(r'\[\[(#(bwp-[a-z]+))\|([^\]]+)\]\]',
                    r'<a href="\1" data-bwp-jump="\2">\3</a>', output)
    return output
