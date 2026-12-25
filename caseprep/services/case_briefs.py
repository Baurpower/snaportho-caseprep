"""Variant-aware case briefs plus board content for CasePrep packets.

Briefs live in ``data/caseprep/briefs/generated/<slug>.json`` (built offline by
``scripts/briefs/generate.py`` from the procedure's AI draft or certified
payload, its approved approach packets and Orthobullets-tested board facts;
every line cites its evidence). Board content lives in
``data/caseprep/briefs/board/<slug>.json`` (``scripts/briefs/export_board.py``):
CORTEX practice questions and AAOS guideline recommendations for the
procedure's topics.

A brief holds ``common`` content plus 1-4 ``variants`` (e.g. lateral
split-depression vs bicondylar plateau). The resident's prompt picks the
variant by its match terms; otherwise the default variant is used and the
packet names the others.

Only briefs whose ``status`` is servable are used. The generator writes
``ai_brief`` when its review pass finds no critical or high-confidence major
problem, and ``needs_review`` otherwise (not served). A surgeon who fixes a
brief by hand sets ``human_reviewed`` with ``reviewed_by``/``reviewed_at``
(``scripts/briefs/grade.py --mark-reviewed``). AI briefs carry REVIEW_LABEL.
Set ``CASEPREP_BRIEFS=0`` to turn briefs and board content off.
"""

from __future__ import annotations

import json
import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from caseprep.pipelines.shared import item

ROOT = Path(__file__).resolve().parents[2] / "data" / "caseprep" / "briefs"
BRIEF_DIR = ROOT / "generated"
BOARD_DIR = ROOT / "board"
REVIEW_LABEL = "AI brief — not reviewed"
SERVABLE_STATUSES = {"ai_brief", "human_reviewed"}
SOURCE_PREFIX = "aibrief"
BOARD_PREFIX = "board"
APPROACH_SECTIONS = ("approach_quick_brief", "approach_exposure", "approach_safety")
CLINICAL_SECTIONS = ("decision_points", "operative_flow", "anatomy", "pitfalls", "teaching_topics", "postop")
PRACTICE_LIMIT = 8
ORAL_LIMIT = 6
PIMP_LIMIT = 24
GUIDANCE_STRENGTH = {"strong": "Strong", "moderate": "Moderate", "limited": "Limited", "consensus": "Consensus"}


def enabled() -> bool:
    return os.getenv("CASEPREP_BRIEFS", "1").strip().lower() not in {"0", "false", "off", "no"}


def _safe(slug: Optional[str]) -> bool:
    return bool(slug) and "/" not in slug and "\\" not in slug and not slug.startswith(".")


# Evidence ids (D12, F4) that leaked out of cite arrays into resident-visible text:
# "(F4)", "(D23, D25)", "per D18". A# is left alone: it collides with pulleys (A1-A4).
_LEAKED_IDS = re.compile(r"\s*\((?:per |see )?[DF]\d{1,3}(?:\s*[,;/]\s*(?:per )?[DF]\d{1,3})*\)|\s+per [DF]\d{1,3}\b")
# An object the writer returned where a string belonged, saved as its Python repr.
_REPR_TEXT = re.compile(r"""^\{'text': (['"])(.*?)\1, 'cite': \[[^\]]*\]\}$""", re.S)


def clean_text(text: str) -> str:
    """Strip leaked evidence ids and unwrap repr'd {'text': ..., 'cite': [...]} strings."""
    m = _REPR_TEXT.match(text)
    if m:
        text = m.group(2).replace("\\'", "'")
    return _LEAKED_IDS.sub("", text)


def _clean_tree(node: Any) -> Any:
    if isinstance(node, str):
        return clean_text(node)
    if isinstance(node, list):
        return [_clean_tree(v) for v in node]
    if isinstance(node, dict):
        return {k: (v if k == "cite" else _clean_tree(v)) for k, v in node.items()}
    return node


def review_label(brief: Optional[Dict[str, Any]]) -> str:
    if brief and brief.get("evidence_base") == "ondemand" and brief.get("status") != "human_reviewed":
        from caseprep.services.ondemand_briefs import REVIEW_LABEL as ONDEMAND_LABEL
        return ONDEMAND_LABEL
    if brief and brief.get("status") == "human_reviewed":
        who = brief.get("reviewed_by")
        return f"Brief reviewed by {who}" if who else "Brief reviewed"
    return REVIEW_LABEL


@lru_cache(maxsize=256)
def _read(directory: str, slug: str) -> Optional[Dict[str, Any]]:
    path = Path(directory) / f"{slug}.json"
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if data.get("slug") == slug else None


def load_brief(slug: Optional[str]) -> Optional[Dict[str, Any]]:
    if not enabled() or not _safe(slug):
        return None
    data = _read(str(BRIEF_DIR), slug) or _ondemand("load_brief", slug)
    if not data or data.get("status") not in SERVABLE_STATUSES or not data.get("variants"):
        return None
    return {**data, "common": _clean_tree(data.get("common") or {}), "variants": _clean_tree(data["variants"]),
            "gaps": _clean_tree(data.get("gaps") or [])}


def load_board(slug: Optional[str]) -> Optional[Dict[str, Any]]:
    if not enabled() or not _safe(slug):
        return None
    return _read(str(BOARD_DIR), slug) or _ondemand("load_board", slug)


def _ondemand(fn: str, slug: str) -> Optional[Dict[str, Any]]:
    """Briefs built at request time for procedures the registry lacks (ondemand_briefs)."""
    try:
        from caseprep.services import ondemand_briefs
        return getattr(ondemand_briefs, fn)(slug)
    except Exception:  # noqa: BLE001 — a broken runtime dir must not break curated packets
        return None


def has_brief(slug: Optional[str]) -> bool:
    return load_brief(slug) is not None


# ---------------------------------------------------------------- variant choice
# "non comminuted", "no flap": the word right before the term rules it out. (Prompts are
# normalized first, so a hyphen is already a space; "nonunion" is one word and unaffected.)
_NOT_NEGATED = r"(?<!\bnon )(?<!\bnot )(?<!\bno )(?<!\bwithout )"


def _matching_terms(prompt: str, terms: Iterable[str]) -> List[str]:
    found = []
    for term in terms or []:
        term = str(term).strip().lower()
        if len(term) < 2:
            continue
        if re.search(r"(?<![a-z0-9])" + _NOT_NEGATED + re.escape(term) + r"(?![a-z0-9])", prompt):
            found.append(term)
    return found


def _term_hits(prompt: str, terms: Iterable[str]) -> Tuple[int, int]:
    found = _matching_terms(prompt, terms)
    return len(found), max(map(len, found), default=0)


_APPROACH_STOPWORDS = {
    "approach", "approaches", "to", "the", "and", "of", "a", "an", "for", "with", "plus", "through",
    "separate", "open", "release", "procedure", "via", "or", "standard",
}


def _words(text: Any) -> List[str]:
    return re.sub(r"[^a-z0-9]+", " ", str(text or "").lower()).split()


def _specific_terms(brief: Dict[str, Any], terms: Iterable[str]) -> List[str]:
    """Drop match terms made only of the procedure's own name words.

    Every prompt for the procedure contains them ("carpal tunnel" in any carpal
    tunnel release prompt), so they would let the default variant outscore the
    variant the resident actually named ("endoscopic").
    """
    name = set(_words(str(brief.get("slug") or "").replace("_", " ")))
    return [t for t in terms or [] if not (set(_words(t)) and set(_words(t)) <= name)]


def _stem(word: str) -> str:
    # Crude, applied to both sides: "fibular"/"fibula", "malleoli"/"malleolus" stay comparable enough.
    return word[:-1] if len(word) > 4 and word.endswith(("s", "r")) else word


def _approach_variant(variants: List[Dict[str, Any]], default: Dict[str, Any],
                      approach_name: Optional[str]) -> Optional[Dict[str, Any]]:
    """A variant to use instead of the default when the selected approach contradicts it.

    Only when the default names an approach that shares no word with the selected
    one (a trimalleolar brief defaulting to prone posterolateral after the resident
    picked the lateral fibular approach). Variants are ranked by shared approach
    words, then by whether their approach is named first ("Lateral approach to
    fibula plus medial" beats "Posteromedial plus lateral fibular").
    """
    chosen_words = [_stem(w) for w in _words(approach_name) if w not in _APPROACH_STOPWORDS]
    chosen = set(chosen_words)
    if not chosen:
        return None

    def score(v: Dict[str, Any]) -> Tuple[int, int]:
        words = [_stem(w) for w in _words(v.get("approach_name")) if w not in _APPROACH_STOPWORDS]
        return len(chosen & set(words)), int(bool(words) and words[0] == chosen_words[0])

    default_words = [w for w in _words(default.get("approach_name")) if w not in _APPROACH_STOPWORDS]
    if not default_words or score(default)[0] > 0:
        return None  # the default's approach is unknown or agrees with the selection
    ranked = sorted(((score(v), i) for i, v in enumerate(variants) if v is not default), reverse=True)
    if not ranked or ranked[0][0][0] == 0 or (len(ranked) > 1 and ranked[0][0] == ranked[1][0]):
        return None
    return variants[ranked[0][1]]


_SHOULDER_ARTHROPLASTY = r"(?:hemi(?:arthroplasty)?|a?tsa|r?tsa|rsa|reverse|total shoulder|shoulder arthroplasty)"


def _revision_to_reverse(text: str) -> bool:
    """A shoulder replacement is being revised. This decides the version ahead of the
    approach: "failed hemi to rTSA" tied with the word "deltopectoral" once one was tapped."""
    if re.search(r"\b(?:hemi(?:arthroplasty)?|a?tsa|total shoulder)\b.*\b(?:to|into) (?:an? )?(?:reverse|rsa|rtsa)\b"
                 r"|\bfailed hemi", text):
        return True
    return bool(re.search(rf"(?<!not )(?<!not a )(?<!no )(?<!non )\b(?:revision|redo) (?:(?:left|right) )?{_SHOULDER_ARTHROPLASTY}\b"
                          rf"|\b{_SHOULDER_ARTHROPLASTY} (?:shoulder )?(?:arthroplasty )?(?:revision|redo)\b(?! (?:cuff|rotator|rcr))", text))


# "RSA for failed cuff repair": the cuff repair failed, so this is a primary replacement.
_EARLIER_CUFF = re.compile(r"\b(?:failed|revision|redo)(?: (?:failed|revision|redo|prior|previous|left|right|arthroscopic|open|massive))*"
                           r" (?:rotator cuff|cuff|rcr)\b(?: repairs?\b)?")


def _without_earlier_cuff(brief: Dict[str, Any], text: str) -> str:
    replacement = brief.get("slug") in ("reverse_shoulder_arthroplasty", "total_shoulder_arthroplasty")
    return _EARLIER_CUFF.sub("cuff", text) if replacement else text


def pick_variant(brief: Dict[str, Any], prompt: str,
                 approach_name: Optional[str] = None) -> Tuple[Dict[str, Any], bool]:
    """(variant, matched): the variant the prompt names, else the one matching
    the selected approach, else the default one.

    A tie on the number of terms is not a match: the default version wins it if it is
    one of the tied ones, else the longest term does, and ``matched`` is False. The
    exception, when the default is not tied: a term that contains every term of the other
    tied versions ("pediatric trigger thumb" over "trigger thumb") is a real match.
    """
    from procedure_registry import carpal_tunnel_technique, without_other_joints

    prompt = without_other_joints(prompt or "", str(brief.get("slug") or ""))
    if brief.get("slug") == "carpal_tunnel_release":
        prompt = carpal_tunnel_technique(prompt)[1]  # leave out the earlier operation
    text = _without_earlier_cuff(brief, " " + " ".join(_words(prompt)) + " ")
    variants = brief.get("variants") or []
    if brief.get("slug") == "reverse_shoulder_arthroplasty" and _revision_to_reverse(text):
        for v in variants:
            if v.get("id") == "revision_to_rsa":
                return v, True
    scored = [(_term_hits(text, _specific_terms(brief, v.get("match_terms"))), i) for i, v in enumerate(variants)]
    best = max(scored, key=lambda s: (s[0], -s[1]), default=((0, 0), 0))
    default = next((v for v in variants if v.get("is_default")), variants[0])
    if best[0][0] > 0:
        tied = [variants[i] for (hits, _longest), i in scored if hits == best[0][0]]
        if len(tied) > 1:
            if any(v is default for v in tied):
                return default, False
            found = [_matching_terms(text, _specific_terms(brief, v.get("match_terms"))) for v in tied]
            for i, version in enumerate(tied):
                rivals = [t for j, terms in enumerate(found) if j != i for t in terms]
                if any(all(t != term and f" {t} " in f" {term} " for t in rivals) for term in found[i]):
                    return version, True
            return variants[best[1]], False
        return variants[best[1]], True
    by_approach = _approach_variant(variants, default, approach_name)
    if by_approach is not None:
        return by_approach, True
    return default, False


# ---------------------------------------------------------------- requests no version covers
_ASKED = {"revision": "a revision", "redo": "a redo", "failed": "a failed prior procedure", "flap": "a flap"}
_ASKED_RE = re.compile(r"\b(revisions?|redo|failed|flaps?)\b")
# "not a revision", "no prior flap".
_NOT_ASKED = re.compile(r"\b(?:non|not|no|without)(?: (?:a|an|any|prior|previous))* (?:revisions?|redo|failed|flaps?)\b")
# Failed nonoperative care is the usual reason for the primary operation, not a failed one.
_FAILED_NONOP = re.compile(
    r"\bfailed (?:to\b|(?:(?:\d+|a|an|the|of|and|all|trial|course|weeks?|months?|years?|extensive|prior|initial|maximal"
    r"|prolonged) )*(?:conservative|nonoperative|non operative|nonop|nonsurgical|non surgical|medical|pt|physical therapy"
    r"|therapy|splint\w*|brac\w*|inject\w*|cast\w*|steroids?|nsaids?|closed (?:reduction|treatment|management))\b)")


def uncovered_words(brief: Dict[str, Any], variant: Dict[str, Any], prompt: str) -> List[str]:
    """Which of revision / redo / failed / flap the prompt asks for and this version does not cover.

    Covered means the procedure or version is named for it ("Revision after failed release"),
    or the version's own matching term is in the prompt ("flap tear"). A version for
    revisions covers "redo" and "failed" too.
    """
    from procedure_registry import without_other_joints

    prompt = without_other_joints(prompt or "", str(brief.get("slug") or ""))
    text = " ".join(_words(prompt)).replace("re do", "redo")
    text = _without_earlier_cuff(brief, _FAILED_NONOP.sub(" ", _NOT_ASKED.sub(" ", text)))
    asked = [w.removesuffix("s") for w in dict.fromkeys(_ASKED_RE.findall(text))]
    if not asked:
        return []
    terms = variant.get("match_terms") or []
    name = set(_words(f"{str(brief.get('slug') or '').replace('_', ' ')} {variant.get('label')}"))
    hit = {w for t in terms if _term_hits(f" {text} ", [" ".join(_words(t))])[0] for w in _words(t)}
    is_revision = bool({"revision", "redo"} & (name | {w for t in terms for w in _words(t)}))

    # A flap that is part of the operation's own approach ("posterior gluteal myocutaneous
    # flap"). Plural "full-thickness flaps" is only how the skin is raised.
    approach = _words(((brief.get("common") or {}).get("approach") or {}).get("name"))
    kinds = re.findall(r"(\w+) flaps?\b", text)
    own_flap = "flap" in approach and all(k in approach or k in {"a", "the", "with", "and"} for k in kinds)

    def covered(word: str) -> bool:
        if word == "flap" and own_flap:
            return True
        return word in name or word in hit or (is_revision and word != "flap")

    return [w for w in dict.fromkeys(asked) if not covered(w)]


def _procedure_name(brief: Dict[str, Any]) -> str:
    slug = str(brief.get("slug") or "")
    from procedure_registry import get_procedure_definition

    definition = get_procedure_definition(slug)
    return (definition.display_name if definition else (brief.get("ondemand") or {}).get("display_name")) \
        or slug.replace("_", " ").capitalize()


def uncovered_notice(brief: Dict[str, Any], variant: Dict[str, Any], prompt: str) -> Optional[str]:
    """What this version covers and what was asked for, when it does not cover it."""
    words = uncovered_words(brief, variant, prompt)
    if not words:
        return None
    asked = " and ".join(dict.fromkeys(_ASKED[w] for w in words))
    if re.search(r"\bflap tears?\b", " ".join(_words(prompt))):
        asked = asked.replace("a flap", "a flap tear")
    return (f"Heads up: this brief covers {_procedure_name(brief)}: {variant.get('label')}. "
            f"You asked for {asked}, which it does not cover. Confirm the plan with your attending.")


# ---------------------------------------------------------------- brief vs selected approach
@lru_cache(maxsize=1)
def _approach_fit() -> Dict[str, Dict[str, List[str]]]:
    """{procedure: {approach_id: [versions that describe it]}}; see the file's "about"."""
    try:
        return json.loads((ROOT / "approach_fit.json").read_text(encoding="utf-8"))["procedures"]
    except (OSError, ValueError, KeyError):
        return {}


_SHOW_ALL = "; show all approaches"


def split_show_all(prompt: str) -> Tuple[str, bool]:
    """(the prompt without the "More approaches" marker, whether it was there)."""
    text = (prompt or "").strip()
    return (text[:-len(_SHOW_ALL)].strip(), True) if text.lower().endswith(_SHOW_ALL) else (text, False)


def approach_options(slug: Optional[str], prompt: str, approaches: List[Dict[str, Any]], show_all: bool) -> List[Dict[str, Any]]:
    """The approach question's options: those a brief describes first, the others behind
    "More approaches", which asks again with the full list. An approach nobody reviewed is
    not hidden, and nothing is when no option is covered or only one would be."""
    from procedure_registry import opens_nailing_brief

    fit = _approach_fit().get(str(slug), {})

    def uncovered(option: Dict[str, Any]) -> bool:
        return fit.get(str(option.get("approach_id"))) == [] and not opens_nailing_brief(slug, option["name"])

    rest = [o for o in approaches if uncovered(o)]
    first = [o for o in approaches if o not in rest]
    hide = len(first) > 1 and len(rest) > 1 and not show_all
    options = [{"label": o["name"], "prompt": f"{prompt} using the {o['name']}"} for o in (first if hide else first + rest)]
    return options + ([{"label": "More approaches", "prompt": prompt + _SHOW_ALL}] if hide else [])


def approach_notice(brief: Dict[str, Any], variant: Dict[str, Any], approach_id: Optional[str],
                    approach_name: Optional[str]) -> Optional[str]:
    """Says that this version describes another approach than the selected one.

    Decided by the reviewed table, not by comparing names: "minimally invasive posterior"
    and "percutaneous (Essex-Lopresti)" are one corridor, Boyd and Kocher are not. An
    approach nobody reviewed gets no notice.
    """
    covering = _approach_fit().get(str(brief.get("slug")), {}).get(str(approach_id))
    if covering is None or not approach_name or "*" in covering or variant.get("id") in covering:
        return None
    selected = re.sub(r"\s*\(periprosthetic[^)]*\)", "", approach_name).strip()
    described = str(variant.get("approach_name") or ((brief.get("common") or {}).get("approach") or {}).get("name") or "")
    # Drop editorial asides: "(default; dorsal variants use their own approach)".
    described = re.sub(r"\s*\([^)]*(?:;|default|variant)[^)]*\)", "", described)
    described = re.split(r"[;.] ", described)[0].strip().rstrip(".;")
    text = f'Heads up: the selected approach is "{selected}", but this version describes a different one'
    text += f": {described}. " if described else ". "
    text += "Its setup, incision and exposure steps may not apply. "
    other = next((v.get("label") for v in brief.get("variants") or [] if v.get("id") in covering), None)
    return text + (f'Switch to the "{other}" version if it fits your case; it covers this approach.' if other
                   else "No version of this brief covers it. Confirm the plan with your attending.")


def version_notice(brief: Dict[str, Any], variant: Dict[str, Any], prompt: str,
                   approach_id: Optional[str] = None, approach_name: Optional[str] = None) -> Optional[str]:
    """Everything this version does not cover: what was asked for, then the approach."""
    asked = uncovered_notice(brief, variant, prompt)
    approach = approach_notice(brief, variant, approach_id, approach_name)
    if asked and approach:
        attending = " Confirm the plan with your attending."
        if approach.endswith(attending):
            asked = asked.removesuffix(attending)
        return f"{asked} Also, {approach.removeprefix('Heads up: ')}"
    return asked or approach


# ---------------------------------------------------------------- item helpers
def _ids(slug: str, cites: Iterable[str]) -> List[str]:
    return [f"{SOURCE_PREFIX}:{slug}:{c}" for c in dict.fromkeys(cites or []) if c]


def _entry(slug: str, key: str, question: str, answer: str, category: str, cites: Iterable[str],
           detail: str = "") -> Optional[Dict[str, Any]]:
    cites = list(cites or [])
    entry = item(prefix=f"aibrief-{key}", question=question, answer=answer, category=category,
                 sources=_ids(slug, cites), supporting_detail=detail, confidence=0.75, generated=True)
    if entry is None:
        return None
    entry.update({
        "source": "ai_brief",
        "provenance": "generated",
        "claim_support": "unsupported" if set(cites) <= {"K"} else "indirect",
        "procedure_relevance": "direct",
    })
    if set(cites) <= {"K"} and not detail:
        entry["supporting_detail"] = "Standard technique; not from a cited source."
    return entry


def _keep(rows: Iterable[Optional[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    return [r for r in rows if r]


def _danger(slug: str, rows: List[Dict[str, Any]], key: str) -> List[Dict[str, Any]]:
    return _keep(_entry(slug, key, d.get("structure") or "Structure at risk",
                        f"At risk: {d.get('when')}", "structure_at_risk", d.get("cite"),
                        detail=f"Protect: {d.get('protect')}") for d in rows)


def other_variant_note(brief: Dict[str, Any], variant: Dict[str, Any], matched: bool) -> Optional[str]:
    others = [v.get("label") for v in brief.get("variants") or [] if v is not variant and v.get("label")]
    if not others:
        return None
    if matched:
        lead = f"Brief for: {variant.get('label')}."
    elif variant.get("is_default"):
        lead = f"Showing the most common version: {variant.get('label')}."
    else:
        lead = f"Showing the closest version: {variant.get('label')}."
    examples = [str((v.get("match_terms") or [""])[0]) for v in brief["variants"] if v is not variant]
    hint = ", ".join(f"'{t}'" for t in examples if t)
    return f"{lead} Other versions: {'; '.join(others)}." + (f" Add {hint} to your case to switch." if hint else "")


# ---------------------------------------------------------------- packet pieces
def brief_sections(brief: Dict[str, Any], variant: Dict[str, Any]) -> Dict[str, List[Dict[str, Any]]]:
    slug = brief["slug"]
    common = brief.get("common") or {}
    postop = common.get("postop") or {}
    out: Dict[str, List[Dict[str, Any]]] = {}
    out["decision_points"] = _keep([
        *(_entry(slug, "indication", "When to operate", r.get("text"), "indication", r.get("cite"))
          for r in common.get("indication") or []),
        *(_entry(slug, "decision", r.get("title"), r.get("text"), "decision", r.get("cite"))
          for r in [*(variant.get("decisions") or []), *(common.get("decisions") or [])]),
    ])
    out["operative_flow"] = _keep([
        *(_entry(slug, "setup", "Setup", r.get("text"), "setup", r.get("cite")) for r in common.get("setup") or []),
        *(_entry(slug, "step", f"{i + 1}. {r.get('title')}", r.get("text"), "critical_step", r.get("cite"))
          for i, r in enumerate(common.get("steps") or [])),
    ])
    out["pitfalls"] = _keep(
        _entry(slug, "moment", m.get("step"), f"Mistake: {m.get('mistake')}", "pitfall", m.get("cite"),
               detail=f"Check: {m.get('check')}")
        for m in variant.get("critical_moments") or [])
    out["anatomy"] = _danger(slug, [*(variant.get("danger") or []), *(common.get("danger") or [])], "danger")
    out["teaching_topics"] = _keep(
        _entry(slug, "mustknow", "Must know", r.get("text"), "must_know", r.get("cite"))
        for r in common.get("must_know") or [])
    weight_bearing = variant.get("weight_bearing") or postop.get("weight_bearing")
    cites = postop.get("cite") or []
    out["postop"] = _keep([
        *(_entry(slug, "postop", label, value, "postop", cites) for label, value in (
            ("Weight bearing", weight_bearing), ("Immobilization", postop.get("immobilization")),
            ("Motion", postop.get("motion")), ("DVT prophylaxis", postop.get("dvt")),
            ("Follow-up", postop.get("follow_up")))),
        *(_entry(slug, "postop-note", "For this case", r.get("text"), "postop", r.get("cite"))
          for r in variant.get("postop_notes") or []),
        *(_entry(slug, "redflag", "Red flag", text, "postop", cites) for text in postop.get("red_flags") or []),
        *(_entry(slug, "ask", "Ask your attending", text, "postop", ["K"],
                  detail="Surgeon-dependent; confirm before the case.") for text in postop.get("ask_attending") or []),
    ])
    return {k: v for k, v in out.items() if v}


def brief_approach_sections(brief: Dict[str, Any], variant: Dict[str, Any]) -> Dict[str, List[Dict[str, Any]]]:
    slug = brief["slug"]
    common = brief.get("common") or {}
    approach = common.get("approach") or {}
    name = variant.get("approach_name") or approach.get("name") or ""
    incision = approach.get("incision") or {}
    quick = _keep([
        _entry(slug, "approach", "Approach", name, "exposure", incision.get("cite")),
        *(_entry(slug, "approach-note", "For this case", r.get("text"), "exposure", r.get("cite"))
          for r in variant.get("approach_notes") or []),
        _entry(slug, "incision", "Incision", incision.get("text"), "exposure", incision.get("cite")),
        *(_entry(slug, "setup", "Setup", r.get("text"), "setup", r.get("cite")) for r in common.get("setup") or []),
    ])
    exposure = _keep([
        *(_entry(slug, "interval", "Interval", r.get("text"), "exposure", r.get("cite"))
          for r in approach.get("intervals") or []),
        *(_entry(slug, "exposure", "Exposure", r.get("text"), "exposure", r.get("cite"))
          for r in approach.get("exposure") or []),
    ])
    safety = _keep(
        _entry(slug, "risk", "Structure at risk", f"{d.get('structure')}: {d.get('when')}", "structure_at_risk",
               d.get("cite"), detail=f"Protect: {d.get('protect')}")
        for d in [*(variant.get("danger") or []), *(common.get("danger") or [])])
    for entry in [*quick, *exposure, *safety]:
        entry["approach_name"] = name
    out = {"approach_quick_brief": quick, "approach_exposure": exposure, "approach_safety": safety}
    return {k: v for k, v in out.items() if v}


def brief_essentials(brief: Dict[str, Any], variant: Dict[str, Any], matched: bool,
                     notice: Optional[str] = None) -> Optional[Dict[str, Any]]:
    slug = brief["slug"]
    common = brief.get("common") or {}
    postop = common.get("postop") or {}
    indications = [r.get("text") for r in common.get("indication") or [] if r.get("text")]
    moments = variant.get("critical_moments") or []
    if not (indications or moments):
        return None
    note = " ".join(t for t in (notice, variant.get("your_case"), other_variant_note(brief, variant, matched)) if t)
    must = [r.get("text") for r in common.get("must_know") or [] if r.get("text")]
    priorities = [*(r.get("text") for r in variant.get("postop_notes") or []),
                  *(f"DVT: {postop['dvt']}" for _ in [0] if postop.get("dvt"))]
    asks = postop.get("ask_attending") or []

    def cites(rows: Iterable[Dict[str, Any]]) -> List[str]:
        return list(dict.fromkeys(s for r in rows for s in _ids(slug, [c for c in r.get("cite") or [] if c != "K"])))

    return {
        "indications": {
            "summary": indications[0] if indications else variant.get("plan") or "",
            "key_points": indications[1:4],
            "case_specific_note": note or None,
        },
        "critical_portion": {
            "name": f"Critical moments: {variant.get('label')}",
            "summary": variant.get("plan") or common.get("plan") or "",
            "why_it_matters": common.get("plan") or "",
            "execution_points": [f"{m.get('step')} Check: {m.get('check')}" for m in moments],
            "failure_mode": " ".join(m.get("mistake") or "" for m in moments[:2]).strip(),
        },
        "postop_protocol": {
            "summary": variant.get("weight_bearing") or postop.get("weight_bearing") or "Confirm the post-op plan with your attending.",
            "immediate_priorities": [p for p in priorities if p][:4],
            "immobilization": postop.get("immobilization") or None,
            "weight_bearing": variant.get("weight_bearing") or postop.get("weight_bearing") or None,
            "motion": postop.get("motion") or None,
            "follow_up": postop.get("follow_up") or None,
            "red_flags": list(postop.get("red_flags") or [])[:5],
            "variability_note": ("Ask your attending: " + " ".join(asks[:3])) if asks else
                                "Surgeon protocols vary; confirm before the case.",
        },
        "must_know": must,
        "variant": {"id": variant.get("id"), "label": variant.get("label"), "matched": matched,
                    "others": [v.get("label") for v in brief["variants"] if v is not variant]},
        "citations": {
            "indications.summary": cites((common.get("indication") or [])[:1]),
            "critical_portion.execution_points": cites(moments),
            "postop_protocol.summary": cites([postop]),
        },
        "verification": {
            "passed": False,
            "errors": [f"{review_label(brief)}: lines cite their evidence but have not been checked by a reviewer."],
            "core_claim_coverage": 0.0,
            "cited_evidence_count": len(cites([*moments, *(common.get("must_know") or [])])),
            "source_ids": cites(common.get("must_know") or [])[:8],
            "confidence": 0.75,
            "ai_draft": True,
        },
    }


def oral_items(brief: Dict[str, Any]) -> List[Dict[str, Any]]:
    slug = brief["slug"]
    return _keep(_entry(slug, "oral", q.get("q"), q.get("a"), "attending_question", q.get("cite"))
                 for q in (brief.get("common") or {}).get("oral_questions") or [])[:ORAL_LIMIT]


def practice_items(board: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """CORTEX board-style questions (choices inline) written from Orthobullets-tested facts."""
    out = []
    for rep in (board or {}).get("practice") or []:
        choices = rep.get("choices") or []
        answer = rep.get("answer")
        if not isinstance(answer, int) or not 0 <= answer < len(choices):
            continue
        letters = "ABCDEFG"
        stem = rep.get("stem", "").strip() + "\n" + "\n".join(f"{letters[i]}. {c}" for i, c in enumerate(choices))
        trap = rep.get("trap")
        detail = ""
        if isinstance(trap, int) and 0 <= trap < len(choices) and trap != answer and rep.get("trap_why"):
            detail = f"Why not {letters[trap]}: {rep['trap_why']}"
        entry = item(prefix="board-practice", question=stem, answer=f"{letters[answer]}. {choices[answer]} — {rep.get('why')}",
                     category="practice_question", sources=[f"{BOARD_PREFIX}:{board['slug']}:cortex"],
                     supporting_detail=detail, confidence=0.8, generated=True)
        if entry:
            entry.update({"source": "cortex", "provenance": "generated", "claim_support": "indirect",
                          "procedure_relevance": "direct", "difficulty": "medium"})
            out.append(entry)
        if len(out) >= PRACTICE_LIMIT:
            break
    return out


def guidance_items(board: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out = []
    for rec in (board or {}).get("guidance") or []:
        strength = GUIDANCE_STRENGTH.get(str(rec.get("strength")), str(rec.get("strength") or "").title())
        title = f"AAOS {rec.get('guideline')} ({rec.get('year')})"
        entry = item(prefix="board-aaos", question=title, answer=rec.get("statement"), category="guideline",
                     sources=[f"{BOARD_PREFIX}:{board['slug']}:{rec.get('id')}"],
                     supporting_detail=f"{strength} strength recommendation.", confidence=0.9)
        if entry:
            entry.update({"source": "aaos_cpg", "provenance": "rag", "claim_support": "direct",
                          "procedure_relevance": "indirect"})
            out.append(entry)
    return out


def _norm(text: str) -> set:
    words = re.findall(r"[a-z0-9]+", str(text or "").lower())
    stop = {"the", "a", "an", "of", "in", "to", "for", "and", "or", "is", "what", "which", "how", "why",
            "you", "your", "with", "on", "do", "does", "this", "that", "are", "be", "at", "it"}
    return {w for w in words if w not in stop}


def near_duplicate(question: str, seen: List[set], threshold: float = 0.6) -> bool:
    words = _norm(question)
    if not words:
        return True
    return any(len(words & other) / max(1, min(len(words), len(other))) >= threshold for other in seen)


def merge_questions(first: List[Dict[str, Any]], live: List[Dict[str, Any]], practice: List[Dict[str, Any]],
                    covered_text: str = "") -> List[Dict[str, Any]]:
    """Brief oral questions, then live ones that are not near-duplicates, then practice questions."""
    merged: List[Dict[str, Any]] = []
    seen: List[set] = []
    for entry in first:
        merged.append(entry)
        seen.append(_norm(entry.get("question")))
    room = PIMP_LIMIT - len(practice)
    for entry in live:
        if len(merged) >= room:
            break
        question = str(entry.get("question") or "")
        if not question or near_duplicate(question, seen):
            continue
        seen.append(_norm(question))
        merged.append(entry)
    return [*merged, *practice][:PIMP_LIMIT]


def sources(brief: Optional[Dict[str, Any]], board: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    if brief:
        slug = brief["slug"]
        evidence = brief.get("evidence") or {}
        for cid, ev in sorted(evidence.items()):
            titles = ev.get("source") or []
            title = "; ".join(str(t) for t in titles[:2]) if titles else ev.get("kind") or cid
            rows.append({"source_id": f"{SOURCE_PREFIX}:{slug}:{cid}", "url": "", "title": f"{title} — {ev.get('text', '')[:140]}"})
        rows.append({"source_id": f"{SOURCE_PREFIX}:{slug}:K", "url": "",
                     "title": "Standard technique (not source-backed; confirm with your attending)"})
    if board:
        slug = board["slug"]
        if board.get("practice"):
            rows.append({"source_id": f"{BOARD_PREFIX}:{slug}:cortex", "url": "https://snap-ortho.com/cortex",
                         "title": "SnapOrtho CORTEX board-style questions (written from Orthobullets-tested facts)"})
        for rec in board.get("guidance") or []:
            rows.append({"source_id": f"{BOARD_PREFIX}:{slug}:{rec.get('id')}", "url": rec.get("url") or "",
                         "title": f"AAOS CPG: {rec.get('guideline')} ({rec.get('year')})"})
    return rows


def _cited(node: Any, out: set) -> set:
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "cite" and isinstance(value, list):
                out.update(str(v) for v in value)
            else:
                _cited(value, out)
    elif isinstance(node, list):
        for value in node:
            _cited(value, out)
    return out


def brief_payload(brief: Dict[str, Any], board: Optional[Dict[str, Any]], variant: Dict[str, Any],
                  matched: bool, *, certified: bool, prompt: str = "",
                  approach_id: Optional[str] = None, approach_name: Optional[str] = None) -> Dict[str, Any]:
    """The whole brief for brief-first clients (``case_brief`` section, brief_version 1).

    Carries every variant so the client can switch locally, the evidence lines the brief
    cites (tap-to-source) and structured practice questions (tap-to-answer).

    Web and iOS open on this view and do not show the Essentials note there, so a version
    that does not cover the request, or describes another approach than the selected one,
    says so at the start of its ``your_case``.
    """
    variants = []
    for v in brief.get("variants") or []:
        notice = version_notice(brief, v, prompt, approach_id, approach_name)
        # ``notice`` is also sent alone, so a client can take it off the front and box it.
        variants.append({**v, "notice": notice, "your_case": f"{notice} {v.get('your_case') or ''}".strip()} if notice else v)
    cited = _cited([brief.get("common"), brief.get("variants")], set())
    evidence = brief.get("evidence") or {}
    return {
        "brief_version": 1,
        "slug": brief["slug"],
        "review_label": review_label(brief),
        "certified_packet": certified,
        "generated_at": brief.get("generated_at"),
        "selected_variant_id": variant.get("id"),
        "variant_matched": matched,
        "common": brief.get("common") or {},
        "variants": variants,
        "gaps": brief.get("gaps") or [],
        "evidence": {
            cid: {"text": ev.get("text"), "kind": ev.get("kind"),
                  "source": "; ".join(str(t) for t in (ev.get("source") or [])[:2])}
            for cid, ev in evidence.items() if cid in cited
        },
        "practice": [
            {k: rep.get(k) for k in ("fact_id", "stem", "choices", "answer", "why", "trap", "trap_why", "tested")}
            for rep in ((board or {}).get("practice") or [])[:PRACTICE_LIMIT]
        ],
        "guidance": list((board or {}).get("guidance") or []),
    }
