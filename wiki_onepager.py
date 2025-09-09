#!/usr/bin/env python3
"""
wiki_onepager.py — Structured one-page wiki brief

Output structure:
1) DEFINITION (single-paragraph, canonical)
2) WHAT TO LEARN (compact subsections: Key concepts, Prerequisites, Applications, Implementation)
3) NEXT STEPS / LEARNING PATH (actionable)
4) REFERENCES (Wikipedia URL + external links)

Usage:
    python wiki_onepager.py "Quantum computing" --sentences 3 --max-words 360
"""
import argparse
import requests
import re
import os
import shelve
import sys
from typing import List, Tuple, Optional

# optional summarizer
try:
    from sumy.parsers.plaintext import PlaintextParser
    from sumy.nlp.tokenizers import Tokenizer
    from sumy.summarizers.text_rank import TextRankSummarizer
    SUMY_AVAILABLE = True
except Exception:
    SUMY_AVAILABLE = False

# html parser
try:
    from bs4 import BeautifulSoup
    BS4_AVAILABLE = True
except Exception:
    BS4_AVAILABLE = False

USER_AGENT = "WikiOnePager/1.0 (student-project; contact:you@example.com)"
CACHE_PATH = os.path.expanduser("~/.cache/wiki_onepager_cache")
DEFAULT_LANG = "en"

# -----------------------
# Utilities
# -----------------------
def cache_get(key: str):
    os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)
    with shelve.open(CACHE_PATH) as db:
        return db.get(key)

def cache_set(key: str, value):
    os.makedirs(os.path.dirname(CACHE_PATH), exist_ok=True)
    with shelve.open(CACHE_PATH) as db:
        db[key] = value

def clean_text(text: str) -> str:
    text = re.sub(r'\[\d+\]', '', text)
    text = re.sub(r'\s+\n', '\n', text)
    text = re.sub(r'\n{2,}', '\n\n', text)
    return text.strip()

def sentences_from_text(text: str) -> List[str]:
    parts = re.split(r'(?<=[.!?])\s+', text.strip())
    parts = [p.strip() for p in parts if p.strip()]
    return parts

def truncate_by_words(text: str, max_words: int):
    words = text.split()
    if len(words) <= max_words:
        return text
    return " ".join(words[:max_words]) + " ..."

def summarize_text(text: str, sentences: int = 2) -> str:
    text = clean_text(text)
    if not text:
        return ""
    if SUMY_AVAILABLE:
        try:
            parser = PlaintextParser.from_string(text, Tokenizer("english"))
            summarizer = TextRankSummarizer()
            sents = summarizer(parser.document, sentences)
            out = " ".join(str(s) for s in sents)
            return clean_text(out)
        except Exception:
            pass
    # fallback: first N sentences
    sents = sentences_from_text(text)
    return " ".join(sents[:sentences]) if sents else ""

# -----------------------
# MediaWiki fetchers
# -----------------------
def fetch_extract(title: str, lang: str = DEFAULT_LANG, exintro: bool = True) -> Tuple[str, Optional[str], List[str]]:
    """
    Fetch plaintext extract + url + extlinks using prop=extracts|info|extlinks
    Returns: (extract_text, fullurl, extlinks_list)
    """
    endpoint = f"https://{lang}.wikipedia.org/w/api.php"
    params = {
        'action': 'query',
        'prop': 'extracts|info|extlinks',
        'titles': title,
        'redirects': 1,
        'explaintext': 1,
        'format': 'json',
        'inprop': 'url',
        'exsectionformat': 'plain',
        'ellimit': 10
    }
    if exintro:
        params['exintro'] = 1
    try:
        r = requests.get(endpoint, params=params, headers={'User-Agent': USER_AGENT}, timeout=10)
        r.raise_for_status()
        data = r.json()
        pages = data.get('query', {}).get('pages', {})
        if not pages:
            return "", None, []
        page = next(iter(pages.values()))
        extract = page.get('extract', '') or ""
        fullurl = page.get('fullurl') or page.get('canonicalurl') or None
        extlinks = []
        for el in page.get('extlinks', []) or []:
            if isinstance(el, dict) and '*' in el:
                extlinks.append(el['*'])
        return clean_text(extract), fullurl, extlinks
    except Exception:
        return "", None, []

def fetch_parse_html_sections(title: str, lang: str = DEFAULT_LANG) -> Tuple[str, Optional[str], List[Tuple[str,str]]]:
    """
    Fetch parsed HTML for a page and return:
      (intro_text, fullurl, list_of_sections [(heading, first_paragraph_text), ...])
    Uses action=parse&prop=text|sections
    """
    endpoint = f"https://{lang}.wikipedia.org/w/api.php"
    params = {
        'action': 'parse',
        'page': title,
        'prop': 'text|sections',
        'redirects': 1,
        'format': 'json'
    }
    try:
        r = requests.get(endpoint, params=params, headers={'User-Agent': USER_AGENT}, timeout=10)
        r.raise_for_status()
        data = r.json()
        parse = data.get('parse')
        if not parse:
            return "", None, []
        html = parse.get('text', {}).get('*', '')
        # build canonical url if possible
        fullurl = None
        if 'title' in parse:
            t = parse.get('title')
            fullurl = f"https://{lang}.wikipedia.org/wiki/{t.replace(' ', '_')}"
        if not BS4_AVAILABLE:
            # fallback: return empty sections if bs4 not present
            intro = ""
            # attempt to extract intro via previous method
            intro, _, _ = fetch_extract(title, lang=lang, exintro=True)
            return intro, fullurl, []
        soup = BeautifulSoup(html, "html.parser")
        # intro: collect immediate paragraphs before the first h2
        intro_parts = []
        for child in soup.find_all(['p','div'], recursive=False):
            if child.name == 'p' and child.get_text(strip=True):
                intro_parts.append(child.get_text(strip=True))
            # sometimes wrappers exist; stop at first h2
            if child.name in ('h2','h3'):
                break
        intro_text = clean_text(" ".join(intro_parts)) if intro_parts else ""
        # sections: find all headings (h2, h3) with class mw-headline
        sections = []
        for headline in soup.find_all(['h2','h3']):
            span = headline.find(class_="mw-headline")
            if not span:
                continue
            heading = span.get_text(strip=True)
            # find the next sibling paragraphs until the next heading
            node = headline.find_next_sibling()
            para_text = ""
            while node and node.name not in ('h2','h3'):
                if node.name == 'p' and node.get_text(strip=True):
                    para_text = node.get_text(strip=True)
                    break
                node = node.find_next_sibling()
            if para_text:
                sections.append((heading, clean_text(para_text)))
        return intro_text, fullurl, sections
    except Exception:
        return "", None, []

def search_wikipedia(query: str, lang: str = DEFAULT_LANG, limit: int = 6) -> List[str]:
    endpoint = f"https://{lang}.wikipedia.org/w/api.php"
    params = {'action': 'query', 'list': 'search', 'srsearch': query, 'srlimit': limit, 'format': 'json'}
    try:
        r = requests.get(endpoint, params=params, headers={'User-Agent': USER_AGENT}, timeout=8)
        r.raise_for_status()
        data = r.json()
        hits = data.get('query', {}).get('search', [])
        return [h.get('title') for h in hits if h.get('title')]
    except Exception:
        return []

# -----------------------
# Structure builder
# -----------------------
PRIORITY_HEADINGS = [
    "Overview","Introduction","Concepts","Key concepts","Principles","Fundamentals","Theory",
    "How it works","Core concepts","Algorithms","Applications","Use cases","Implementation",
    "Hardware","Programming","Learning","Prerequisites","Background","History","Resources"
]

LEARN_SECTIONS = ["Key concepts", "Principles", "Fundamentals", "Core concepts", "Algorithms", "Applications", "Implementation", "Hardware", "Prerequisites", "Resources"]

def build_structured_brief(query: str, method: str='auto', sentences:int=2, max_words:int=350, lang:str=DEFAULT_LANG) -> Tuple[str,List[str]]:
    """
    Returns (final_text, refs_list)
    final_text is a structured string containing Definition, What to learn, Next steps.
    refs_list is list of reference URLs.
    """
    cache_key = f"{lang}::{query}::{method}::{sentences}::{max_words}"
    cached = cache_get(cache_key)
    if cached:
        return cached

    # 1) try direct extract intro for definition
    extract, fullurl, extlinks = fetch_extract(query, lang=lang, exintro=True)
    # if extract empty or looks like disambiguation, we will search
    def_is_good = bool(extract) and ("may refer to" not in extract.lower() and "may also refer to" not in extract.lower())
    chosen_title = query
    pages_sections = []

    if not def_is_good:
        # try search candidates
        candidates = search_wikipedia(query, lang=lang, limit=6)
        for cand in candidates:
            ext, url, links = fetch_extract(cand, lang=lang, exintro=True)
            if ext and ("may refer to" not in ext.lower()):
                extract, fullurl, extlinks = ext, url, links
                chosen_title = cand
                def_is_good = True
                break
        # if still no good intro, pick top candidate and fetch parse HTML
        if not def_is_good and candidates:
            chosen_title = candidates[0]
            # attempt full fetch below

    # fetch parsed sections (HTML) for chosen title (best-effort)
    intro_html_text, fullurl2, sections = fetch_parse_html_sections(chosen_title, lang=lang)
    if intro_html_text:
        # prefer HTML intro if available
        extract = intro_html_text
        if fullurl2:
            fullurl = fullurl2
    if sections:
        pages_sections = sections

    # Build Definition
    definition = summarize_text(extract, sentences=2) if extract else f"No clear definition found for '{query}'. Try a more specific query."
    definition = truncate_by_words(definition, max_words//4)

    # Build "What to learn" by picking prioritized sections
    what_to_learn_lines = []
    found = {}
    # map headings lower->text for quick lookup
    for h, p in pages_sections:
        found[h.lower()] = p

    # pick priorities in order
    used = set()
    for ph in PRIORITY_HEADINGS:
        key = ph.lower()
        if key in found and ph not in used:
            text = found[key]
            summary = summarize_text(text, sentences=sentences) or text
            what_to_learn_lines.append((ph, truncate_by_words(summary, max_words//4)))
            used.add(ph)
            # limit number of subsections
            if len(what_to_learn_lines) >= 6:
                break

    # fallback: if pages_sections empty, use sentences from extract to fill key points
    if not what_to_learn_lines:
        # derive top sentences likely to be "important" by splitting extract and selecting middle paragraphs
        sents = sentences_from_text(extract)
        picks = sents[:6] if sents else []
        for i, s in enumerate(picks):
            what_to_learn_lines.append((f"Point {i+1}", truncate_by_words(s, max(60, max_words//8))))
    # Next steps / Learning path (generic but tailored)
    next_steps = []
    # simple heuristic: look for Prerequisites section
    prereq = None
    for h in ("prerequisites","background","learning"):
        if h in found:
            prereq = found[h]
            break
    if prereq:
        next_steps.append("Prerequisites: " + summarize_text(prereq, sentences=2))
    else:
        # generic recommended prerequisites: math & basic CS
        next_steps.append("Prerequisites: Linear algebra, basic probability, classical algorithms and some programming (Python).")

    # learning path actions
    next_steps.append("Start with high-level overviews and intuition (Wikipedia/intro videos), then study core math (linear algebra, probability), then learn basic quantum algorithms (Deutsch-Jozsa, Grover, Shor), and practice on simulators (Qiskit/Pennylane).")
    next_steps.append("Hands-on: follow tutorials (IBM Qiskit tutorials, Cirq guides), implement small circuits and run on local simulators before trying cloud quantum backends.")

    # assemble output
    lines = []
    lines.append("=== DEFINITION ===\n")
    lines.append(definition + "\n")
    lines.append("=== WHAT TO LEARN (compact) ===\n")
    for heading, body in what_to_learn_lines:
        lines.append(f"{heading}: {body}\n")
    lines.append("=== NEXT STEPS / LEARNING PATH ===\n")
    for ns in next_steps:
        lines.append(f"- {ns}\n")

    # References: prefer fullurl, then external links
    refs = []
    if fullurl:
        refs.append(fullurl)
    else:
        # if no url, synthesize from chosen_title
        refs.append(f"https://{DEFAULT_LANG}.wikipedia.org/wiki/{chosen_title.replace(' ', '_')}")
    # add extlinks if any
    for l in extlinks or []:
        if l not in refs:
            refs.append(l)
        if len(refs) >= 2:
            break
    lines.append("=== REFERENCES ===\n")
    for i, r in enumerate(refs, start=1):
        lines.append(f"{i}. {r}\n")

    final_text = "\n".join(lines)
    final_text = truncate_by_words(final_text, max_words*4)  # avoid runaway output
    cache_set(cache_key, (final_text, refs))
    return final_text, refs

# -----------------------
# CLI
# -----------------------
def main():
    p = argparse.ArgumentParser(description="Structured one-page Wikipedia brief")
    p.add_argument("query", nargs='+', help="Search query")
    p.add_argument("--method", choices=['auto','lib','api'], default='auto', help="Fetch method (auto uses search fallback)")
    p.add_argument("--sentences", type=int, default=2, help="Sentences per subsection summary")
    p.add_argument("--max-words", type=int, default=360, help="Max words for the overall brief (approx)")
    p.add_argument("--lang", type=str, default=DEFAULT_LANG, help="Wikipedia language code")
    p.add_argument("--out", type=str, default=None, help="Write output to file")
    args = p.parse_args()

    query = " ".join(args.query).strip()
    final_text, refs = build_structured_brief(query, method=args.method, sentences=args.sentences, max_words=args.max_words, lang=args.lang)

    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(final_text)
        print(f"Wrote to {args.out}")
    else:
        print(final_text)

if __name__ == "__main__":
    main()
