"""Copies the public service pages of ictadministration.gov.pk into knowledge/icta/.

Run by hand: `npm run fetch-knowledge`. The app never calls the site while someone uses it.
The copied text is kept out of Git; anyone who clones the repository runs this once.
"""

import html
import json
import re
import shutil
import sys
import urllib.request
from datetime import date
from html.parser import HTMLParser

from .knowledge import FETCHED

SITE = "https://ictadministration.gov.pk"
API = f"{SITE}/wp-json/wp/v2/pages?per_page=100&_fields=slug,title,link,modified,content&page="
PUBLISHER = "ICT Administration website (unofficial copy)"

# Only service pages with real text. Directories, court lists, tenders, news and the pages about named
# officials stay out, as do service pages that were empty or only a link to an app on 2026-12-22.
SERVICE_PAGES = [
    "domicile-certificate", "birth-certificate", "death-registration", "marriage-registration-certificate",
    "divorce-registration-certificate", "celibacy-certificate", "new-arms-license", "renewal-of-arms-license",
    "computerization-of-arms-license", "international-driving-permit", "vehicle-registration", "vehicle-transfer",
    "transfer-of-land-sanction-of-mutation", "registration-of-deed", "verification-of-registered-documents",
    "non-encumbrance-certificate", "firm-registration", "registration-of-ngo-npo", "license-for-private-security-company",
    "registration-with-labour-department", "public-transport-fares",
]
MIN_WORDS = 40
REQUIREMENT_WORDS = ("document", "requirement", "required")
STEP_WORDS = ("process", "procedure", "step")


class PageText(HTMLParser):
    """Turns a page body into sections: `h2`/`h3` start a section, `li` becomes a `- ` line."""

    BLOCKS = {"p", "div", "ul", "ol", "table", "tr", "h1", "h2", "h3", "h4"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.sections = [{"heading": "Overview", "blocks": []}]
        self.text = ""
        self.heading = None
        self.skipping = 0

    def flush(self):
        text = "\n".join(line.strip() for line in self.text.split("\n"))
        text = re.sub(r"[ \t\u00a0\ufeff]+", " ", text).strip()
        text = re.sub(r"\n{2,}", "\n", text)
        if re.search(r"\w", text.replace("-", "")):
            self.sections[-1]["blocks"].append(text)
        self.text = ""

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script"):
            self.skipping += 1
        elif tag in ("h2", "h3", "h4"):
            self.flush()
            self.heading = ""
        elif tag == "li":
            # Every item starts a new line; a list item that only wraps another list adds nothing.
            self.text = self.text.rstrip() + "\n- "
        elif tag == "br":
            self.text += "\n"
        elif tag in ("td", "th"):
            self.text += " | " if self.text and not self.text.endswith("\n") else ""
        elif tag in self.BLOCKS:
            self.flush()

    def handle_endtag(self, tag):
        if tag in ("style", "script"):
            self.skipping -= 1
        elif tag in ("h2", "h3", "h4") and self.heading is not None:
            heading = re.sub(r"\s+", " ", self.heading).strip()
            self.heading = None
            if heading:
                self.sections.append({"heading": heading[0].upper() + heading[1:], "blocks": []})
        elif tag in self.BLOCKS or tag == "tr":
            self.flush()

    def handle_data(self, data):
        if self.skipping:
            return
        if self.heading is not None:
            self.heading += data
        else:
            self.text += data


def page_sections(body):
    parser = PageText()
    parser.feed(body)
    parser.close()
    parser.flush()
    sections = []
    for section in parser.sections:
        # Lines that are only a `- ` marker come from nested lists; joining blocks keeps lists together.
        text = "\n\n".join(block for block in section["blocks"] if block.strip("- \n"))
        text = re.sub(r"(^|\n)- *\n(?=- )", r"\1", text)
        if text:
            sections.append({"heading": section["heading"], "body": text})
    return sections


def list_items(sections, words):
    for section in sections:
        if any(word in section["heading"].lower() for word in words):
            return [line[2:].strip() for line in section["body"].split("\n") if line.startswith("- ") and line[2:].strip()]
    return []


def first_sentence(sections):
    for section in sections:
        for block in section["body"].split("\n\n"):
            sentence = re.split(r"(?<=[.!?:])\s", block.split("\n")[0], maxsplit=1)[0]
            plain = not sentence.startswith(("- ", "(", "Note")) and "download" not in sentence.lower()
            if plain and len(sentence.split()) >= 8:
                return sentence
    return "Steps, documents and fees, copied from the ICT Administration website."


def to_document(page, fetched_on):
    """Returns the knowledge file text and the catalogue entry for one page."""
    title = html.unescape(page["title"]["rendered"]).strip()
    sections = page_sections(page["content"]["rendered"])
    if sum(len(s["body"].split()) for s in sections) < MIN_WORDS:
        return None, None
    header = {
        "title": title,
        "language": "en",
        "audience": "public",
        "service": page["slug"],
        "reviewed": page["modified"][:10],
        "publisher": PUBLISHER,
        "source": page["link"],
        "fetched": fetched_on,
    }
    text = "---\n" + "".join(f"{key}: {value}\n" for key, value in header.items()) + "---\n"
    text += "".join(f"\n## {s['heading']}\n\n{s['body']}\n" for s in sections)
    service = {
        "id": page["slug"],
        "name": title,
        "summary": first_sentence(sections),
        "requirements": list_items(sections, REQUIREMENT_WORDS),
        "steps": list_items(sections, STEP_WORDS),
        "guide": page["slug"],
    }
    return text, service


def fetch_pages():
    pages, number = [], 1
    while True:
        request = urllib.request.Request(API + str(number), headers={"User-Agent": "SahulatAgentDemo/0.1 (one-off copy)"})
        with urllib.request.urlopen(request, timeout=30) as response:
            pages += json.load(response)
            if number >= int(response.headers.get("X-WP-TotalPages", 1)):
                return pages
        number += 1


def main():
    pages = {page["slug"]: page for page in fetch_pages()}
    missing = [slug for slug in SERVICE_PAGES if slug not in pages]
    fetched_on = date.today().isoformat()
    temporary = FETCHED.with_name("icta.new")
    shutil.rmtree(temporary, ignore_errors=True)
    temporary.mkdir(parents=True)
    services = []
    for slug in SERVICE_PAGES:
        if slug not in pages:
            continue
        text, service = to_document(pages[slug], fetched_on)
        if not text:
            missing.append(slug)
            continue
        (temporary / f"{slug}.md").write_text(text, "utf8")
        services.append(service)
    (temporary / "services.json").write_text(json.dumps(services, indent=2, ensure_ascii=False) + "\n", "utf8")
    # Swapped in only once everything is written, so a failed run leaves the last good copy.
    shutil.rmtree(FETCHED, ignore_errors=True)
    temporary.rename(FETCHED)
    print(f"Copied {len(services)} service pages into {FETCHED}")
    if missing:
        print("Not found or empty: " + ", ".join(missing), file=sys.stderr)


if __name__ == "__main__":
    main()
