"""Turns the model's reply into what the page shows, keeping only citations our own records support."""

import re

BRACKETS = re.compile(r"\[([^\[\]]+)\]")
PASSAGE_ID = re.compile(r"^[\w-]+:\d+\.\d+$")
LIST_LINE = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")
URDU = re.compile(r"[\u0600-\u06ff]")

MESSAGES = {
    "no_source": {
        "en": "I can’t answer that from the service documents I can see. I can explain a service, such as a domicile certificate, or prepare a request about your own record for you to submit. Officers decide on requests, not me.",
        "ur": "میں اس کا جواب ان دستاویزات سے نہیں دے سکتا جو میں دیکھ سکتا ہوں۔ میں کسی سروس، جیسے ڈومیسائل سرٹیفکیٹ، کے بارے میں بتا سکتا ہوں، یا آپ کے اپنے ریکارڈ کے بارے میں درخواست تیار کر سکتا ہوں جسے آپ خود جمع کرائیں گے۔ درخواستوں کا فیصلہ افسر کرتے ہیں، میں نہیں۔",
    },
    "steps": {
        "en": "I could not finish this answer within the steps allowed for one question. Try a shorter or more specific question.",
        "ur": "میں ایک سوال کے لیے مقررہ مراحل میں جواب مکمل نہیں کر سکا۔ مختصر یا زیادہ واضح سوال پوچھیں۔",
    },
    "time": {
        "en": "This answer took too long, so I stopped. Try again, or ask a more specific question.",
        "ur": "جواب میں بہت وقت لگ رہا تھا، اس لیے میں رک گیا۔ دوبارہ کوشش کریں یا زیادہ واضح سوال پوچھیں۔",
    },
    "cost": {
        "en": "This question needed more searching than one question is allowed. Try a more specific question.",
        "ur": "اس سوال کے لیے اجازت سے زیادہ تلاش درکار تھی۔ زیادہ واضح سوال پوچھیں۔",
    },
    "failed": {
        "en": "The assistant could not answer just now. Wait a minute, then try again.",
        "ur": "اسسٹنٹ ابھی جواب نہیں دے سکا۔ ایک منٹ رکیں، پھر دوبارہ کوشش کریں۔",
    },
}


def language_of(text):
    return "ur" if URDU.search(text) else "en"


def notice(kind, question):
    """An answer that is only a fixed message, in the language of the question."""
    return {"status": kind, "blocks": [{"text": MESSAGES[kind][language_of(question)]}], "sources": []}


def take_citations(text, allowed):
    """Removes `[passage-id]` marks; returns the clean text, the ids we accept and how many we refused."""
    kept, refused = [], 0

    def replace(match):
        nonlocal refused
        ids = [part.strip() for part in re.split(r"[,;]", match.group(1))]
        if not all(PASSAGE_ID.match(i) for i in ids):
            return match.group(0)  # Ordinary brackets, not a citation.
        for passage_id in ids:
            if passage_id in allowed:
                if passage_id not in kept:
                    kept.append(passage_id)
            else:
                refused += 1
        return ""

    text = BRACKETS.sub(replace, text)
    # Markdown is not rendered, so its marks are removed rather than shown.
    text = re.sub(r"(\*\*|__|`)", "", text)
    text = re.sub(r"^#+\s*", "", text)
    text = re.sub(r"\s+([.,;:!?،۔])", r"\1", text)
    return re.sub(r"\s{2,}", " ", text).strip(), kept, refused


def is_short_question(blocks):
    """A single short sentence that is a question: a question back to the citizen, with no room for a claim."""
    # shortcut: a punctuation rule, not a classifier; "Is it free, as it says?" would still pass. Replace with a
    # fixed-text "ask for details" tool if the evals ever show the model hiding claims in questions.
    if len(blocks) != 1 or "text" not in blocks[0]:
        return False
    text = blocks[0]["text"]
    return len(text) <= 160 and text.endswith(("?", "؟")) and not re.search(r"[.!?۔؟]", text[:-1])


def build_answer(reply, passages, question, uncited_ok=False):
    """`passages`: the passages retrieved for this user in this turn. Nothing else can be cited.

    `uncited_ok`: the turn was about the citizen's own request, whose facts come from our records, not documents.
    """
    blocks, used, refused = [], [], 0
    for line in reply.replace("\r\n", "\n").split("\n"):
        if not line.strip():
            blocks.append(None)  # A blank line ends the current block.
            continue
        is_item = bool(LIST_LINE.match(line))
        text, kept, count = take_citations(LIST_LINE.sub("", line), passages)
        refused += count
        used += [i for i in kept if i not in used]
        if not text:
            if kept and blocks and blocks[-1]:
                blocks[-1]["cites"] += [i for i in kept if i not in blocks[-1]["cites"]]
            continue
        last = blocks[-1] if blocks else None
        if is_item and last and "items" in last:
            last["items"].append(text)
        elif not is_item and last and "text" in last:
            last["text"] += " " + text
        else:
            blocks.append({"items": [text], "cites": []} if is_item else {"text": text, "cites": []})
            last = blocks[-1]
        last["cites"] += [i for i in kept if i not in last["cites"]]
    blocks = [block for block in blocks if block]
    if not used and not uncited_ok and is_short_question(blocks) and not refused:
        # Asking for a missing detail ("What is the new address?") states no facts, so it needs no source.
        return {"status": "question", "blocks": blocks, "sources": [], "refused": 0}
    if not used and not (uncited_ok and blocks):
        return {**notice("no_source", question), "refused": refused}
    sources = [
        {key: passages[i][key] for key in ("passage_id", "document_id", "title", "heading", "text", "source", "reviewed", "publisher")}
        for i in used
    ]
    return {"status": "answered", "blocks": blocks, "sources": sources, "refused": refused}
