"""Keyword (BM25) retrieval over policy sections. No embedding model needed."""
import math, re
from collections import Counter
from functools import lru_cache
from pathlib import Path
from pypdf import PdfReader

ROOT = Path(__file__).parent

def words(text):
    return [w.rstrip("s") for w in re.findall(r"[a-z0-9]+", text.lower())]

@lru_cache(maxsize=1)
def chunks():
    """(document, section text) pairs, split at numbered headings and FAQ questions."""
    out = []
    for p in sorted((ROOT / "data").glob("*.pdf")):
        if "Hackathon" in p.name:
            continue
        text = "\n".join(pg.extract_text() or "" for pg in PdfReader(p).pages)
        for part in re.split(r"\n(?=\s*(?:\d\. [A-Z]|Q\. |Annexure ))", text):
            if part.strip():
                out.append((p.name, part.strip()))
    return out

def search(query, k=6):
    docs = [Counter(words(name + " " + text)) for name, text in chunks()]
    if not docs:
        return []
    avg = sum(sum(d.values()) for d in docs) / len(docs)
    df = Counter(w for d in docs for w in d)

    def score(d):
        size = sum(d.values())
        return sum(math.log(1 + (len(docs) - df[w] + .5) / (df[w] + .5)) *
                   d[w] * 2.5 / (d[w] + 1.5 * (.25 + .75 * size / avg)) for w in set(words(query)) if d[w])

    ranked = sorted(range(len(docs)), key=lambda i: score(docs[i]), reverse=True)
    picked = [i for i in ranked[:k] if score(docs[i]) > 0]
    # Never compare versions from fragments: cancellation questions get both policies whole
    if re.search(r"cancel|refund", query, re.I):
        picked += [i for i, (name, _) in enumerate(chunks()) if "Cancellation" in name and i not in picked]
    return [chunks()[i] for i in picked]