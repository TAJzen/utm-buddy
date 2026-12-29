"""Read staff documents and find the passage that answers a question.

Answers quote the document; nothing is rewritten. Uses the standard library, so
PDF files are not supported: save them as Word (.docx) or plain text first.
"""

import io
import re
import zipfile
from xml.etree import ElementTree

MAX_TEXT = 200_000
MAX_PASSAGE = 600
_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_STOP = set("""a an the is are was were be do does did can could may will would shall should i me my we you your it its
to of in on at for from by with and or if when what where who which how there this that please much many time utm campus student students
yang di ke dari dan atau ada apa bila mana bagaimana boleh saya untuk pada ialah adalah itu ini jam kapan bisa""".split())


class DocumentError(ValueError):
    """The file cannot be used. The message is safe to show."""


def read_text(filename, data):
    name = filename.lower()
    if name.endswith((".txt", ".md")):
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise DocumentError("This text file can't be read. Save it as UTF-8.") from None
    elif name.endswith(".docx"):
        text = _read_docx(data)
    else:
        raise DocumentError("Use a Word (.docx) or text (.txt) file.")
    text = re.sub(r"[ \t\xa0]+", " ", text.replace("\r\n", "\n").replace("\0", "")).strip()
    if len(text) < 20:
        raise DocumentError("There is no readable text in this file.")
    if len(text) > MAX_TEXT:
        raise DocumentError("This file is too long. Split it into smaller files.")
    return text


def _read_docx(data):
    broken = DocumentError("This Word file can't be read.")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if archive.getinfo("word/document.xml").file_size > 10_000_000:
                raise DocumentError("This file is too long. Split it into smaller files.")
            xml = archive.read("word/document.xml")
        if b"<!DOCTYPE" in xml or b"<!ENTITY" in xml:
            raise broken
        body = ElementTree.fromstring(xml).find(f"{_W}body")
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError, RuntimeError, NotImplementedError):
        raise broken from None

    def words(node):
        return "".join(t.text or "" for t in node.iter(f"{_W}t")).strip()

    lines = []
    for block in [] if body is None else body:
        if block.tag == f"{_W}tbl":
            # Keep each table row together, so a time stays beside its label.
            lines += [" | ".join(filter(None, map(words, row.iter(f"{_W}tc")))) for row in block.iter(f"{_W}tr")]
        else:
            lines.append(words(block))
    return "\n".join(lines)


def passages(text):
    """Split into lines, keeping a short heading with the text under it."""
    found, heading = [], ""
    for line in filter(None, map(str.strip, text.split("\n"))):
        line = line.lstrip("#*- ").strip()
        if len(line) <= 60 and not re.search(r"[.!?:|。！？\d]", line):
            heading = line
            continue
        while line:
            part = line[:MAX_PASSAGE]
            if len(line) > MAX_PASSAGE:
                part = part[: max(part.rfind(". ") + 1, part.rfind("。") + 1, 0) or MAX_PASSAGE]
            found.append((heading, part.strip()))
            line = line[len(part):].strip()
    return found


def _words(text):
    # Chinese has no word gaps, so compare pairs of characters.
    chinese = re.findall(r"[\u4e00-\u9fff]+", text)
    pairs = {run[i:i + 2] for run in chinese for i in range(len(run) - 1)}
    latin = set(re.findall(r"[a-z0-9]+", text.casefold())) - _STOP
    # Simple endings, so "closes" and "closed" both match "close".
    return pairs | {re.sub(r"(?:ing|ed|es|s|e)$", "", w) if len(w) > 4 else w for w in latin}


def best_passage(question, documents, strict=False):
    """Return the passage sharing most words with the question, or None if the match is weak."""
    wanted = _words(question)
    best, best_score = None, (0, 0)
    for document in documents:
        title = _words(document["title"])
        for heading, text in passages(document["text"]):
            body = _words(f"{heading} {text}")
            hits = wanted & (body | title)
            if len(hits & body) < (3 if strict else 2):
                continue
            score = (len(hits) / len(wanted), len(hits & body))
            if score[0] >= (0.8 if strict else 0.6) and score > best_score:
                best_score = score
                best = {"title": document["title"], "checked_at": document["checked_at"],
                        "text": f"{heading}: {text}" if heading else text}
    return best
