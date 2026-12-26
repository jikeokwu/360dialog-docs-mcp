#!/usr/bin/env python3
"""Build data/docs_index.json from the public pages of docs.360dialog.com.

    python3 scripts/build_index.py

The script reads the page list in data/pages.txt. It asks robots.txt for
permission, fetches the Markdown version of each page, and waits between
requests. It stores a short excerpt and keywords for each section. It does
not store the page text.
"""

import argparse
import datetime
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import urllib.robotparser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from d360_docs_mcp import indexer  # noqa: E402

BASE = "https://docs.360dialog.com/docs"
USER_AGENT = "docs-index-builder/0.1 (python-urllib)"


def read_page_list(path):
    with open(path, encoding="utf-8") as handle:
        lines = [line.strip() for line in handle]
    return [line for line in lines if line and not line.startswith("#")]


def dump(index):
    """JSON with one line for each list of plain strings, so the file is easy to read."""
    text = json.dumps(index, indent=1, ensure_ascii=False)
    return re.sub(
        r"\[\n\s+((?:\"[^\"\n]*\",\n\s+)*\"[^\"\n]*\")\n\s+\]",
        lambda match: "[" + re.sub(r",\n\s+", ", ", match.group(1)) + "]",
        text,
    )


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/markdown"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--pages", default=os.path.join(ROOT, "data", "pages.txt"))
    parser.add_argument("--out", default=os.path.join(ROOT, "data", "docs_index.json"))
    parser.add_argument("--delay", type=float, default=1.5, help="seconds between requests")
    parser.add_argument("--cache", help="folder for the fetched Markdown, to rebuild with no new requests")
    arguments = parser.parse_args()

    robots = urllib.robotparser.RobotFileParser()
    robots.parse(fetch("https://docs.360dialog.com/robots.txt").splitlines())

    pages = []
    skipped = []
    for path in read_page_list(arguments.pages):
        url = "%s/%s" % (BASE, path)
        markdown_url = url + ".md"
        if not robots.can_fetch(USER_AGENT, markdown_url):
            skipped.append((path, "robots.txt does not allow it"))
            continue
        cached = os.path.join(arguments.cache, path.replace("/", "__") + ".md") if arguments.cache else None
        if cached and os.path.exists(cached):
            with open(cached, encoding="utf-8") as handle:
                markdown = handle.read()
        else:
            time.sleep(arguments.delay)
            try:
                markdown = fetch(markdown_url)
            except (urllib.error.URLError, UnicodeDecodeError) as error:
                skipped.append((path, str(error)))
                continue
            if cached:
                os.makedirs(arguments.cache, exist_ok=True)
                with open(cached, "w", encoding="utf-8") as handle:
                    handle.write(markdown)
        page = indexer.parse_page(markdown, url)
        pages.append(page)
        print("%-62s %2d sections" % (path, len(page["sections"])), file=sys.stderr)

    indexer.finish(pages)
    index = {
        "source": BASE,
        "built_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d"),
        "note": "Unofficial index. Each entry is a link, a short excerpt and keywords. "
                "The full text is on docs.360dialog.com.",
        "pages": pages,
    }
    with open(arguments.out, "w", encoding="utf-8") as handle:
        handle.write(dump(index) + "\n")

    sections = sum(len(page["sections"]) for page in pages)
    print("Wrote %s: %d pages, %d sections, %d bytes"
          % (os.path.relpath(arguments.out, ROOT), len(pages), sections, os.path.getsize(arguments.out)),
          file=sys.stderr)
    for path, reason in skipped:
        print("Skipped %s: %s" % (path, reason), file=sys.stderr)
    return 1 if skipped else 0


if __name__ == "__main__":
    sys.exit(main())
