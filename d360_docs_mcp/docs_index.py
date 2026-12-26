"""Load the committed docs index and search it.

The index holds, for each section of a page: the URL, the heading, a short
excerpt and a list of keywords. It does not hold the full page text. The
search is a keyword search with field weights and inverse document frequency.
It is deterministic and needs no network.
"""

import json
import math
import os
import re

DEFAULT_INDEX_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "docs_index.json"
)

STOPWORDS = frozenset("""
a an and are as at be by can do for from has have how i if in is it its not of on or our should
that the their then there these this to use used using was we what when where which who will with
you your
""".split())

_TOKEN = re.compile(r"[a-z0-9]+")

# Weight of a query term match in each field of a section.
_WEIGHTS = (("heading", 3.0), ("title", 2.0), ("keywords", 2.0), ("endpoint", 2.0),
            ("codes", 2.0), ("description", 1.0), ("excerpt", 1.0))


def tokenize(text):
    """Lowercase words without stopwords, with plural endings removed."""
    tokens = []
    for token in _TOKEN.findall(text.lower()):
        if token in STOPWORDS:
            continue
        if len(token) > 4 and token.endswith("ies"):
            token = token[:-3] + "y"
        elif len(token) > 3 and token.endswith("s") and not token.endswith(("ss", "us", "is")):
            token = token[:-1]
        tokens.append(token)
    return tokens


class DocsIndex:
    def __init__(self, data):
        self.meta = {
            "source": data.get("source"),
            "built_at": data.get("built_at"),
            "pages": len(data.get("pages", [])),
            "sections": 0,
        }
        self.pages = {}
        self.sections = []
        self._by_id = {}
        self._by_url = {}
        for page in data.get("pages", []):
            self.pages[page["url"]] = page
            for section in page.get("sections", []):
                entry = {
                    "id": section["id"],
                    "url": section["url"],
                    "page_url": page["url"],
                    "title": page["title"],
                    "description": page.get("description", ""),
                    "heading": section["heading"],
                    "excerpt": section.get("excerpt", ""),
                    "keywords": section.get("keywords", []),
                    "endpoint": section.get("endpoint", ""),
                    "codes": section.get("codes", []),
                }
                entry["_fields"] = {
                    "heading": tokenize(entry["heading"]),
                    "title": tokenize(entry["title"]),
                    "keywords": tokenize(" ".join(entry["keywords"])),
                    "endpoint": tokenize(entry["endpoint"]),
                    "codes": entry["codes"],
                    "description": tokenize(entry["description"]),
                    "excerpt": tokenize(entry["excerpt"]),
                }
                self.sections.append(entry)
                self._by_id[entry["id"]] = entry
                self._by_url[entry["url"]] = entry
        self.meta["sections"] = len(self.sections)

        document_frequency = {}
        for entry in self.sections:
            for token in {token for tokens in entry["_fields"].values() for token in tokens}:
                document_frequency[token] = document_frequency.get(token, 0) + 1
        total = max(len(self.sections), 1)
        self._idf = {
            token: math.log(1 + (total - count + 0.5) / (count + 0.5))
            for token, count in document_frequency.items()
        }

    @classmethod
    def load(cls, path=None):
        path = path or os.environ.get("D360_DOCS_INDEX") or DEFAULT_INDEX_PATH
        with open(path, encoding="utf-8") as handle:
            return cls(json.load(handle))

    @staticmethod
    def public(entry):
        """The fields of a section that a tool result shows."""
        result = {key: entry[key] for key in ("id", "title", "heading", "url", "excerpt")}
        if entry["keywords"]:
            result["keywords"] = entry["keywords"]
        if entry["endpoint"]:
            result["endpoint"] = entry["endpoint"]
        return result

    def search(self, query, limit=5):
        terms = []
        for token in tokenize(query):
            if token not in terms:
                terms.append(token)
        scored = []
        for entry in self.sections:
            score = 0.0
            matched = []
            for term in terms:
                term_score = 0.0
                for field, weight in _WEIGHTS:
                    count = entry["_fields"][field].count(term)
                    if count:
                        # Saturate repeats so one long field does not dominate.
                        term_score += weight * (count / (count + 1.0))
                if term_score:
                    matched.append(term)
                    score += term_score * self._idf.get(term, 0.0)
            if matched:
                # Prefer sections that match more of the query.
                score *= len(matched) / len(terms)
                scored.append((-score, entry["id"], entry, matched))
        scored.sort(key=lambda item: (item[0], item[1]))
        results = []
        for negative_score, _, entry, matched in scored[:limit]:
            result = self.public(entry)
            result["score"] = round(-negative_score, 3)
            result["matched_terms"] = matched
            results.append(result)
        return {"total_matches": len(scored), "results": results}

    def get(self, reference):
        """Find a section by id or URL, or a page by URL. Return None if absent."""
        reference = reference.strip()
        entry = self._by_id.get(reference) or self._by_url.get(reference)
        if entry:
            result = self.public(entry)
            result["kind"] = "section"
            result["page_url"] = entry["page_url"]
            result["markdown_url"] = entry["page_url"] + ".md"
            return result
        page_url = reference.split("#", 1)[0].rstrip("/")
        if page_url.endswith(".md"):
            page_url = page_url[:-3]
        page = self.pages.get(page_url)
        if page is None:
            return None
        return {
            "kind": "page",
            "title": page["title"],
            "description": page.get("description", ""),
            "url": page["url"],
            "markdown_url": page["url"] + ".md",
            "sections": [
                {"id": section["id"], "heading": section["heading"], "url": section["url"],
                 "excerpt": section.get("excerpt", "")}
                for section in page.get("sections", [])
            ],
        }
