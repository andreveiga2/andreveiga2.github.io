#!/usr/bin/env python3
"""Build the website's page and the CV's paper sections from the one list of papers.

Run from anywhere:   python3 _source/build.py
To try a look first: python3 _source/build.py --preview cards
                     (writes preview_cards.html, which is never published)

The published look is the "layout" line of papers.json: "list", or "cards"
(one card per paper, with its picture from images/ where the list names one).

Reads   _source/papers.json         the list of papers, each entered once
        _source/page_template.html  everything on the page that is not a paper
        Veiga_CV.tex                the CV, written by hand except its paper sections
Writes  index.html                  the page GitHub serves
        Veiga_CV.tex                only between its "BUILT FROM LIST" marker lines
        Veiga_CV.pdf                compiled in a temporary folder, so no leftovers land here

To change a paper, edit papers.json and run this script. Never edit index.html,
or the marked sections of the CV, by hand: the next run overwrites them.

The script stops with an error, and writes nothing, if a file the page links to
(a zip, the CV, the photo) is missing or empty, or if the CV does not compile.

The folder name starts with an underscore so that GitHub does not publish it
as part of the site.

Needs Python 3 and, for the CV's PDF, a LaTeX installation with latexmk.
"""

import html
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
SITE = SOURCE.parent
CV = "Veiga_CV"
NEW_TAB = ' target="_blank" rel="noopener noreferrer"'
DOT = '<span class="dot">·</span>'


def stop(message):
    sys.exit("STOPPED. " + message)


def paper_url(p):
    """Published papers link to their DOI, the others to the address given."""
    return "https://doi.org/" + p["doi"] if p.get("doi") else p["url"]


def join_names(names):
    """'A', 'A and B', 'A, B and C'."""
    if len(names) <= 1:
        return "".join(names)
    return ", ".join(names[:-1]) + " and " + names[-1]


# ---------------------------------------------------------------- the page

def esc(text):
    return html.escape(str(text), quote=False)


def link(label, url):
    return '<a href="{}"{}>{}</a>'.format(html.escape(url, quote=True), NEW_TAB, esc(label))


def toggle(label, panel_id):
    return '<button type="button" class="toggle" aria-expanded="false" aria-controls="{}">{}</button>'.format(panel_id, label)


def paper_html(p, layout):
    """One paper: title and co-authors, then journal line, then small links and the panels they open.
    In the "cards" layout a paper with a picture shows it on the left."""
    title = '<div class="p-title">{}'.format(link(p["title"], paper_url(p)))
    if p.get("coauthors"):
        title += ' <span class="with">with {}</span>'.format(esc(join_names(p["coauthors"])))
    title += "</div>"
    venue = []
    if p.get("journal"):
        venue.append("<em>{}</em>, {}".format(esc(p["journal"]), p["year"]))
    if p.get("status"):
        venue.append("{} <em>{}</em>".format(esc(p["status"]["text"]), esc(p["status"]["journal"])))
    small, panels = [], []
    if p.get("abstract"):
        small.append(toggle("Abstract", "abs-" + p["id"]))
        panels.append('<div class="more" id="abs-{}">{}</div>'.format(p["id"], esc(p["abstract"])))
    small += [link(x["label"], x["url"]) for x in p.get("links", [])]
    if p.get("media"):
        small.append(toggle("Media", "media-" + p["id"]))
        media = DOT.join(link(x["label"], x["url"]) for x in p["media"])
        panels.append('<div class="more" id="media-{}">{}</div>'.format(p["id"], media))
    parts = [title]
    if venue:
        parts.append('<div class="p-venue">{}</div>'.format(DOT.join(venue)))
    if p.get("award"):
        parts.append('<div class="p-venue">{}</div>'.format(esc(p["award"])))   # on its own line, under the journal
    if small:
        parts.append('<div class="p-links">{}</div>'.format("\n".join(small)))
    body = "\n".join(parts + panels)
    if layout == "cards" and p.get("image"):
        picture = '<a class="p-img" href="{0}"{1}><img src="{0}" alt="{2}" loading="lazy"></a>'.format(
            html.escape(p["image"], quote=True), NEW_TAB, esc(p.get("image_note", "Figure from the paper")))
        return '<div class="paper has-img">\n' + picture + '\n<div class="p-body">\n' + body + "\n</div>\n</div>"
    return '<div class="paper">\n' + body + "\n</div>"


def papers_html(papers, layout):
    return "\n\n".join(paper_html(p, layout) for p in papers)


def non_academic_html(items):
    return "\n".join('<p>{} <span class="small">{}, {}</span></p>'.format(link(x["title"], x["url"]), esc(x["outlet"]), x["year"]) for x in items)


def check_local_files(page):
    """Every file on the site that the page points to must exist and not be empty."""
    targets = re.findall(r'(?:href|src)="([^"]+)"', page)
    local = sorted({t for t in targets if "://" not in t and not t.startswith(("#", "mailto:"))})
    bad = [t for t in local if not (SITE / t).is_file() or (SITE / t).stat().st_size == 0]
    if bad:
        stop("Nothing written. Missing or empty files the page links to: " + ", ".join(bad))
    return local


def build_page(data, layout):
    if layout not in ("list", "cards"):
        stop("Nothing written. The layout must be \"list\" or \"cards\", not \"{}\".".format(layout))
    page = (SOURCE / "page_template.html").read_text(encoding="utf-8")
    sections = {
        "layout": layout,
        "working_papers": papers_html(data["working_papers"], layout),
        "publications": papers_html(data["publications"], layout),
        "non_refereed": papers_html(data["non_refereed"], layout),
        "non_academic": non_academic_html(data["non_academic"]),
    }
    for name, content in sections.items():
        slot = "{{" + name + "}}"
        if page.count(slot) != 1:
            stop("Nothing written. The template must contain {} exactly once.".format(slot))
        page = page.replace(slot, content)
    note = "<!-- Built by _source/build.py from _source/papers.json and _source/page_template.html. Do not edit by hand. -->"
    page = page.replace("<head>", "<head>\n" + note, 1)
    return page, check_local_files(page)


# ---------------------------------------------------------------- the CV

TEX_SPECIAL = {"&": r"\&", "%": r"\%", "#": r"\#", "_": r"\_", "$": r"\$",
               "ä": r'\"a', "ö": r'\"o', "ü": r'\"u', "é": r"\'e", "è": r"\`e", "á": r"\'a", "ç": r"\c{c}",
               "’": "'", "–": "--"}


def tex(text):
    out = "".join(TEX_SPECIAL.get(ch, ch) for ch in str(text))
    odd = sorted({ch for ch in out if ord(ch) > 127})
    if odd:
        stop("Nothing written. The CV cannot print these characters yet, add them to TEX_SPECIAL in build.py: " + " ".join(odd))
    return out


def cv_item(p, show_journal):
    lines = [tex(p["title"])]
    if p.get("coauthors"):
        lines.append("with " + tex(join_names(p["coauthors"])))
    if show_journal and p.get("journal"):
        lines.append(r"\textbf{%s}, %s" % (tex(p["journal"]), p["year"]))
    if show_journal and p.get("award"):
        lines.append(tex(p["award"]))
    return r"\item " + " \\\\\n".join(lines)


def build_cv(data):
    """Replace the text between the marker lines of each paper section of the CV."""
    text = (SITE / (CV + ".tex")).read_text(encoding="utf-8")
    sections = {
        "working_papers": [cv_item(p, False) for p in data["working_papers"]],
        "publications": [cv_item(p, True) for p in data["publications"]],
        "non_refereed": [cv_item(p, True) for p in data["non_refereed"]],
    }
    for name, items in sections.items():
        begin = "% BEGIN BUILT FROM LIST: {} (do not edit by hand, edit _source/papers.json)".format(name)
        end = "% END BUILT FROM LIST: {}".format(name)
        if text.count(begin) != 1 or text.count(end) != 1:
            stop("Nothing written. Veiga_CV.tex must contain these two marker lines once each:\n  {}\n  {}".format(begin, end))
        a, b = text.index(begin) + len(begin), text.index(end)
        text = text[:a] + "\n\n" + "\n\n".join(items) + "\n\n" + text[b:]
    return text


def compile_cv(cv_text):
    """Compile the CV in a temporary folder and return the PDF's bytes."""
    latexmk = shutil.which("latexmk") or ("/Library/TeX/texbin/latexmk" if Path("/Library/TeX/texbin/latexmk").exists() else None)
    if not latexmk:
        stop("Nothing written. latexmk was not found, so the CV's PDF cannot be rebuilt on this computer.")
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / (CV + ".tex")).write_text(cv_text, encoding="utf-8")
        env = dict(**__import__("os").environ)
        env["PATH"] = str(Path(latexmk).parent) + ":" + env.get("PATH", "")
        run = subprocess.run([latexmk, "-pdf", "-interaction=nonstopmode", "-halt-on-error", CV + ".tex"],
                             cwd=folder, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        pdf = Path(folder) / (CV + ".pdf")
        if run.returncode != 0 or not pdf.is_file():
            tail = run.stdout.decode("utf-8", "replace")[-1500:]
            stop("Nothing written. The CV did not compile. End of LaTeX's output:\n" + tail)
        return pdf.read_bytes()


# ---------------------------------------------------------------- run

def main():
    data = json.loads((SOURCE / "papers.json").read_text(encoding="utf-8"))
    for section in ("working_papers", "publications", "non_refereed"):
        for p in data[section]:
            names = p.get("coauthors", [])
            if names != sorted(names, key=lambda n: n.split()[-1]):
                stop("Nothing written. Co-authors of '{}' are not in alphabetical order.".format(p["title"]))
    if "--preview" in sys.argv:
        layout = sys.argv[sys.argv.index("--preview") + 1]
        page, local = build_page(data, layout)
        name = "preview_{}.html".format(layout)
        (SITE / name).write_text(page, encoding="utf-8")
        print("{} written, for looking only: git ignores it, so it is never published. {} local files checked.".format(name, len(local)))
        return
    page, local = build_page(data, data.get("layout", "list"))
    cv_text = build_cv(data)
    cv_changed = cv_text != (SITE / (CV + ".tex")).read_text(encoding="utf-8")
    pdf = compile_cv(cv_text) if (cv_changed or "--cv" in sys.argv) else None
    # everything succeeded: now write
    (SITE / "index.html").write_text(page, encoding="utf-8")
    if cv_changed:
        (SITE / (CV + ".tex")).write_text(cv_text, encoding="utf-8")
    if pdf:
        (SITE / (CV + ".pdf")).write_bytes(pdf)
    counts = ", ".join("{} {}".format(len(data[k]), k.replace("_", " ")) for k in ("working_papers", "publications", "non_refereed", "non_academic"))
    print("index.html written: {}. {} local files checked.".format(counts, len(local)))
    print("CV: paper sections {}, PDF {}.".format("rewritten" if cv_changed else "unchanged", "recompiled" if pdf else "left as it was"))


if __name__ == "__main__":
    main()
