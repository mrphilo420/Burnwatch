#!/usr/bin/env python3
"""Turnitout evasion-fingerprint layer for the stop-slop detector.

Turnitout Humanizer is a rule-based evasion engine.  Its public
documentation describes the phrases it removes and the transformations it
applies: rare-synonym substitution, hedge injection, discourse-marker
rotation, determiner swaps, voice changes, sentence fusion, nominalization,
appositive insertion, n-gram breaking, and invisible-Unicode scrubbing.

This module inverts that catalog.  It looks for the fingerprints those
transformations leave behind:

* unedited AI/business trigger phrases that the engine rewrites;
* rare thesaurus vocabulary and multi-word "thesaurus" phrases;
* clusters of injected hedges and rotated discourse markers;
* uncommon determiner swaps and structural rewrite artifacts;
* zero-width, bidi, look-alike, and unusual-space Unicode;
* supporting rhythm, diversity, and compression metrics.

File-level C2PA manifests are outside this text layer; they require
inspecting the uploaded container.

The layer is additive evidence, not a second copy of ``slop.PATTERNS``.
It does not change ``slop.per_word_marks`` or the base slop score; the
``turnitout`` action is registered separately in ``conformal.DETECTORS``, so
adding or changing the layer changes the conformal family and requires
recalibration.  Treat every signal as a surface marker: the layer flags
evasion fingerprints, not authorship.

Source: https://github.com/AhmadHassan-BTed/Turnitout-Humanizer
Public documentation retrieved 2026-11-08.  The repository publishes the
product documentation and rule descriptions; it does not vendor the full
engine.  The catalogs below are derived from those descriptions.
"""

from __future__ import annotations

import bisect
import math
import re
import unicodedata
import zlib
from collections import Counter, defaultdict

try:  # lzma is part of the standard library on CPython builds
    import lzma
except ImportError:  # pragma: no cover - defensive for exotic builds
    lzma = None

# Bump when the catalog or scoring heuristics change. The layer is versioned
# separately from slop.SLOP_VERSION; conformal.py records this version in the
# configuration fingerprint, so a change requires recalibration.
VERSION = 1
SOURCE = (
    "https://github.com/AhmadHassan-BTed/Turnitout-Humanizer "
    "(public documentation, retrieved 2026-11-08)"
)

# ---------------------------------------------------------------------------
# pattern catalogs
# ---------------------------------------------------------------------------
#
# Catalog provenance (public Turnitout documentation):
#   docs/llms.txt                  AI trigger phrases and the 4,068-rule claim
#   USER_MANUAL.md §2.2-2.3, §5.1  zero-width scrub, transformation knobs,
#                                  ZipPy compression-perplexity checker
#   docs/GodGuide.md §1-5          synonym/phrase/hedge/discourse guidance
#   docs/changelog.md              BERT triggers, fusion connectors, em-dashes
#   docs/WORD_COUNT_GUIDE.md       burstiness, transition/appositive toggles
#
# The repository publishes product documentation and rule descriptions; it
# does not vendor the full rule engine.

# High-confidence AI / business clichés that Turnitout's phrase table
# rewrites.  Phrases already covered by ``slop.PATTERNS`` are intentionally
# omitted so this layer adds evidence instead of duplicating the base score.
AI_TELLS = [
    ("multifaceted", r"\bmultifaceted\b", 1.0),
    ("paramount importance", r"\bparamount (?:importance|significance)\b", 1.0),
    ("provides a robust framework", r"\bprovide(?:s|d)? a robust framework\b", 1.0),
    ("the interplay between", r"\bthe interplay (?:between|of|among)\b", 0.9),
    ("in the digital age", r"\bin the digital age\b", 0.8),
    ("fast-paced world", r"\bfast[- ]paced (?:world|environment|society)\b", 0.8),
    ("state-of-the-art", r"\bstate[- ]of[- ]the[- ]art\b", 0.8),
    ("paradigm shift", r"\bparadigm shift\b", 0.8),
    ("double-edged sword", r"\bdouble[- ]edged sword\b", 0.8),
    ("pave the way for", r"\bpave(?:s|d)? the way (?:for|to)\b", 0.8),
    ("think outside the box", r"\bthink(?:ing)? outside the box\b", 0.8),
    ("move the needle", r"\bmove(?:s|d)? the needle\b", 0.8),
    ("low-hanging fruit", r"\blow[- ]hanging fruit\b", 0.8),
    ("best-in-class", r"\bbest[- ]in[- ]class\b", 0.8),
    ("world-class", r"\bworld[- ]class\b", 0.8),
    ("mission-critical", r"\bmission[- ]critical\b", 0.8),
    ("next-generation", r"\bnext[- ]generation\b", 0.6),
    ("future-proof", r"\bfuture[- ]proof\b", 0.6),
    ("going forward", r"\bgoing forward\b", 0.5),
    ("first and foremost", r"\bfirst and foremost\b", 0.6),
    ("each and every", r"\beach and every\b", 0.5),
    ("on the grounds that", r"\bon the grounds that\b", 0.7),
    ("a considerable number of", r"\ba considerable (?:number|amount) of\b", 0.6),
    ("a preponderance of", r"\ba preponderance of\b", 0.8),
    ("the entirety of", r"\bthe entirety of\b", 0.6),
    ("the totality of", r"\bthe totality of\b", 0.6),
    ("each respective", r"\beach respective\b", 0.5),
    ("a scant handful of", r"\ba scant handful of\b", 0.7),
    ("a supplementary", r"\ba supplementary\b", 0.4),
    ("the aforementioned", r"\bthe aforementioned\b", 0.6),
    ("the specified", r"\bthe specified\b", 0.4),
    ("said method", r"\bsaid (?:method|system|apparatus|device|process|composition|article|claim|step)\b", 0.7),
]

# Rare single-word substitutions from the synonym guidance ("prefer rare
# academic synonyms ... the rarer the synonym, the more it defeats both
# systems").  These are the words a humanizer tends to leave behind in
# clusters.  Weight is low per word; clustering is what makes them useful.
RARE_SYNONYMS = [
    "scrutinize", "scrutinizes", "scrutinized", "scrutinizing",
    "dissect", "dissects", "dissected", "dissecting",
    "interrogate", "interrogates", "interrogated", "interrogating",
    "enumerate", "enumerates", "enumerated", "enumerating",
    "ascertain", "ascertains", "ascertained", "ascertaining",
    "extrapolate", "extrapolates", "extrapolated", "extrapolating",
    "educe", "educes", "educed", "educing",
    "elicit", "elicits", "elicited", "eliciting",
    "posit", "posits", "posited", "positing",
    "propound", "propounds", "propounded", "propounding",
    "instantiate", "instantiates", "instantiated", "instantiating",
    "operationalize", "operationalizes", "operationalized", "operationalizing",
    "effectuate", "effectuates", "effectuated", "effectuating",
    "amalgamate", "amalgamates", "amalgamated", "amalgamating",
    "corroborate", "corroborates", "corroborated", "corroborating",
    "substantiate", "substantiates", "substantiated", "substantiating",
    "authenticate", "authenticates", "authenticated", "authenticating",
    "attest", "attests", "attested", "attesting",
    "appraise", "appraises", "appraised", "appraising",
    "adjudicate", "adjudicates", "adjudicated", "adjudicating",
    "delineate", "delineates", "delineated", "delineating",
    "elucidate", "elucidates", "elucidated", "elucidating",
    "explicate", "explicates", "explicated", "explicating",
    "appreciable", "appreciably", "consequential", "salient", "veridical",
    "scrupulous", "germane", "apposite", "apropos", "stratagem", "modality",
    "regimen", "upshot", "quandary", "predicament", "conundrum", "profusion",
    "paucity", "sundry", "copious", "multitude", "scant", "sparse", "ergo",
    "ipso facto", "vis-à-vis", "vis-a-vis", "inasmuch as",
    "insofar as", "henceforth", "wherein", "thereafter", "whilst", "amongst",
    "commence", "commences", "commenced", "commencing",
    "terminate", "terminates", "terminated", "terminating",
    "endeavor", "endeavors", "endeavored", "endeavoring",
    "necessitate", "necessitates", "necessitated", "necessitating",
    "ameliorate", "ameliorates", "ameliorated", "ameliorating",
    "exacerbate", "exacerbates", "exacerbated", "exacerbating",
    "proliferate", "proliferates", "proliferated", "proliferating",
    "ubiquitous", "cognizant", "expound", "expounds", "expounded",
    "expounding", "demarcate", "demarcates", "demarcated", "demarcating",
]

# Common formal words from the same substitution catalog.  They are too
# ordinary to count as rare on their own, so they carry a small weight.
FORMAL_WORDS = [
    "utilize", "utilizes", "utilized", "utilizing",
    "facilitate", "facilitates", "facilitated", "facilitating",
    "optimal", "constitute", "constitutes", "constituted", "constituting",
    "pertinent", "pronounced", "instrumental", "paramount",
]

# Multi-word phrases from the phrase-rewrite examples.  These read like a
# thesaurus exploded and are rare in unedited prose, so they are strong
# humanizer fingerprints.
RARE_PHRASES = [
    "extant literature attests that",
    "as corroborated by contemporary scholarship",
    "has been amply chronicled in the literature",
    "as alluded to in the preceding discussion",
    "the prevailing body of scholarship",
    "the findings bear witness to",
    "it becomes manifest that",
    "as rendered visible in",
    "it was ascertained that",
    "an appreciable escalation",
    "scales commensurately with",
    "it merits underscoring that",
    "may be imputed to",
    "occupies a pivotal station",
    "accords harmoniously with",
    "in satisfactory concordance with",
    "to encapsulate",
    "subsequent investigation is warranted",
    "prospective endeavors ought to",
    "it would seem plausible that",
    "one may reasonably conjecture that",
    "to a nontrivial degree",
    "a profusion of",
    "a broad gamut of",
    "consequent upon",
    "through recourse to",
    "draws its foundations from",
    "gives due consideration to",
    "with the objective of",
    "prior investigations have substantiated",
    "has been the subject of extensive inquiry",
]

# Rare hedging adverbs from the entropy-injection list.  A single one is
# ordinary academic prose; a cluster in a short window is a humanizer habit.
HEDGES = [
    "arguably", "plausibly", "ostensibly", "conceivably", "purportedly",
    "putatively", "presumably", "tentatively", "provisionally",
    "speculatively", "conjecturally", "hypothetically", "admittedly",
    "indisputably", "undeniably", "incontrovertibly", "unquestionably",
    "demonstrably", "appreciably", "discernibly", "measurably", "tangibly",
    "palpably", "manifestly", "conspicuously", "strikingly", "decidedly",
    "markedly", "emphatically", "unambiguously", "categorically",
    "definitively", "conclusively", "incontestably", "assuredly",
    "certifiably", "verifiably", "observably", "detectably",
]

# Discourse markers from the rotation lists.  The engine rotates them so no
# connective repeats; a document that leans on the rare alternatives is a
# fingerprint.  Common markers are included at low weight because rotation
# itself is only visible across a document.
DISCOURSE = [
    "be that as it may", "on the flip side", "in the final analysis",
    "when all is considered", "in the last analysis", "as a matter of fact",
    "to be sure", "without question", "along these lines", "comparably",
    "contrastingly", "that is to say", "put differently", "stated another way",
    "proceeding further", "coupled with this", "equally important",
    "of note", "counterintuitively", "paradoxically", "on account of this",
    "subsequently", "following this", "by the same token", "in this manner",
    "by this means", "as such", "it follows that", "what is more", "beyond this",
    "granted that", "nonetheless", "accordingly", "consequently", "hence",
    "thus", "therefore", "as a result", "for this reason", "in turn",
    "correspondingly", "conversely", "on the contrary", "in contrast",
    "by contrast", "on the other hand", "simultaneously", "concurrently",
    "in the interim", "during this period", "in particular", "more precisely",
    "to be specific", "namely", "remarkably", "significantly",
    "apparently", "as it turns out", "it appears that",
    "seemingly", "basically", "at the heart of it", "generally",
    "ordinarily", "as a rule",
    "in most cases", "under normal circumstances", "to this end",
    "in this regard", "against this backdrop", "building on this",
]

# Uncommon determiner swaps from the hash-destruction list.  Normal prose
# uses some of these; a high density is the signal.
DETERMINERS = [
    "a number of", "a limited number of", "the majority of",
    "the preponderance of", "the greater part of", "any given",
    "every individual", "every single", "each of the two", "the pair of",
    "an additional", "a further", "one more", "the given", "sundry",
    "assorted", "copious", "numerous", "multiple",
]

# Structural rewrite artifacts: fusion connectors, nominalizations, and
# appositive definitions.  All are ordinary in academic prose individually;
# the layer reports them and lets the score/cluster logic weigh the bundle.
STRUCTURAL = [
    ("fusion connector: which consequently", r"\bwhich consequently\b", 0.4),
    ("fusion connector: thereby requiring", r"\bthereby requiring\b", 0.5),
    ("fusion connector: thus leading to", r"\bthus leading to\b", 0.4),
    ("fusion connector: and as a result", r"\band as a result\b", 0.3),
    ("fusion connector: which in turn", r"\bwhich in turn\b", 0.3),
    ("fusion connector: consequently causing", r"\bconsequently causing\b", 0.4),
    ("fusion connector: thereby enabling", r"\bthereby enabling\b", 0.4),
    ("fusion connector: thus creating", r"\bthus creating\b", 0.4),
    ("fusion connector: and therefore", r"\band therefore\b", 0.3),
    ("fusion connector: and thus", r"\band thus\b", 0.3),
    ("fusion connector: which means", r"\bwhich means\b", 0.3),
    ("nominalization", r"\b(?:the|an?)\s+(?:analysis|investigation|application|development|improvement|evaluation|derivation|computation|simulation|approximation|convergence|variation|solution|implementation|formulation|transformation|integration|differentiation|observation|measurement|determination|classification|optimization|validation|demonstration|establishment|reduction|extension|modification|construction)\s+of\b", 0.4),
    ("appositive definition", r",\s+(?:a|an)\s+(?:[a-z]+\s+){0,3}(?:technique|scheme|method|process|property|constraint|model|algorithm|framework|approach|procedure|system|structure|measure|quantity|phenomenon)\s+(?:for|of|that|which)\b", 0.4),
]

# Invisible / control characters that normal typing does not produce.
INVISIBLE = {
    0x00AD: ("soft hyphen", "soft"),
    0x061C: ("Arabic letter mark", "hard"),
    0x180E: ("Mongolian vowel separator", "hard"),
    0x200B: ("zero-width space", "hard"),
    0x200C: ("zero-width non-joiner", "hard"),
    0x200D: ("zero-width joiner", "hard"),
    0x200E: ("left-to-right mark", "hard"),
    0x200F: ("right-to-left mark", "hard"),
    0x202A: ("left-to-right embedding", "hard"),
    0x202B: ("right-to-left embedding", "hard"),
    0x202C: ("pop directional formatting", "hard"),
    0x202D: ("left-to-right override", "hard"),
    0x202E: ("right-to-left override", "hard"),
    0x2060: ("word joiner", "hard"),
    0x2061: ("function application", "hard"),
    0x2062: ("invisible times", "hard"),
    0x2063: ("invisible separator", "hard"),
    0x2064: ("invisible plus", "hard"),
    0x2066: ("left-to-right isolate", "hard"),
    0x2067: ("right-to-left isolate", "hard"),
    0x2068: ("first-strong isolate", "hard"),
    0x2069: ("pop directional isolate", "hard"),
    0xFEFF: ("byte-order mark / zero-width no-break space", "hard"),
    0x034F: ("combining grapheme joiner", "hard"),
    0x115F: ("Hangul choseong filler", "hard"),
    0x1160: ("Hangul jungseong filler", "hard"),
    0x3164: ("Hangul filler", "hard"),
    0xFFA0: ("halfwidth Hangul filler", "hard"),
    0x17B4: ("Khmer inherent vowel AQ", "hard"),
    0x17B5: ("Khmer inherent vowel AA", "hard"),
}

# Unusual spaces are usually copy-paste artifacts, so they are soft.
UNUSUAL_SPACES = {
    0x00A0: ("no-break space", "soft"),
    0x1680: ("Ogham space mark", "soft"),
    0x2000: ("en quad", "soft"),
    0x2001: ("em quad", "soft"),
    0x2002: ("en space", "soft"),
    0x2003: ("em space", "soft"),
    0x2004: ("three-per-em space", "soft"),
    0x2005: ("four-per-em space", "soft"),
    0x2006: ("six-per-em space", "soft"),
    0x2007: ("figure space", "soft"),
    0x2008: ("punctuation space", "soft"),
    0x2009: ("thin space", "soft"),
    0x200A: ("hair space", "soft"),
    0x202F: ("narrow no-break space", "soft"),
    0x205F: ("medium mathematical space", "soft"),
    0x3000: ("ideographic space", "soft"),
}

_LATIN = re.compile(r"[A-Za-z]")
_CONFUSABLE_OTHER = re.compile(
    r"[\u0370-\u03FF\u0400-\u052F\u0530-\u058F\u13A0-\u13FF]"
)
_LOOKALIKE_LATIN = re.compile(r"[\uFF21-\uFF5A\uFF41-\uFF5A\U0001D400-\U0001D7FF]")
_SENTENCE = re.compile(r"[^.!?]+[.!?]+(?:[\"'”’)\]]*)|[^.!?]+$", re.S)
_CONTRACTION = re.compile(r"\b\w+(?:n['’]t|['’](?:re|ve|ll|d|m))\b", re.I)


def _compile_words(words):
    """Compile a case-insensitive word-boundary alternation."""
    if not words:
        return None
    # Longest first so multi-word phrases win over their single-word prefixes.
    ordered = sorted({w for w in words if w}, key=len, reverse=True)
    return re.compile(r"\b(?:" + "|".join(re.escape(w) for w in ordered) + r")\b", re.I)


_RARE_RE = _compile_words(RARE_SYNONYMS)
_FORMAL_RE = _compile_words(FORMAL_WORDS)
_RARE_PHRASE_RE = _compile_words(RARE_PHRASES)
_HEDGE_RE = _compile_words(HEDGES)
_DISCOURSE_RE = _compile_words(DISCOURSE)
_DETERMINER_RE = _compile_words(DETERMINERS)
_AI_TELL_RULES = [(name, re.compile(rx, re.I), weight)
                  for name, rx, weight in AI_TELLS]
_STRUCTURAL_RULES = [(name, re.compile(rx, re.I), weight)
                     for name, rx, weight in STRUCTURAL]

_WHY = {
    "trigger": "Phrase from Turnitout's documented AI-trigger table; the engine rewrites it to evade detectors.",
    "rare_phrase": "Multi-word thesaurus phrase from Turnitout's phrase-rewrite examples; rare in unedited prose.",
    "register": "Rare synonym typical of a humanizer's synonym pass; Turnitout prefers low-probability synonyms.",
    "formal": "Formal or legalistic word from Turnitout's substitution catalog; weak on its own.",
    "hedge": "Rare hedging adverb from Turnitout's entropy-injection list.",
    "discourse": "Discourse marker from Turnitout's rotation list; the engine avoids repeating the same connective.",
    "determiner": "Uncommon determiner swap from Turnitout's determiner-rotation list.",
    "structure": "Sentence-restructuring artifact from Turnitout's voice, fusion, nominalization, or appositive stages.",
    "artifact": "Invisible or look-alike Unicode artifact; normal typing does not produce it.",
    "typography": "Unusual space character; usually a copy-paste artifact.",
    "cluster": "Dense cluster of rare markers in a short window; a humanizer fingerprint.",
}


def _word_offsets(text):
    """Return (starts, ends) for whitespace-separated words."""
    starts, ends = [], []
    for m in re.finditer(r"\S+", text):
        starts.append(m.start())
        ends.append(m.end())
    return starts, ends


def _word_index(starts, pos):
    if not starts:
        return 0
    return max(0, bisect.bisect_right(starts, pos) - 1)


def _collect_rules(text, rules, category, severity):
    hits = []
    for name, rx, weight in rules:
        for m in rx.finditer(text):
            hits.append({
                "name": name,
                "category": category,
                "start": m.start(),
                "end": m.end(),
                "weight": weight,
                "severity": severity,
            })
    return hits


def _collect_words(text, rx, category, weight, severity):
    hits = []
    if rx is None:
        return hits
    for m in rx.finditer(text):
        hits.append({
            "name": m.group(0).lower(),
            "category": category,
            "start": m.start(),
            "end": m.end(),
            "weight": weight,
            "severity": severity,
        })
    return hits


def _emoji_like(ch):
    return unicodedata.category(ch) == "So" or 0x1F000 <= ord(ch) <= 0x1FAFF


def _unicode_hits(text):
    hits = []
    for i, ch in enumerate(text):
        cp = ord(ch)
        # ZWJ and variation selectors are legitimate inside emoji sequences.
        if cp == 0x200D and 0 < i < len(text) - 1:
            if _emoji_like(text[i - 1]) and _emoji_like(text[i + 1]):
                continue
        if 0xFE00 <= cp <= 0xFE0F and i > 0 and _emoji_like(text[i - 1]):
            continue
        if cp in INVISIBLE:
            name, severity = INVISIBLE[cp]
            # A leading BOM is ordinary file metadata; keep it soft.
            if cp == 0xFEFF and i == 0:
                severity = "soft"
            hits.append({
                "name": name,
                "category": "artifact",
                "start": i,
                "end": i + 1,
                "weight": 3.0 if severity == "hard" else 0.5,
                "severity": severity,
                "codepoint": f"U+{cp:04X}",
            })
        elif cp in UNUSUAL_SPACES:
            name, severity = UNUSUAL_SPACES[cp]
            hits.append({
                "name": name,
                "category": "typography",
                "start": i,
                "end": i + 1,
                "weight": 0.3,
                "severity": severity,
                "codepoint": f"U+{cp:04X}",
            })
        elif 0xFE00 <= cp <= 0xFE0F or 0xE0100 <= cp <= 0xE01EF:
            hits.append({
                "name": "variation selector",
                "category": "artifact",
                "start": i,
                "end": i + 1,
                "weight": 3.0,
                "severity": "hard",
                "codepoint": f"U+{cp:04X}",
            })
    return hits


def _homoglyph_hits(text):
    """Flag words that mix Latin with a confusable script, or use fullwidth /
    mathematical Latin instead of ASCII."""
    hits = []
    for m in re.finditer(r"\S+", text):
        token = m.group(0)
        latin = len(_LATIN.findall(token))
        other = len(_CONFUSABLE_OTHER.findall(token))
        lookalike = len(_LOOKALIKE_LATIN.findall(token))
        # Flag fullwidth/mathematical Latin outright.  For Cyrillic/Greek/
        # Armenian/Cherokee, require a mostly-Latin token so a legitimate
        # foreign-language word does not trip the layer.
        if lookalike or (latin >= 2 and 0 < other <= 2):
            hits.append({
                "name": "mixed-script token",
                "category": "artifact",
                "start": m.start(),
                "end": m.end(),
                "weight": 3.0,
                "severity": "hard",
                "detail": "mixed-script or look-alike Latin",
            })
    return hits


def _cluster(hits, category, window_words, min_distinct):
    """Find dense clusters of distinct markers in a rolling word window."""
    points = sorted(
        (h["word"], h["name"], h["start"], h["end"])
        for h in hits if h["category"] == category
    )
    if len(points) < min_distinct:
        return []
    clusters = []
    counts = Counter()
    left = 0
    for right, (word, name, _start, _end) in enumerate(points):
        counts[name] += 1
        while word - points[left][0] > window_words:
            old_name = points[left][1]
            counts[old_name] -= 1
            if counts[old_name] <= 0:
                del counts[old_name]
            left += 1
        if len(counts) >= min_distinct:
            start_word = points[left][0]
            end_word = word
            names = sorted(counts)
            # Merge overlapping windows so one passage yields one cluster.
            if clusters and start_word <= clusters[-1]["end_word"]:
                clusters[-1]["end_word"] = max(clusters[-1]["end_word"], end_word)
                clusters[-1]["distinct"] = max(clusters[-1]["distinct"], len(names))
                clusters[-1]["names"] = sorted(set(clusters[-1]["names"]) | set(names))
            else:
                clusters.append({
                    "category": category,
                    "start_word": start_word,
                    "end_word": end_word,
                    "distinct": len(names),
                    "names": names,
                })
    return clusters


def _sentence_metrics(text):
    sentences = [s.strip() for s in _SENTENCE.findall(text) if s.strip()]
    lengths = [len(s.split()) for s in sentences if s.split()]
    if not lengths:
        return {"n_sentences": 0}
    n = len(lengths)
    mean = sum(lengths) / n
    var = sum((x - mean) ** 2 for x in lengths) / n
    stdev = math.sqrt(var)
    starts = []
    for s in sentences:
        m = re.match(r"[A-Za-z']+", s)
        if m:
            starts.append(m.group(0).lower())
    top_start_share = 0.0
    if starts:
        top_start_share = round(max(Counter(starts).values()) / len(starts), 3)
    return {
        "n_sentences": n,
        "mean_words": round(mean, 2),
        "stdev_words": round(stdev, 2),
        "cv": round(stdev / mean, 3) if mean and n >= 2 else None,
        "min_words": min(lengths),
        "max_words": max(lengths),
        "short_share": round(sum(1 for x in lengths if x <= 8) / n, 3),
        "long_share": round(sum(1 for x in lengths if x >= 30) / n, 3),
        "top_start_share": top_start_share,
    }


def _lexical_diversity(text):
    words = re.findall(r"[A-Za-z]+(?:['’-][A-Za-z]+)?", text.lower())
    if not words:
        return {"ttr": None, "mattr_100": None, "hapax_share": None}
    counts = Counter(words)
    ttr = len(counts) / len(words)
    hapax = sum(1 for c in counts.values() if c == 1) / len(words)
    window = 100
    if len(words) >= window:
        ratios = []
        for i in range(0, len(words) - window + 1, window):
            chunk = words[i:i + window]
            ratios.append(len(set(chunk)) / len(chunk))
        mattr = sum(ratios) / len(ratios)
    else:
        mattr = ttr
    return {
        "ttr": round(ttr, 3),
        "mattr_100": round(mattr, 3),
        "hapax_share": round(hapax, 3),
    }


def _compression_metrics(text):
    raw = text.encode("utf-8")
    if len(raw) < 200:
        return {"available": False}
    z = zlib.compress(raw, 9)
    out = {
        "available": True,
        "zlib_ratio": round(len(z) / len(raw), 4),
        "zlib_bits_per_char": round(8 * len(z) / len(raw), 3),
    }
    if lzma is not None and len(raw) <= 200_000:
        try:
            l = lzma.compress(raw, preset=6)
            out["lzma_ratio"] = round(len(l) / len(raw), 4)
        except Exception:
            out["lzma_ratio"] = None
    counts = Counter(raw)
    n = len(raw)
    out["char_entropy_bits"] = round(
        -sum((c / n) * math.log2(c / n) for c in counts.values()), 3)
    return out


def _risk(score):
    if score >= 40:
        return "high"
    if score >= 15:
        return "moderate"
    return "low"


def scan(text, max_spans=None):
    """Return a Turnitout-layer evidence report for *text*.

    The report is intentionally additive: ``hard_total`` counts evidence that
    is strong enough to add to the base stop-slop hard count, while
    ``soft_total`` is kept separate.  ``score`` is a heuristic 0-100 composite
    for display; it is not a calibrated probability.

    ``max_spans`` bounds the returned span list for API responses. Counts and
    scores still use every hit; ``spans_truncated`` reports how many span
    records were omitted.
    """
    text = text or ""
    n_words = max(1, len(text.split()))
    starts, ends = _word_offsets(text)

    hits = []
    hits += _collect_rules(text, _AI_TELL_RULES, "trigger", "hard")
    hits += _collect_words(text, _RARE_RE, "register", 0.5, "soft")
    hits += _collect_words(text, _FORMAL_RE, "formal", 0.2, "soft")
    hits += _collect_words(text, _RARE_PHRASE_RE, "rare_phrase", 2.0, "hard")
    hits += _collect_words(text, _HEDGE_RE, "hedge", 0.35, "soft")
    hits += _collect_words(text, _DISCOURSE_RE, "discourse", 0.25, "soft")
    hits += _collect_words(text, _DETERMINER_RE, "determiner", 0.25, "soft")
    hits += _collect_rules(text, _STRUCTURAL_RULES, "structure", "soft")
    hits += _unicode_hits(text)
    hits += _homoglyph_hits(text)

    for h in hits:
        h["word"] = _word_index(starts, h["start"])
        h["layer"] = "turnitout"
        h["why"] = _WHY.get(h["category"], "")

    # Cluster detection.  Windows are in words; thresholds are heuristics.
    clusters = []
    clusters += _cluster(hits, "register", 250, 4)
    clusters += _cluster(hits, "hedge", 150, 3)
    clusters += _cluster(hits, "discourse", 300, 5)
    clusters += _cluster(hits, "structure", 200, 3)

    for c in clusters:
        c["span_start"] = min(h["start"] for h in hits
                               if h["category"] == c["category"]
                               and c["start_word"] <= h["word"] <= c["end_word"])
        c["span_end"] = max(h["end"] for h in hits
                             if h["category"] == c["category"]
                             and c["start_word"] <= h["word"] <= c["end_word"])
        c["why"] = _WHY["cluster"]

    metrics = {
        "n_words": n_words,
        "ai_tell_hits": sum(1 for h in hits if h["category"] == "trigger"),
        "rare_synonym_hits": sum(1 for h in hits if h["category"] == "register"),
        "rare_phrase_hits": sum(1 for h in hits if h["category"] == "rare_phrase"),
        "formal_word_hits": sum(1 for h in hits if h["category"] == "formal"),
        "hedge_hits": sum(1 for h in hits if h["category"] == "hedge"),
        "discourse_hits": sum(1 for h in hits if h["category"] == "discourse"),
        "determiner_hits": sum(1 for h in hits if h["category"] == "determiner"),
        "structural_hits": sum(1 for h in hits if h["category"] == "structure"),
        "unicode_hard": sum(1 for h in hits
                            if h["category"] == "artifact"
                            and h["severity"] == "hard" and "codepoint" in h),
        "unicode_soft": sum(1 for h in hits
                            if h["category"] in ("artifact", "typography")
                            and h["severity"] == "soft"),
        "homoglyph_words": sum(1 for h in hits if h["category"] == "artifact"
                               and h.get("detail") == "mixed-script or look-alike Latin"),
    }
    evasion = (metrics["rare_synonym_hits"] + metrics["rare_phrase_hits"]
               + metrics["hedge_hits"] + metrics["discourse_hits"]
               + metrics["determiner_hits"] + metrics["structural_hits"])
    metrics["evasion_hits"] = evasion
    for key in ("ai_tell_hits", "rare_synonym_hits", "rare_phrase_hits",
                "hedge_hits", "discourse_hits", "determiner_hits",
                "structural_hits", "evasion_hits"):
        metrics[key.replace("_hits", "_per_1000")] = round(
            1000.0 * metrics[key] / n_words, 2)

    metrics["sentence_length"] = _sentence_metrics(text)
    metrics["lexical_diversity"] = _lexical_diversity(text)
    metrics["contractions"] = len(_CONTRACTION.findall(text))
    metrics["compression"] = _compression_metrics(text)
    metrics["nfc_normalized"] = unicodedata.is_normalized("NFC", text)

    hard_total = (metrics["ai_tell_hits"] + metrics["rare_phrase_hits"]
                  + metrics["unicode_hard"] + metrics["homoglyph_words"])
    soft_total = (metrics["rare_synonym_hits"] + metrics["formal_word_hits"]
                  + metrics["hedge_hits"] + metrics["discourse_hits"]
                  + metrics["determiner_hits"] + metrics["structural_hits"]
                  + metrics["unicode_soft"])

    # Composite display score: weighted evidence density plus cluster and
    # artifact bonuses.  A short text cannot support a high score, so the
    # whole composite is scaled by a length-confidence factor.  Concrete
    # invisible-Unicode artifacts still get a moderate floor.  Not a
    # probability.
    weighted = sum(h["weight"] for h in hits)
    density = 100.0 * weighted / n_words
    cluster_bonus = 0.0
    for c in clusters:
        if c["category"] == "register":
            cluster_bonus += 12.0
        elif c["category"] == "hedge":
            cluster_bonus += 8.0
        elif c["category"] == "discourse":
            cluster_bonus += 6.0
        elif c["category"] == "structure":
            cluster_bonus += 4.0
    artifact_bonus = min(24.0, 8.0 * metrics["unicode_hard"])
    if metrics["homoglyph_words"]:
        artifact_bonus = min(24.0, artifact_bonus + 8.0 * metrics["homoglyph_words"])
    confidence = min(1.0, n_words / 100.0)
    score = int(round(min(100.0, max(0.0,
        (density * 8.0 + cluster_bonus + artifact_bonus) * confidence))))
    if metrics["unicode_hard"] or metrics["homoglyph_words"]:
        score = max(score, 15)
    risk = _risk(score)

    artifact_hits = metrics["unicode_hard"] + metrics["homoglyph_words"]
    phrase_hits = metrics["ai_tell_hits"] + metrics["rare_phrase_hits"]
    if hard_total == 0 and soft_total == 0:
        classification = "no layer evidence"
    elif artifact_hits and not (phrase_hits or evasion or clusters):
        classification = "Unicode artifacts"
    elif phrase_hits and evasion >= 3:
        classification = "mixed AI phrasing + evasion fingerprint"
    elif phrase_hits:
        classification = "unedited AI phrasing"
    elif evasion >= 5 or clusters:
        classification = "humanizer fingerprint"
    elif metrics["unicode_soft"]:
        classification = "typographic artifacts"
    else:
        classification = "weak layer evidence"

    # Signals: per-name counts plus cluster summaries, sorted by weight.
    grouped = defaultdict(lambda: {"count": 0, "weight": 0.0,
                                   "severity": "soft", "category": ""})
    for h in hits:
        key = (h["category"], h["name"])
        grouped[key]["count"] += 1
        grouped[key]["weight"] = h["weight"]
        grouped[key]["severity"] = h["severity"]
        grouped[key]["category"] = h["category"]
    signals = []
    for (category, name), value in grouped.items():
        signals.append({
            "name": name,
            "category": category,
            "count": value["count"],
            "weight": value["weight"],
            "severity": value["severity"],
            "why": _WHY.get(category, ""),
        })
    for c in clusters:
        signals.append({
            "name": f"{c['category']} cluster ({c['distinct']} distinct)",
            "category": "cluster",
            "count": 1,
            "weight": 2.0 if c["category"] == "register" else 1.2,
            "severity": "soft",
            "why": _WHY["cluster"],
            "names": c["names"],
        })
    signals.sort(key=lambda s: (-(s["weight"] * s["count"]), -s["count"], s["name"]))

    summary_bits = []
    for key, label in (
        ("ai_tell_hits", "AI trigger phrase"),
        ("rare_phrase_hits", "rare phrase"),
        ("rare_synonym_hits", "rare synonym"),
        ("hedge_hits", "injected hedge"),
        ("discourse_hits", "rotated discourse marker"),
        ("structural_hits", "structural rewrite artifact"),
        ("unicode_hard", "invisible Unicode artifact"),
        ("unicode_soft", "unusual space"),
        ("homoglyph_words", "mixed-script word"),
    ):
        if metrics[key]:
            suffix = "" if metrics[key] == 1 else "s"
            summary_bits.append(f"{metrics[key]} {label}{suffix}")
    summary = (", ".join(summary_bits) if summary_bits
               else "No Turnitout-layer evidence.")

    span_out = hits
    spans_truncated = 0
    if max_spans is not None and len(hits) > max_spans:
        ranked = sorted(hits, key=lambda h: (-h["weight"], h["start"]))
        span_out = sorted(ranked[:max_spans], key=lambda h: (h["start"], h["end"]))
        spans_truncated = len(hits) - len(span_out)

    return {
        "version": VERSION,
        "source": SOURCE,
        "score": score,
        "risk": risk,
        "classification": classification,
        "summary": summary,
        "total": hard_total + soft_total,
        "hard_total": hard_total,
        "soft_total": soft_total,
        "signals": signals[:40],
        "clusters": clusters,
        "spans": span_out,
        "spans_truncated": spans_truncated,
        "metrics": metrics,
    }


def per_word_marks(text):
    """Array over whitespace-separated words with 1 where a high-confidence
    Turnitout-layer marker overlaps the word.  Exposed for callers that want
    to test the layer as a separate score stream; the calibrated ``slop``
    action does not use it."""
    words = text.split()
    marks = [0] * len(words)
    if not words:
        return marks
    starts, ends = _word_offsets(text)
    report = scan(text)
    for h in report["spans"]:
        if h["severity"] != "hard":
            continue
        s, e = h["start"], h["end"]
        for j, (ws, we) in enumerate(zip(starts, ends)):
            if ws < e and we > s:
                marks[j] += 1
    return marks
