#!/usr/bin/env python3
"""Build the website's page from the one list of papers.

Run from anywhere:   python3 _source/build.py

Reads   _source/papers.json         the list of papers, each entered once
        _source/page_template.html  everything on the page that is not a paper
Writes  index.html                 the page GitHub serves

To change a paper, edit papers.json and run this script. Never edit
index.html by hand: the next run overwrites it.

The script stops with an error, and writes nothing, if a file the page
links to (a zip, the CV, the photo) is missing or empty.

The folder name starts with an underscore so that GitHub does not publish
it as part of the site.

Needs only Python 3, no extra packages.
"""

import html
import json
import re
import sys
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
SITE = SOURCE.parent
NEW_TAB = ' target="_blank" rel="noopener noreferrer"'


def esc(text):
    return html.escape(str(text), quote=False)


def link(label, url):
    return '<a href="{}"{}>{}</a>'.format(html.escape(url, quote=True), NEW_TAB, esc(label))


def join_names(names):
    """'A', 'A and B', 'A, B and C'."""
    names = [esc(n) for n in names]
    if len(names) <= 1:
        return "".join(names)
    return ", ".join(names[:-1]) + " and " + names[-1]


def toggle(label, panel_id):
    return '<button type="button" class="toggle" aria-expanded="false" aria-controls="{}">{}</button>'.format(panel_id, label)


def paper_html(p):
    """One paper: title and co-authors, then journal line, then small links and the panels they open."""
    title = '<div class="p-title">{}'.format(link(p["title"], p["url"]))
    if p.get("coauthors"):
        title += ' <span class="with">with {}</span>'.format(join_names(p["coauthors"]))
    title += "</div>"
    venue = []
    if p.get("journal"):
        venue.append("<em>{}</em>, {}".format(esc(p["journal"]), p["year"]))
    if p.get("status"):
        venue.append("{} <em>{}</em>".format(esc(p["status"]["text"]), esc(p["status"]["journal"])))
    if p.get("award"):
        venue.append(esc(p["award"]))
    small, panels = [], []
    if p.get("abstract"):
        small.append(toggle("Abstract", "abs-" + p["id"]))
        panels.append('<div class="more" id="abs-{}">{}</div>'.format(p["id"], esc(p["abstract"])))
    small += [link(x["label"], x["url"]) for x in p.get("links", [])]
    if p.get("media"):
        small.append(toggle("Media", "media-" + p["id"]))
        media = '<span class="dot">\u00b7</span>'.join(link(x["label"], x["url"]) for x in p["media"])
        panels.append('<div class="more" id="media-{}">{}</div>'.format(p["id"], media))
    parts = [title]
    if venue:
        parts.append('<div class="p-venue">{}</div>'.format('<span class="dot">\u00b7</span>'.join(venue)))
    if small:
        parts.append('<div class="p-links">{}</div>'.format("\n".join(small)))
    return '<div class="paper">\n' + "\n".join(parts + panels) + "\n</div>"


def papers_html(papers):
    return "\n\n".join(paper_html(p) for p in papers)


def non_academic_html(items):
    return "\n".join('<p>{} <span class="small">{}, {}</span></p>'.format(link(x["title"], x["url"]), esc(x["outlet"]), x["year"]) for x in items)


def check_local_files(page):
    """Every file on the site that the page points to must exist and not be empty."""
    targets = re.findall(r'(?:href|src)="([^"]+)"', page)
    local = sorted({t for t in targets if "://" not in t and not t.startswith(("#", "mailto:"))})
    bad = [t for t in local if not (SITE / t).is_file() or (SITE / t).stat().st_size == 0]
    if bad:
        sys.exit("STOPPED, nothing written. Missing or empty files the page links to: " + ", ".join(bad))
    return local


def main():
    data = json.loads((SOURCE / "papers.json").read_text(encoding="utf-8"))
    page = (SOURCE / "page_template.html").read_text(encoding="utf-8")
    sections = {
        "working_papers": papers_html(data["working_papers"]),
        "publications": papers_html(data["publications"]),
        "non_refereed": papers_html(data["non_refereed"]),
        "non_academic": non_academic_html(data["non_academic"]),
    }
    for name, content in sections.items():
        slot = "{{" + name + "}}"
        if page.count(slot) != 1:
            sys.exit("STOPPED, nothing written. The template must contain {} exactly once.".format(slot))
        page = page.replace(slot, content)
    note = "<!-- Built by _source/build.py from _source/papers.json and _source/page_template.html. Do not edit by hand. -->"
    page = page.replace("<head>", "<head>\n" + note, 1)
    local = check_local_files(page)
    (SITE / "index.html").write_text(page, encoding="utf-8")
    counts = ", ".join("{} {}".format(len(data[k]), k.replace("_", " ")) for k in sections)
    print("index.html written: {}. {} local files checked.".format(counts, len(local)))


if __name__ == "__main__":
    main()
