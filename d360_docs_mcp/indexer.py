"""Turn the Markdown of a docs page into index entries.

The index stores a short excerpt and a few keywords for each section, not the
page text. scripts/build_index.py fetches the pages and calls this module.
"""

import html
import json
import math
import re

from .docs_index import STOPWORDS

EXCERPT_MAX = 220
KEYWORDS_MAX = 8
SECTION_LEVEL_MAX = 3  # deeper headings are merged into their parent section

_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
_EXPLICIT_ID = re.compile(r'<a\s[^>]*\bid="([^"]+)"[^>]*>\s*</a>')
_HTTP_CALL = re.compile(r"<mark[^>]*>`(GET|POST|PUT|PATCH|DELETE)`</mark>\s*`([^`]+)`")
_WORD = re.compile(r"[a-z][a-z0-9_]{2,}")
_CODE = re.compile(r"(?<![\w.,])\d{3,7}(?![\w,]|\.\d)")
CODES_MAX = 80

# Common words that say nothing about a section. Used for keywords only.
_COMMON = frozenset("""
about above after all also any back been before below both but cannot could does each etc
following get here however into just like make may more most must need new note now once one
ones only other out over per please same see set since some still such than them they through
two under until upon very via were while within without would
""".split())


def clean_text(markdown, end_sentences=True):
    """Remove Markdown, HTML and GitBook markup. Return plain text on one line."""
    text = re.sub(r"\{%.*?%\}", " ", markdown, flags=re.S)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    text = re.sub(r"\S+\.(?:png|jpe?g|gif|svg|webp)\b", " ", text, flags=re.I)  # image file names
    lines = []
    for line in text.split("\n"):
        line = line.strip()
        if re.fullmatch(r"[|\s:-]*", line):
            continue  # blank line or table separator row
        line = re.sub(r"^(>\s*)+", "", line)
        line = re.sub(r"^([*+-]|\d+\.)\s+(\[[ xX]\]\s+)?", "", line)
        line = re.sub(r"^#{1,6}\s+", "", line)
        if "|" in line:
            line = line.replace("|", " ").strip()
        elif end_sentences and line[-1:].isalnum():
            line += "."  # a paragraph or list item with no end punctuation
        lines.append(line)
    text = " ".join(lines)
    text = re.sub(r"\*\*|__|`|\\(?=[_*`#\[\]])", "", text)
    return re.sub(r"\s+", " ", text).strip()


def excerpt(text, limit=EXCERPT_MAX):
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(",;:")
    return cut + "…"


def slugify(heading):
    """The anchor that GitBook gives a heading."""
    slug = re.sub(r"[^a-z0-9]+", "-", heading.lower()).strip("-")
    if slug[:1].isdigit():
        slug = "id-" + slug
    return slug


def _endpoints(block):
    """Read 'METHOD path' pairs from an OpenAPI JSON code block."""
    try:
        document = json.loads(block)
    except ValueError:
        return []
    if not isinstance(document, dict) or not isinstance(document.get("paths"), dict):
        return []
    found = []
    for path, methods in document["paths"].items():
        if isinstance(methods, dict):
            for method in methods:
                if method.lower() in ("get", "post", "put", "patch", "delete"):
                    found.append("%s %s" % (method.upper(), path))
    return found


def parse_page(markdown, url):
    """Split one page into sections.

    Return {"url", "title", "description", "sections"}. Each section has
    "id", "heading", "url", "text" and "endpoint". "text" is the full plain
    text. The caller turns it into an excerpt and keywords, then drops it.
    """
    path = url.split("/docs/", 1)[-1]
    lines = markdown.split("\n")
    # GitBook adds a note for agents at the top and instructions at the end.
    while lines and (not lines[0].strip() or lines[0].startswith("> For the complete documentation index")):
        lines.pop(0)
    for index, line in enumerate(lines):
        if line.strip() == "# Agent Instructions":
            lines = lines[:index]
            break

    title = ""
    sections = []
    current = None
    seen_anchors = {}
    in_fence = False
    fence_lines = []

    def start(heading, anchor):
        section = {
            "id": path + ("#" + anchor if anchor else ""),
            "heading": heading,
            "url": url + ("#" + anchor if anchor else ""),
            "lines": [],
            "endpoints": [],
        }
        sections.append(section)
        return section

    for line in lines:
        if line.lstrip().startswith("```"):
            if in_fence and current is not None:
                current["endpoints"].extend(_endpoints("\n".join(fence_lines)))
            in_fence = not in_fence
            fence_lines = []
            continue
        if in_fence:
            fence_lines.append(line)
            continue

        match = _HEADING.match(line)
        if match:
            level = len(match.group(1))
            raw = match.group(2)
            explicit = _EXPLICIT_ID.search(raw)
            heading = clean_text(raw, end_sentences=False)
            if not title and level == 1:
                title = heading
                current = start(heading, "")
                continue
            anchor = explicit.group(1) if explicit else slugify(heading)
            # GitBook adds -1, -2 and so on to an id that the page already has.
            count = seen_anchors.get(anchor, 0)
            seen_anchors[anchor] = count + 1
            if count:
                anchor = "%s-%d" % (anchor, count)
            if level <= SECTION_LEVEL_MAX or current is None:
                current = start(heading, anchor)
            else:
                current["lines"].append(heading + ".")
            continue

        if current is None:
            current = start(title or path, "")
        for method, target in _HTTP_CALL.findall(line):
            current["endpoints"].append("%s %s" % (method, target))
        current["lines"].append(line)

    # GitBook puts the page description in the first paragraph after the title.
    description = ""
    if sections:
        for line in sections[0]["lines"]:
            if line.strip():
                description = excerpt(clean_text(line), 200)
                break

    result = []
    for section in sections:
        text = clean_text("\n".join(section["lines"]))
        endpoints = []
        for endpoint in section["endpoints"]:
            if endpoint not in endpoints:
                endpoints.append(endpoint)
        if not text and not endpoints:
            continue
        result.append({
            "id": section["id"],
            "heading": section["heading"],
            "url": section["url"],
            "text": text,
            "endpoint": "; ".join(endpoints[:3]),
        })
    return {"url": url, "title": title or path, "description": description, "sections": result}


def _words(text):
    return [word for word in _WORD.findall(text.lower())
            if word not in STOPWORDS and word not in _COMMON]


def finish(pages):
    """Replace each section's full text with an excerpt and keywords, in place.

    Keywords are the words that are frequent in the section and rare in the
    other sections (TF-IDF), and that the heading and excerpt do not show.
    """
    sections = [section for page in pages for section in page["sections"]]
    document_frequency = {}
    for section in sections:
        for word in set(_words(section["text"])):
            document_frequency[word] = document_frequency.get(word, 0) + 1
    total = max(len(sections), 1)

    for section in sections:
        text = section.pop("text")
        section["excerpt"] = excerpt(text)
        shown = set(_words(section["heading"] + " " + section["excerpt"]))
        counts = {}
        for word in _words(text):
            if word not in shown:
                counts[word] = counts.get(word, 0) + 1
        ranked = sorted(
            counts,
            key=lambda word: (-counts[word] * math.log(total / document_frequency[word] + 1), word),
        )
        section["keywords"] = ranked[:KEYWORDS_MAX]
        # Numbers such as error codes and limits, so a search for one finds the section.
        codes = sorted(set(_CODE.findall(text)) - set(_CODE.findall(section["excerpt"])), key=int)
        if codes:
            section["codes"] = codes[:CODES_MAX]
        if not section["endpoint"]:
            del section["endpoint"]
    return pages
