"""
Procedure Registry + Robust Resolver for BroBot /anatomy and case-prep.

New flow:
  User Prompt
    -> resolve_procedure(prompt)   # multi-stage, never raw text downstream
    -> canonical_slug (e.g. "tha_posterior")
    -> Playbook Router / Certified Gate (exact slug lookup only)
    -> Anatomy Pipeline / BroBot payload

All 60 procedure_ids from brobot_anatomy_router_v1_4 are canonical slugs.
The 24 certified (in data/anatomy_integration/certified_*.jsonl) are the primary
safe targets for resilient BroBot case-prep.

Resolver is deliberately "resident-to-resident": THA / total hip arthroplasty /
hip replacement / posterior THA / 72 yo ... THA all resolve to tha_posterior
(the most common certified THA playbook). Specific anterior/direct-anterior
resolve to tha_anterior. Hemi variants to hip_hemiarthroplasty.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from contextvars import ContextVar
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

try:
    from rapidfuzz import fuzz
except Exception:  # allow import even if not yet pip-installed; stage C will be skipped
    fuzz = None  # type: ignore


BASE_DIR = Path(__file__).resolve().parent


@dataclass(frozen=True)
class ProcedureDefinition:
    slug: str
    display_name: str
    aliases: List[str]
    specialty: str
    body_region: str


def _load_procedure_aliases() -> List[ProcedureDefinition]:
    """Load canonical aliases from data/anatomy/registry/procedure_aliases.jsonl.
    Falls back to a minimal embedded set (for dev safety if data not present).
    """
    aliases_path = BASE_DIR / "data" / "anatomy" / "registry" / "procedure_aliases.jsonl"
    loaded = []
    if aliases_path.exists():
        try:
            with aliases_path.open("r", encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        d = json.loads(line)
                        loaded.append(ProcedureDefinition(
                            slug=d["procedure_id"],
                            display_name=d["display_name"],
                            aliases=d.get("aliases", []),
                            specialty=d.get("specialty", "orthopaedics"),
                            body_region=d.get("body_region", "unknown"),
                        ))
            if loaded:
                return loaded
        except Exception as e:
            _log(f"⚠️ Failed to load procedure_aliases.jsonl ({e}); using fallback registry.")
    # Minimal fallback (subset of common certified for safety; full data preferred)
    fallback = [
        ProcedureDefinition("distal_radius_fracture_orif", "Distal Radius Fracture ORIF", ["distal radius orif"], "trauma", "wrist"),
        ProcedureDefinition("tha_posterior", "Total Hip Arthroplasty (Posterior Approach)", ["tha", "total hip arthroplasty"], "adult_reconstruction", "hip"),
        ProcedureDefinition("tha_anterior", "Total Hip Arthroplasty (Direct Anterior Approach)", ["direct anterior tha"], "adult_reconstruction", "hip"),
        ProcedureDefinition("tka", "Total Knee Arthroplasty", ["tka", "total knee"], "adult_reconstruction", "knee"),
        ProcedureDefinition("acl_reconstruction", "ACL Reconstruction", ["acl recon"], "sports", "knee"),
    ]
    return fallback


# ---------------------------------------------------------------------------
# Canonical registry loaded from data (or minimal fallback).
# The data/anatomy/registry/procedure_aliases.jsonl is the source of truth.
# ---------------------------------------------------------------------------

REGISTRY: List[ProcedureDefinition] = _load_procedure_aliases()

# (old hardcoded REGISTRY list removed; now loaded from data/anatomy/registry/procedure_aliases.jsonl)

SLUG_TO_DEF: Dict[str, ProcedureDefinition] = {p.slug: p for p in REGISTRY}
ALL_SLUGS: List[str] = [p.slug for p in REGISTRY]
CERTIFIED_SLUGS: set = {p.slug for p in REGISTRY if getattr(p, "is_certified", False) or (hasattr(p, "__dict__") and p.__dict__.get("is_certified"))}
# Fallback to explicit if aliases not yet marked (for safety during transition)
if not CERTIFIED_SLUGS:
    CERTIFIED_SLUGS = {
        "distal_radius_fracture_orif", "hip_hemiarthroplasty", "tha_posterior", "tha_anterior",
        "tka", "acl_reconstruction", "femoral_shaft_fracture_orif", "humeral_shaft_fracture_orif",
        "scfe_pinning", "posterior_lumbar_decompression_fusion", "total_shoulder_arthroplasty",
        "tibial_shaft_fracture_orif", "meniscus_repair", "reverse_shoulder_arthroplasty",
        "lateral_ankle_ligament_repair", "distal_femur_fracture_orif", "pelvis_ring_fracture_orif",
        "supracondylar_humerus_fracture_pediatric", "hallux_valgus_correction", "plantar_fasciitis_release",
        "quadriceps_tendon_repair", "acetabulum_fracture_orif_anterior", "acetabulum_fracture_orif_posterior",
        "monteggia_fracture_orif"
    }


# Resident shorthand and adjective/noun pairs canonicalised token-wise, so an
# alias and a real prompt land on the same spelling ("intertroch fx" and
# "intertrochanteric fracture"). Deliberately curated, never stemmed: "radius"
# and "radial", or "femoral neck" and "femur shaft", are different procedures.
_TOKEN_SYNONYMS = {
    "perc": "percutaneous",
    "tib": "tibial",
    "trimal": "trimalleolar",
    "bimal": "bimalleolar",
    "drf": "distal radius fracture",
    "bbfa": "both bone forearm",
    "bbfx": "both bone forearm fracture",
    "daa": "direct anterior",
    "prox": "proximal",
    "fem": "femoral",
    "fx": "fracture",
    "fxs": "fracture",
    "fractures": "fracture",
    "fracure": "fracture",
    "acetabular": "acetabulum",
    "pelvic": "pelvis",
    "meniscal": "meniscus",
    "intertroch": "intertrochanteric",
    "arthroscopic": "arthroscopy",
    "hemi": "hemiarthroplasty",
    "knees": "knee",
    "hips": "hip",
    "shoulders": "shoulder",
    "ankles": "ankle",
    "tendons": "tendon",
    "peds": "pediatric",
    "pediatrics": "pediatric",
    "imn": "nailing",
    "intramedullary": "nailing",
    "nail": "nailing",
    "nailed": "nailing",
    "crpp": "pinning",
    "pin": "pinning",
    "pins": "pinning",
    "pinned": "pinning",
    "scope": "arthroscopy",
    "scoped": "arthroscopy",
    "plate": "plating",
    "plates": "plating",
    "mipo": "plating",
    "mio": "plating",
    "exfix": "external_fixation",
}


def _normalize(text: str) -> str:
    """Lowercase, strip punctuation, canonicalise shorthand, collapse whitespace."""
    if not text:
        return ""
    t = text.lower()
    t = re.sub(r"[^\w\s]", " ", t)
    tokens = [_TOKEN_SYNONYMS.get(token, token) for token in t.split()]
    return " ".join(tokens).strip()


def _get_display_for_slug(slug: Optional[str]) -> str:
    if not slug:
        return ""
    d = SLUG_TO_DEF.get(slug)
    return d.display_name if d else slug


# ---------------------------------------------------------------------------
# Token matching primitives
#
# Substring containment ("tha" in "what are the tendons that...") and
# rapidfuzz.WRatio over whole prompts (which falls back to partial matching and
# scores ~85 for any prompt sharing one token with an alias) both produced
# confident matches to unrelated procedures. Every stage below therefore works
# on word-boundary tokens and requires the *alias* to be covered by the prompt,
# never the other way around.
# ---------------------------------------------------------------------------

# Tokens that appear across many procedures, plus conversational filler. An
# alias match carried entirely by these is not evidence of anything: "repair",
# "fracture", and "help me prepare for a ..." identify no procedure.
_GENERIC_TOKENS = {
    "a", "an", "and", "approach", "arthroplasty", "arthroscopy", "case", "closed",
    "correction", "distal", "do", "does", "fixation", "for", "fracture", "fractures",
    "fx", "have", "help", "how", "i", "in", "is", "know", "left", "lower", "me",
    "my", "need", "of", "on", "open", "orif", "prep", "prepare", "primary",
    "procedure", "proximal", "release", "repair", "replacement", "reconstruction",
    "revision", "right", "scope", "should", "surgery", "tendon", "the", "to",
    "tomorrow", "upper", "what", "with", "yo",
    "nailing", "pinning", "plating", "external_fixation",
}

# Token-level typo tolerance ("carpel"/"carpal", "cubical"/"cubital"). Short
# tokens and tokens that disagree on their first two characters are excluded —
# that is what keeps "biceps"/"radius" and "medial"/"lateral" apart.
_TOKEN_FUZZY_MIN = 82.0
_TOKEN_FUZZY_MIN_LEN = 5

# Surgical-approach and laterality words. These are shared across many
# operations ("volar Henry" fixes both a radial shaft and a distal radius
# fracture), so they identify an *approach*, never a *procedure*. They must not
# be the sole evidence that anchors a GPT classifier answer, or a Galeazzi case
# gets served a certified Distal Radius packet on the strength of "volar" alone.
_APPROACH_TOKENS = {
    "anterior", "anterolateral", "anteromedial", "posterior", "posterolateral",
    "posteromedial", "lateral", "medial", "volar", "dorsal", "direct", "open",
    "endoscopic", "percutaneous", "arthroscopic", "mini", "extensile", "limited",
    # Eponymous approaches (not procedures).
    "henry", "thompson", "kocher", "kaplan", "bruner", "hardinge", "moore",
    "southern", "smith", "petersen", "watson", "jones", "langenbeck",
    "ilioinguinal", "stoppa", "kocherlangenbeck",
}

# An alias only fires when nearly all of its tokens are present in the prompt.
_ALIAS_COVERAGE_MIN = 0.8

# Two different procedures scoring within this margin means the prompt did not
# actually disambiguate them; ask instead of guessing.
_AMBIGUITY_MARGIN = 2.0

# Body regions that legitimately share procedures. A registry entry's region is
# compatible with a prompt that names its own region or one of these neighbours
# ("intertrochanteric" is a hip word on a femur-region entry; a forearm-level
# tendon transfer is still a hand-surgery tendon transfer).
_REGION_NEIGHBOURS: Dict[str, set] = {
    "shoulder": {"humerus"},
    "humerus": {"shoulder", "elbow"},
    "elbow": {"humerus", "forearm"},
    "forearm": {"elbow", "wrist", "hand"},
    "wrist": {"forearm", "hand"},
    "hand": {"wrist", "forearm"},
    "pelvis": {"hip"},
    "hip": {"pelvis", "femur"},
    "femur": {"hip", "knee"},
    "knee": {"femur", "leg"},
    "leg": {"knee", "ankle"},
    "ankle": {"leg", "foot"},
    "foot": {"ankle"},
    "spine": set(),
}


def prompt_regions(prompt: str) -> List[str]:
    """Body regions the prompt names, via the shared CasePrep region patterns."""
    try:
        from caseprep.services.prompt_understanding import infer_regions
    except Exception:  # pragma: no cover - resolver must work standalone
        return []
    return infer_regions(prompt)


def region_conflict(slug: str, prompt: str) -> bool:
    """True when the prompt names body regions and none fits the procedure's region.

    Aliases such as "tendon transfer", "hemiarthroplasty" and "fasciotomy" carry
    no anatomy of their own, so they matched "peroneal tendon transfer at the 5th
    metatarsal" (hand packet), "shoulder hemiarthroplasty" (hip packet) and
    "forearm fasciotomy" (leg packet). A prompt that names no region gives no
    evidence either way and is never a conflict.
    """
    definition = SLUG_TO_DEF.get(slug)
    region = (definition.body_region if definition else "") or ""
    if region not in _REGION_NEIGHBOURS:
        return False
    named = set(prompt_regions(prompt))
    if not named:
        return False
    return not (named & ({region} | _REGION_NEIGHBOURS[region]))


def _tokens(text: str) -> List[str]:
    return [token for token in _normalize(text).split() if token]


def _specific(tokens: Iterable[str]) -> List[str]:
    return [token for token in tokens if token not in _GENERIC_TOKENS]


def _token_matches(alias_token: str, prompt_tokens: Sequence[str]) -> bool:
    if alias_token in prompt_tokens:
        return True
    if len(alias_token) < _TOKEN_FUZZY_MIN_LEN or fuzz is None:
        return False
    return any(
        len(candidate) >= _TOKEN_FUZZY_MIN_LEN
        and candidate[:2] == alias_token[:2]
        and fuzz.ratio(alias_token, candidate) >= _TOKEN_FUZZY_MIN
        for candidate in prompt_tokens
    )


def _phrase_in(alias: str, norm_prompt: str) -> bool:
    """Whole-word phrase containment: 'tha' must not match 'that'."""
    alias_tokens = _tokens(alias)
    if not alias_tokens:
        return False
    pattern = r"\b" + r"\s+".join(re.escape(token) for token in alias_tokens) + r"\b"
    return re.search(pattern, norm_prompt) is not None


def _alias_coverage(alias_tokens: Sequence[str], prompt_tokens: Sequence[str]) -> float:
    if not alias_tokens:
        return 0.0
    matched = sum(1 for token in alias_tokens if _token_matches(token, prompt_tokens))
    return matched / len(alias_tokens)


def _score_alias(alias: str, norm_prompt: str, prompt_tokens: Sequence[str]) -> float:
    """Return 0.0 when the alias is not evidenced by the prompt.

    A match requires (a) most alias tokens present, and (b) *every* specific
    alias token present. (b) is what separates "distal radius fracture" from
    "distal biceps repair": they share only generic vocabulary, and the one
    token that names the anatomy is absent.
    """
    alias_tokens = _tokens(alias)
    if not alias_tokens:
        return 0.0
    specific_tokens = _specific(alias_tokens)
    if not specific_tokens:
        # A purely generic alias ("repair", "help me prepare for a ...") can
        # never identify a procedure on its own.
        return 0.0
    if not all(_token_matches(token, prompt_tokens) for token in specific_tokens):
        return 0.0
    coverage = _alias_coverage(alias_tokens, prompt_tokens)
    if coverage < _ALIAS_COVERAGE_MIN:
        return 0.0

    # Specificity, not raw string length, ranks candidates: "trimalleolar
    # ankle" must outrank the broader "ankle fracture orif", and "revision
    # total hip" must outrank "total hip".
    score = 15.0 * len(specific_tokens) + 5.0 * len(alias_tokens) + coverage * 5.0
    if _phrase_in(alias, norm_prompt):
        score += 15.0  # contiguous phrase beats scattered tokens
    if any(token in {"anterior", "posterior", "lateral", "direct"} for token in alias_tokens):
        score += 5.0
    return score


def _rank_candidates(norm_prompt: str) -> List[Tuple[float, str, str]]:
    """(score, slug, alias) for every alias the prompt supports, best first."""
    prompt_tokens = _tokens(norm_prompt)
    best_by_slug: Dict[str, Tuple[float, str]] = {}
    for definition in REGISTRY:
        for alias in [definition.display_name, *definition.aliases]:
            score = _score_alias(alias, norm_prompt, prompt_tokens)
            if score <= 0.0:
                continue
            current = best_by_slug.get(definition.slug)
            if current is None or score > current[0]:
                best_by_slug[definition.slug] = (score, alias)
    ranked = [(score, slug, alias) for slug, (score, alias) in best_by_slug.items()]
    ranked.sort(key=lambda row: (-row[0], row[1]))
    return ranked


def _partial_candidates(
    norm_prompt: str, limit: int = 4, original: str = ""
) -> List[Tuple[float, str, str]]:
    """Loose "did you mean" candidates for prompts that resolved to nothing.

    Ranked on shared *specific* tokens only, so an unrelated prompt yields no
    suggestions at all rather than a list of the most popular procedures.
    """
    prompt_tokens = set(_specific(_tokens(norm_prompt)))
    if not prompt_tokens:
        return []
    scored: Dict[str, Tuple[float, str]] = {}
    for definition in REGISTRY:
        if original and region_conflict(definition.slug, original):
            continue
        for alias in [definition.display_name, *definition.aliases]:
            alias_tokens = set(_specific(_tokens(alias)))
            shared = len(alias_tokens & prompt_tokens)
            if not shared:
                continue
            score = 10.0 * shared / max(1, len(alias_tokens))
            current = scored.get(definition.slug)
            if current is None or score > current[0]:
                scored[definition.slug] = (score, alias)
    ranked = [(score, slug, alias) for slug, (score, alias) in scored.items()]
    ranked.sort(key=lambda row: (-row[0], row[1]))
    return ranked[:limit]


def _gpt_answer_is_anchored(slug: str, norm_prompt: str) -> bool:
    """Reject classifier answers with no lexical footing in the prompt.

    The model is prompted to return "none", but when it does guess a neighbour
    ("elbow arthroscopy" for a distal biceps repair, "distal radius ORIF" for a
    Galeazzi) the guess shares only generic or approach vocabulary with what the
    user typed. The anchor must be a *procedure-identifying* word — an anatomy
    noun or the procedure's own name — so approach adjectives ("volar", "henry")
    and generic words are excluded from both sides. Region words still count, so
    "72 yo hip fracture in the OR tomorrow" can reach a hip procedure.
    """
    definition = SLUG_TO_DEF.get(slug)
    if definition is None:
        return False
    prompt_tokens = set(_specific(_tokens(norm_prompt))) - _APPROACH_TOKENS
    if not prompt_tokens:
        return False
    anchors = set(_specific(_tokens(definition.display_name)))
    for alias in definition.aliases:
        anchors |= set(_specific(_tokens(alias)))
    anchors |= set(_specific(_tokens(definition.body_region.replace("_", " "))))
    anchors -= _APPROACH_TOKENS
    return bool(anchors & prompt_tokens)


def _suggestions_for(ranked: Sequence[Tuple[float, str, str]], limit: int = 4) -> List[Dict[str, Any]]:
    return [
        {
            "slug": slug,
            "name": _get_display_for_slug(slug),
            "display_name": _get_display_for_slug(slug),
            "entity_kind": "procedure",
            "confidence": round(min(0.95, score / 60.0), 2),
        }
        for score, slug, _alias in ranked[:limit]
    ]


_QUIET: ContextVar[bool] = ContextVar("resolver_quiet", default=False)


def _log(*parts: Any) -> None:
    if not _QUIET.get():  # reading one clause of a prompt is not a resolution
        print(*parts)


def _result(
    original: str,
    slug: Optional[str],
    method: str,
    score: float,
    confidence: float,
    *,
    suggested: Optional[List[Dict[str, Any]]] = None,
    requires_clarification: bool = False,
    clarification_reason: Optional[str] = None,
    matched_alias: Optional[str] = None,
) -> Dict[str, Any]:
    _log("MATCH METHOD:", method)
    _log("MATCH SCORE:", score)
    _log("CANONICAL PROCEDURE:", slug or "unknown")
    return {
        "raw_query": original,
        "procedure_slug": slug,
        "canonical_display_name": _get_display_for_slug(slug),
        "entity_kind": "procedure" if slug else None,
        "requested_approach": None,
        "match_method": method,
        "match_score": score,
        "confidence": confidence,
        "matched_alias": matched_alias,
        "suggested_matches": suggested or [],
        "requires_clarification": requires_clarification,
        "clarification_reason": clarification_reason,
    }


# "Open carpal tunnel release, prior endoscopic" names both techniques, but only one is
# the operation being done. The resolver, approach selection and brief all use this.
_CTR_WORDS = {"open": r"(?:mini )?open|octr", "endoscopic": r"endoscopic(?:ally)?|ectr"}
_CTR_FILLER = r"(?: (?:a|an|the|to|for|left|right|prior|previous|failed|attempted|amenable|candidate|carpal|tunnel|release))*"
# "endoscopic release, open palm wound": that "open" is the injury.
_CTR_INJURY = r"(?! (?:(?!carpal|release|ctr)\w+ ){0,3}(?:fracture|fx|wound|injury)\b)"


def _ctr_mentions(text: str, technique: str) -> List[Any]:
    return list(re.finditer(rf"\b(?:{_CTR_WORDS[technique]})\b{_CTR_INJURY}", text))


def _ctr_ruled_out(text: str, mention: Any) -> bool:
    """This mention is an earlier operation, or one that is not being done."""
    before, after = text[:mention.start()].rstrip(), text[mention.end():]
    return bool(
        re.search(rf"\b(?:prior|previous|previously|after|failed|status post|s p|history of|not|no|without|instead of|rather than){_CTR_FILLER}$", before)
        or re.match(r"(?: (?:carpal|tunnel|release|was))* (?:done|failed|performed|previously|in \d{4}|\d+ (?:weeks?|months?|years?) ago)\b", after))


def carpal_tunnel_technique(prompt: str) -> Tuple[Optional[str], str]:
    """(technique, prompt without the other technique's words) when both are named.

    The technique is None, and the prompt unchanged, when only one or neither is named,
    or when the wording does not say which is being done.
    """
    text = " ".join(re.sub(r"[^a-z0-9]+", " ", (prompt or "").lower()).split())
    if not all(re.search(rf"\b(?:{words})\b", text) for words in _CTR_WORDS.values()):
        return None, prompt
    technique = None
    tapped = re.search(r" using the (open|endoscopic) carpal tunnel (?:release|approach)$", text)
    converted = re.search(r"\b(possible |may |might )?(?:convert(?:ed)?|conversion) to (?:an? )?(open|octr|endoscopic|ectr)\b(.*)", text)
    if tapped:
        technique = tapped.group(1)
    elif converted:
        target = "open" if converted.group(2) in ("open", "octr") else "endoscopic"
        planned = not (converted.group(1) or re.search(r"\b(?:if|prn|as needed|possible)\b", converted.group(3)))
        technique = target if planned else ("endoscopic" if target == "open" else "open")
    else:
        current = [t for t in _CTR_WORDS if any(not _ctr_ruled_out(text, m) for m in _ctr_mentions(text, t))]
        technique = current[0] if len(current) == 1 else None
    if technique is None:
        return None, prompt
    other = _CTR_WORDS["endoscopic" if technique == "open" else "open"].replace("(?:mini )?", "(?:mini[ -])?")
    return technique, re.sub(rf"\b(?:(?:not|no|without)\s+)?(?:{other})\b", " ", prompt, flags=re.I)


def _resolve_carpal_tunnel(original: str, norm: str) -> Dict[str, Any]:
    technique, _ = carpal_tunnel_technique(original)
    both_named = all(re.search(rf"\b(?:{words})\b", norm) for words in _CTR_WORDS.values())
    requested_approach = None
    entity_kind = "procedure"
    requires_clarification = True
    clarification_reason = (
        "Choose open or endoscopic carpal tunnel release so approach-specific "
        "preparation can be shown safely."
    )
    if both_named and technique is None:
        pass  # "open vs endoscopic": ask
    elif technique == "endoscopic" or (technique is None and ("endoscopic" in norm or re.search(r"\bectr\b", norm))):
        requested_approach = "endoscopic"
        entity_kind = "approach"
        requires_clarification = False
        clarification_reason = None
    elif technique == "open" or re.search(r"\b(open|mini open|octr)\b", norm):
        requested_approach = "open"
        entity_kind = "approach"
        requires_clarification = False
        clarification_reason = None

    return {
        "raw_query": original,
        "procedure_slug": "carpal_tunnel_release",
        "canonical_display_name": "Carpal Tunnel Release",
        "entity_kind": entity_kind,
        "requested_approach": requested_approach,
        "match_method": "alias" if norm in {"ctr", "carpal tunnel release"} else "contains",
        "match_score": 100.0 if norm in {"ctr", "carpal tunnel release"} else 95.0,
        "confidence": 1.0 if norm in {"ctr", "carpal tunnel release"} else 0.95,
        "suggested_matches": [
            {
                "slug": "carpal_tunnel_release",
                "name": "Open Carpal Tunnel Release",
                "entity_kind": "approach",
                "approach": "open",
                "confidence": 1.0,
            },
            {
                "slug": "carpal_tunnel_release",
                "name": "Endoscopic Carpal Tunnel Release",
                "entity_kind": "approach",
                "approach": "endoscopic",
                "confidence": 1.0,
            },
        ] if requires_clarification else [],
        "requires_clarification": requires_clarification,
        "clarification_reason": clarification_reason,
    }


# A clarification option for a procedure sends back the typed text plus this clause, so
# age, side and technique survive the tap. Same shape as the clients' "; planned approach: ".
_PROCEDURE_CHOICE = re.compile(r";\s*planned procedure:\s*", re.I)


def with_procedure_choice(prompt: str, name: str) -> str:
    """The typed prompt plus the procedure picked from a clarification option."""
    typed, _slug = split_procedure_choice(prompt)
    return f"{typed}; planned procedure: {name}" if typed else name


def split_procedure_choice(prompt: str) -> Tuple[str, Optional[str]]:
    """(typed text, slug picked from a clarification option or None).

    Only a registry display name counts as a choice; anything after it (a later
    "using the <approach>") stays part of the text.
    """
    text = (prompt or "").strip()
    marks = list(_PROCEDURE_CHOICE.finditer(text))
    if not marks:
        return text, None
    before, after = text[:marks[-1].start()], text[marks[-1].end():]
    for definition in sorted(REGISTRY, key=lambda d: -len(d.display_name)):
        if re.match(re.escape(definition.display_name) + r"(?!\w)", after, re.I):
            return (before + after[len(definition.display_name):]).strip(), definition.slug
    return text, None


# Total hip approaches we have no brief for. "tha" is an alias of the posterior packet, so
# these used to be served posterior prep as if it fit. "able" is also an ordinary word:
# it counts only next to a hip or approach word, or in capitals, and never as "able to".
_NEGATED = r"(?<!\bnon )(?<!\bnot )(?<!\bno )(?<!\bwithout )"
_HIP_WORD = r"(?:tha|total hip|hip replacement|hip arthroplasty)"
_UNSUPPORTED_HIP_APPROACHES = (
    ("Watson-Jones", re.compile(_NEGATED + r"\bwatson jones\b")),
    ("anterolateral", re.compile(_NEGATED + r"\bantero ?lateral\b")),
    ("ABLE", re.compile(
        rf"{_NEGATED}\bable(?= (?:approach|technique|{_HIP_WORD})\b)"
        rf"|(?:\b(?:{_HIP_WORD}|via|using|through|with|by) )able\b(?! (?:to|bodied)\b)")),
)
_ABLE_CAPITALS = re.compile(r"\bABLE\b(?!\s+(?i:to|bodied)\b)")
_NAMED_HIP_APPROACH = re.compile(
    _NEGATED + r"\b(?:posterior|posterolateral|moore|southern|direct anterior|da|smith peters[eo]n|hueter"
    r"|hardinge|direct lateral|lateral)\b(?! (?:decubitus|position\w*|wall|column|precautions)\b)")
_THA_SLUGS = {"tha_posterior", "tha_anterior", "tha_lateral"}


def _unsupported_hip_approach(original: str) -> Optional[str]:
    """The total hip approach the prompt names that has no brief, unless it also names one that does."""
    text = _normalize(original)
    named, rest = None, text
    for label, pattern in _UNSUPPORTED_HIP_APPROACHES:
        if pattern.search(text):
            named = named or label
        rest = pattern.sub(" ", rest)
    if named is None and original != original.upper():
        shouted = _ABLE_CAPITALS.search(original)
        if shouted and not re.search(
                r"\b(?:non|not|no|without)[\s-]+$", original[:shouted.start()], re.I):
            named = "ABLE"
    return None if named is None or _NAMED_HIP_APPROACH.search(rest) else named


def _ask_hip_approach(original: str, result: Dict[str, Any]) -> Dict[str, Any]:
    """Ask instead of serving a total hip brief for an approach we have no brief for."""
    offered = {result.get("procedure_slug")} if result.get("procedure_slug") else {
        m.get("slug") for m in result.get("suggested_matches") or []}
    if not offered & _THA_SLUGS or not offered <= _THA_SLUGS:
        return result
    named = _unsupported_hip_approach(original)
    if named is None:
        return result
    return _result(
        original, None, "unsupported_approach", 0.0, 0.0,
        suggested=_suggestions_for([(60.0, "tha_posterior", ""), (60.0, "tha_anterior", "")]),
        requires_clarification=True,
        clarification_reason=(
            f"There is no brief for the {named} approach to total hip arthroplasty. "
            "Which brief do you want instead: posterior or direct anterior?"
        ),
    )


# "Total knee revision", "redo THA", "failed left TKA": the replacement itself is being
# revised. "TKA after failed HTO" and "THA failed injections" are still primary cases, so
# the word has to belong to the replacement, not just appear in the prompt.
_REPLACEMENT = {
    "revision_tka": r"(?:tka|tkr|total knee(?: arthroplasty| replacement)?|knee (?:arthroplasty|replacement))",
    "revision_tha": r"(?:tha|thr|total hip(?: arthroplasty| replacement)?|hip (?:arthroplasty|replacement))",
}
_REVISED = r"(?:revisions?|revised?|redo|failed|failing)"
_REPLACEMENT_DETAIL = (
    r"(?:(?:of|a|an|the|his|her|left|right|l|r|lt|rt|bilateral|prior|previous|old|primary|painful|loose|stiff|unstable"
    r"|infected|aseptic|cemented|uncemented|cementless|direct|anterior|posterior|lateral|anterolateral|posterolateral) )*"
)
# After the replacement, "revision" may start another operation ("TKA, revision ACL years ago").
_OTHER_OPERATION = r"(?:acl|pcl|mcl|meniscus|orif|fixation|hto|osteotomy|uka|uni|hemi|scope|instruments?|implants? available)"
# After it, "failed" usually introduces nonoperative care, so only these may follow.
_FAILED_AFTER = (r"(?:failed|failing)(?: (?:due|from|because|secondary|with|using|loose|loosening|aseptic|cup|stem|liner|poly"
                 r"|components?|implants?)\b|$)")


# Wording that only fits an implant already in place: "THA loose stem", "TKA poly exchange".
# Like "revision", it has to belong to the replacement ("THA loose bodies", "TKA for loose UKA").
_PART = r"(?:stem|cup|shell|liner|head|tray|baseplate|poly|polyethylene|bearing|components?|implants?)"
_PARTS = rf"(?:(?:and|femoral|tibial|acetabular|modular|{_PART}) )*"
_AT_FAULT = {
    "any": rf"(?:loose(?: (?:femoral|tibial|acetabular))?(?: {_PART}\b|$)|loosening|osteolysis|trunnionosis|subsidence|malposition\w*"
           rf"|(?:poly|polyethylene) wear|(?:broken|fractured) {_PART}|(?:implant|component) failure"
           r"|(?:recurrent )?instability(?! (?:risk|precautions|prevention))|unstable(?! (?:knee|hip|gait|patella|spine))"
           r"|recurrent dislocations?|dislocating)",
    "revision_tha": r"(?!)",
    "revision_tka": r"(?:reimplant\w*|dair)",  # the revision hip brief has no infection version
}


def _implant_problem(text: str, target: str, joint: str) -> bool:
    fault = rf"(?:{_AT_FAULT['any']}|{_AT_FAULT[target]})"
    before = (rf"(?:loose|loosened|broken|unstable|dislocating|aseptic loosening|loosening|osteolysis|(?:recurrent )?instability"
              rf"|recurrent dislocations?|exchange) (?:of |in )?{_PARTS}{_REPLACEMENT_DETAIL}{joint}")
    exchange = rf"{_PART} (?:exchange|swap)"
    several = len(re.findall(rf"\b{joint}\b", text)) > 1
    if several and re.search(r"\bleft\b", text) and re.search(r"\bright\b", text):
        return False  # "right TKA, left TKA loose": which side is today's case is unclear
    if re.search(r"\b(?:metasta\w*|tumou?r|imn|nail|patell\w* (?:instability|dislocation)|instability of (?:the )?patella)\b", text):
        return False  # the osteolysis, hardware or instability is not the replacement's
    patterns = [rf"\b{before}\b", rf"\b{joint} {_REPLACEMENT_DETAIL}{_PARTS}(?:is )?{fault}(?!\w)", rf"\b{exchange}\b"]
    if target == "revision_tka":
        patterns.append(rf"\b{_AT_FAULT[target]}\b")
    for match in (m for pattern in patterns for m in re.finditer(pattern, text)):
        lead = text[:match.start()].rstrip()
        if re.match(r" ?(?:risk|options?|prevention|avoidance|precautions|prophylaxis|mcl|lcl|acl|pcl|ligaments?)\b", text[match.end():]):
            continue
        if re.search(r"\b(?:not|no|non|without|contralateral|other side)(?: (?:a|an|any|prior|previous|left|right))*$", lead):
            continue
        if several and re.search(r"\b(?:prior|previous|history of|hx of|s p|status post)(?: (?:left|right))*$", lead):
            continue
        return True
    return False


# A bare "hemi" means the hip here, unless it is being turned into a reverse shoulder.
_TO_REVERSE = r"(?:to|into) (?:an? )?(?:reverse|rsa|rtsa)\b"


def _shoulder_hemi(original: str, result: Dict[str, Any]) -> Dict[str, Any]:
    text = " ".join(re.sub(r"[^a-z0-9]+", " ", original.lower()).split())
    if result.get("procedure_slug") not in (None, "hip_hemiarthroplasty", "proximal_humerus_fracture_orif") or not re.search(r"\bhemi(?:arthroplasty)?\b", text):
        return result
    if re.search(r"\b(?:hip|femoral|femur|trochanter\w*|acetabul\w*|bipolar|obliquity)\b", text):
        return result
    if re.search(rf"\b{_TO_REVERSE}", text) or (re.search(r"\bglenoid\b", text) and re.search(r"\b(?:reverse|rsa|rtsa)\b", text)):
        return _result(original, "reverse_shoulder_arthroplasty", "modifier_alias", 100.0, 1.0,
                       matched_alias="hemiarthroplasty to reverse")
    return result


_CUFF = r"(?:rotator cuff|cuff|rcr)"
_REVERSE = (r"(?:rsa|rtsa|reverse (?:total )?shoulder(?: (?:arthroplasty|replacement))?|reverse (?:tsa|arthroplasty)"
            r"|reverse(?= (?:for|after|due|given|because|with|in|left|right)\b|$))")
_TOTAL = (r"(?<!reverse )(?:a?tsa|(?:anatomic )?total shoulder(?: (?:arthroplasty|replacement))?"
          r"|shoulder (?:arthroplasty|replacement))")


def _not_planned(operation: str) -> Any:
    """The replacement is an alternative, a fallback, the past or the other side."""
    return re.compile(
        rf"\b(?:vs|versus|or|possible|possibly|avoid|not|no|without|prior|previous|history of|hx of|s p|status post|after|contralateral"
        rf"|instead of|rather than|before|delay|backup|candidate for|too young for|consider)"
        rf"(?: (?:a|an|the|left|right|contralateral|needing|prior))* {operation}\b"
        rf"|\b{operation} (?:vs|versus|or|backup|back up|if|\d{{4}}|instead|available|on standby)\b")


_REVERSE_NOT_PLANNED, _TOTAL_NOT_PLANNED = _not_planned(_REVERSE), _not_planned(_TOTAL)


def _reverse_for_cuff(original: str, result: Dict[str, Any]) -> Dict[str, Any]:
    """"RSA for failed cuff repair": the cuff is the reason, the reverse is the operation."""
    text = " ".join(re.sub(r"[^a-z0-9]+", " ", original.lower()).split())
    undecided = result.get("procedure_slug") in (None, "rotator_cuff_repair")
    if not undecided or not re.search(rf"\b{_CUFF}\b", text) or _REVERSE_NOT_PLANNED.search(text):
        return result
    leads = rf"^(?:(?:\d+\w*|\w+ yo|left|right|l|r|primary|planned) )*{_REVERSE}\b"
    replaces = rf"\b(?:to|for) (?:an? )?{_REVERSE}\b"
    reason = rf"\b(?:failed|irreparable|massive|deficient|arthropathy|insufficiency)\b.*\b{_REVERSE}\b|\b{_REVERSE}\b.*\b(?:deficient|arthropathy)\b"
    if re.search(rf"{leads}|{replaces}|{reason}", text):
        return _result(original, "reverse_shoulder_arthroplasty", "modifier_alias", 100.0, 1.0,
                       matched_alias="reverse for a cuff problem")
    return result


def _total_with_cuff_history(original: str, result: Dict[str, Any]) -> Dict[str, Any]:
    """"TSA for OA, prior rotator cuff repair": the cuff repair is history, not the case."""
    text = " ".join(re.sub(r"[^a-z0-9]+", " ", original.lower()).split())
    undecided = result.get("procedure_slug") in (None, "rotator_cuff_repair")
    if not undecided or not re.search(rf"\b{_CUFF}\b", text) or _TOTAL_NOT_PLANNED.search(text):
        return result
    # An anatomic replacement needs a working cuff, so these may mean a reverse. A named
    # reverse was handled before this; what is left of it is undecided.
    if re.search(r"\b(?:deficient|insufficiency|arthropathy|irreparable|massive|reverse|rsa|rtsa)\b", text):
        return result
    leads = rf"^(?:(?:\d+\w*|\w+ yo|left|right|l|r|primary|planned|revision|failed) )*{_TOTAL}\b"
    history = rf"\b(?:prior|previous|old|history of|hx of|s p|status post)(?: (?:left|right|failed))* {_CUFF}\b.*\b{_TOTAL}\b"
    if re.search(rf"{leads}|{history}", text) or re.search(rf"\b{_TOTAL}\b.*\b(?:prior|previous|after) {_CUFF}\b", text):
        return _result(original, "total_shoulder_arthroplasty", "modifier_alias", 100.0, 1.0,
                       matched_alias="total shoulder with cuff history")
    return result


def _revision_arthroplasty(original: str, result: Dict[str, Any]) -> Dict[str, Any]:
    """Send a revision, redo or failed THA/TKA to the revision brief instead of the primary one."""
    slug = result.get("procedure_slug")
    target = "revision_tka" if slug == "tka" else "revision_tha" if slug in _THA_SLUGS else None
    if target is None or target not in SLUG_TO_DEF:
        return result
    text = " ".join(re.sub(r"[^a-z0-9]+", " ", original.lower()).split()).replace("re do ", "redo ")
    if re.search(r"\b(?:hip|tha|thr)\b", text) and re.search(r"\b(?:knee|tka|tkr)\b", text):
        return result  # both joints: the word may belong to either
    joint = _REPLACEMENT[target]
    several = len(re.findall(rf"\b{joint}\b", text)) > 1
    for match in re.finditer(
            rf"\b(?:{_REVISED} {_REPLACEMENT_DETAIL}{joint}"
            rf"|{joint} (?:(?:direct|anterior|posterior|lateral|approach) )*{_PARTS}"
            rf"(?:(?:revisions?|revised|redo)(?! {_OTHER_OPERATION})|{_FAILED_AFTER}))\b", text):
        before = text[:match.start()].rstrip()
        within = match.group(0)
        if re.search(r"\b(?:not|no|non|never|without|possible|contralateral|other side)(?: (?:a|an|any|prior|previous|left|right))*$", before):
            continue
        # "left TKA, prior right revision TKA": the earlier one is history.
        if several and re.search(r"\b(?:prior|previous|history of|hx of|s p|status post)(?: (?:left|right))*$", before):
            continue
        return _result(original, target, "modifier_alias", 100.0, 1.0, matched_alias=within)
    infected_hip = target == "revision_tha" and re.search(
        r"\b(?:infect\w*|pji|septic|spacer|explant\w*|reimplant\w*)\b", text)
    if not infected_hip and _implant_problem(text, target, joint):
        return _result(original, target, "modifier_alias", 100.0, 1.0, matched_alias="implant problem")
    return result


# A tapped approach arrives as "<prompt> using the <approach name>".
_TAPPED_APPROACH = re.compile(r"^(?P<typed>.+\S)\s+using the\s+(?P<approach>.+)$", re.I | re.S)
_OPERATION_WORD = re.compile(
    r"\b(?:orif|crpp|arthroplasty|replacement|hemi\w*|tha|tka|tsa|rsa|rtsa|uka|revision|release|repair|reconstruction"
    r"|fusion|arthrodesis|pinning|fixation|scope)\b", re.I)
# Tapping a nail entry on a shaft fracture does choose another brief.
_NAILED_INSTEAD = {("femoral_shaft_fracture_orif", "femoral_shaft_im_nail"), ("humeral_shaft_fracture_orif", "humerus_im_nail"),
                   ("tibial_shaft_fracture_orif", "tibial_shaft_im_nail")}


def opens_nailing_brief(slug: Optional[str], approach_name: str) -> bool:
    return any(slug == typed for typed, _nail in _NAILED_INSTEAD) and bool(re.search(r"\bnail", approach_name, re.I))


_NO_LLM = object()  # resolve by the rules only


def _typed_operation(original: str, openai_client: Optional[Any]) -> Tuple[bool, Optional[Dict[str, Any]]]:
    """(an approach was tapped, the certain result of the text before it or None)."""
    match = _TAPPED_APPROACH.match(original)
    if not match or _OPERATION_WORD.search(match["approach"]):
        return False, None
    typed = resolve_procedure(match["typed"], openai_client)
    if not typed.get("procedure_slug") or typed.get("requires_clarification"):
        return True, None
    # "ankle ORIF not trimalleolar" matched the operation it rules out.
    names = set(_normalize(f"{typed.get('matched_alias') or ''} {_get_display_for_slug(typed['procedure_slug'])}").split())
    if any(m[1] in names for m in re.finditer(r"\b(?:not|non|without) (?:an? )?(\w+)", _normalize(match["typed"]))):
        return True, None
    return True, typed


# One prompt often names two operations: "TKA, prior ACL reconstruction". Only one is the
# case. A background clause runs from its marker to the next break.
_BREAK = r"(?=\s*(?:[,;.()]|\bnow\b|\bhere for\b|\bpresent\w* for\b|\bto\b|\bwith\b|\bplan\w*\b|\bneeds?\b|\busing the\b|$))"
_BACKGROUND = re.compile(
    r"\b(?:(?:for|after|following|with|and)\s+(?:an?\s+)?)?(?:prior|previous(?:ly)?|(?:history|hx)(?: of)?|h/o|s/p|sp|status[ -]post|remote|old|p(?:ast )?s(?:urgical )?(?:hx|h|history)|without|no plans? for|underwent"
    r"|contralateral|not|avoid(?:ing)?|instead of|rather than|(?:not )?a? ?candidate for|too young for|failed|after|following)\b"
    rf"\s+(?P<named>\S.*?){_BREAK}", re.I | re.S)
_PAST_CLAUSE = re.compile(
    r"(?:^|(?<=[,;.(]))\s*(?P<named>[^,;.()]*\b(?:(?:19|20)\d\d|last (?:year|month|week)|next (?:year|month|week)|(?:years?|yrs?|months?|mos?|weeks?|wks?) ago|contralateral|other side)\b[^,;.()]*)", re.I)
_VERSUS = re.compile(r"\s+(?:vs\.?|versus)\s+", re.I)


def _rules_only(text: str) -> Optional[str]:
    quiet = _QUIET.set(True)
    try:
        result = _resolve_with_context(text, _NO_LLM) if text.strip() else {}
    finally:
        _QUIET.reset(quiet)
    return None if result.get("requires_clarification") else result.get("procedure_slug")


_OPERATION = re.compile(_OPERATION_WORD.pattern + r"|\b(?:im nail|nailing|acdf|bunionectomy|osteotomy|arthroscopy|rcr|acl ?r)\b", re.I)


def _first_listed(original: str, result: Dict[str, Any]) -> Dict[str, Any]:
    """No marker word: of two operations listed in separate clauses, the first is the case.
    A diagnosis is not one ("proximal humerus fracture, RSA")."""
    clauses = [c for c in re.split(r"[,;.]|\((?=[^)]*\)\W*$)|\b(?:for|due to|secondary to)\b", _TAPPED_APPROACH.sub(r"\g<typed>", original)) if c.strip()]
    if len(clauses) < 2:
        return result
    slugs = [_rules_only(c) if _OPERATION.search(c) else None for c in clauses]
    listed = [slug for slug in slugs if slug]
    if len(set(listed)) == 1 and result.get("procedure_slug") and result.get("procedure_slug") not in listed:
        # "proximal humerus fracture, RSA": the diagnosis matched, the operation is named.
        diagnoses = {_rules_only(c) for c in clauses if not _OPERATION.search(c)}
        if result["procedure_slug"] in diagnoses and not region_conflict(listed[0], original):
            return _result(original, listed[0], "planned_operation", 95.0, 0.9, matched_alias="operation listed")
        return result
    if len(set(listed)) < 2 or listed[0] == result.get("procedure_slug"):
        return result
    if result.get("procedure_slug") not in listed and not result.get("requires_clarification"):
        return result
    return _result(original, listed[0], "planned_operation", 95.0, 0.9, matched_alias="first operation listed")


def _planned_operation(original: str, result: Dict[str, Any]) -> Dict[str, Any]:
    """Drops operations named as past, ruled out or failed; asks when two are compared.

    Acts only when a clause names an operation of its own, the rest of the prompt names a
    different one with certainty, and the result so far is the background one or a question.
    """
    sides = _VERSUS.split(original)
    if len(sides) == 2:
        slugs = [_rules_only(side) for side in sides]
        if all(slugs) and slugs[0] != slugs[1]:
            return _result(original, None, "ambiguous", 0.0, 0.0, requires_clarification=True,
                           suggested=_suggestions_for([(100.0, slug, "") for slug in slugs]),
                           clarification_reason="That could be more than one procedure. Which one are you preparing for?")
    background, planned = set(), original
    for pattern in (_PAST_CLAUSE, _BACKGROUND):
        for match in list(pattern.finditer(planned)):
            named = {_rules_only(match["named"]), _rules_only(match[0])} - {None}
            if named:
                background |= named
                planned = planned.replace(match[0], " ", 1)
    if not background:
        return _first_listed(original, result)
    planned = re.sub(r"^[\s,;.]+|\b(?:now|here for|for|to|after|with)\s*(?=[,;.]|$)|^\s*(?:now|here for|to|for)\b", " ", planned).strip(" ,;.")
    slug = _rules_only(planned)
    if not slug or slug == result.get("procedure_slug"):
        return result
    if result.get("procedure_slug") not in background and not result.get("requires_clarification"):
        return result
    return _result(original, slug, "planned_operation", 100.0, 1.0, matched_alias=planned)


@lru_cache(maxsize=512)
def without_other_joints(prompt: str, slug: str) -> str:
    """The prompt minus background operations on another joint, for picking a brief version:
    "TKA, prior revision cuff repair" asks for no revision."""
    definition, text = SLUG_TO_DEF.get(slug), prompt or ""
    if not definition:
        return text
    near = {definition.body_region} | _REGION_NEIGHBOURS.get(definition.body_region, set())
    for pattern in (_PAST_CLAUSE, _BACKGROUND):
        for match in list(pattern.finditer(text)):
            if re.search(r"\bhemi(?:arthroplasty)?\b", match["named"], re.I) and not re.search(r"\bhip\b", match["named"], re.I):
                continue  # a bare "hemi" does not say which joint
            other = SLUG_TO_DEF.get(_rules_only(match["named"]) or "")
            if other and other.body_region in _REGION_NEIGHBOURS and other.body_region not in near:
                text = text.replace(match[0], " ", 1)
    return text


def resolve_procedure(prompt: str, openai_client: Optional[Any] = None) -> Dict[str, Any]:
    """
    Multi-stage procedure resolver. Returns canonical slug + metadata.
    Router/playbook downstream MUST use only the returned procedure_slug (never raw prompt).
    """
    original = (prompt or "").strip()
    # A brief picked from the question's options is not asked about again.
    if split_procedure_choice(original)[1]:
        return _resolve_procedure(original, openai_client)
    tapped, typed = _typed_operation(original, openai_client)
    # The classifier already saw the typed text: do not pay for it twice.
    result = _planned_operation(original, _resolve_with_context(original, _NO_LLM if tapped else openai_client))
    if typed and typed["procedure_slug"] not in _THA_SLUGS and typed["procedure_slug"] != result.get("procedure_slug") \
            and (typed["procedure_slug"], result.get("procedure_slug")) not in _NAILED_INSTEAD:
        # "RSA using the Deltopectoral approach to the proximal humerus" is not a fracture case.
        return {**typed, "raw_query": original}
    return result


def _resolve_with_context(original: str, openai_client: Optional[Any]) -> Dict[str, Any]:
    result = _resolve_procedure(original, openai_client)
    return _ask_hip_approach(original, _revision_arthroplasty(
        original, _total_with_cuff_history(original, _reverse_for_cuff(original, _shoulder_hemi(original, result)))))


def _resolve_procedure(original: str, openai_client: Optional[Any]) -> Dict[str, Any]:
    norm = _normalize(original)

    # The resident already picked this procedure: nothing else in the text may override it.
    _typed, chosen = split_procedure_choice(original)
    if chosen == "carpal_tunnel_release":
        return _resolve_carpal_tunnel(original, norm)  # open vs endoscopic still matters
    if chosen:
        return _result(original, chosen, "selected_option", 100.0, 1.0,
                       matched_alias=_get_display_for_slug(chosen))

    # High-risk modifiers and high-frequency resident shorthand are routed
    # before the generic alias scorer. This prevents a broad alias such as
    # "total hip arthroplasty" from beating the explicitly requested approach.
    deterministic_routes = (
        # "Distal femoral shaft" describes the distal third of the shaft; it
        # is not necessarily a distal-femur (supracondylar/articular) fracture.
        # Preserve the explicit shaft noun before the broader distal-femur
        # nailing routes below get a chance to consume the prompt.
        (r"\b(distal femur shaft|distal femoral shaft)\b.*\bnailing\b", "femoral_shaft_fracture_orif"),
        # Forearm/elbow implant shorthand. _normalize maps "plate" ->
        # "plating", so "volar plate ORIF distal radius" used to hit the
        # generic radius/ulna -> both-bone route further down and serve a
        # both-bone forearm packet. An explicit "both bone"/"forearm" keeps
        # both-bone; a named site (distal radius, radial head, shaft, ...)
        # routes to that site's procedure.
        (r"\b(both bone|forearm)\b.*\b(plating|nailing)\b", "both_bone_forearm_fracture_orif"),
        (r"\b(plating|nailing)\b.*\b(both bone|forearm)\b", "both_bone_forearm_fracture_orif"),
        (r"\b(distal radius|distal radial)\b.*\b(plating|nailing|fixation)\b", "distal_radius_fracture_orif"),
        (r"\b(plating|nailing|fixation)\b.*\b(distal radius|distal radial)\b", "distal_radius_fracture_orif"),
        (r"\b(radial head|radial neck)\b.*\b(plating|fixation)\b", "radial_head_fracture_orif"),
        (r"\b(plating|fixation)\b.*\b(radial head|radial neck)\b", "radial_head_fracture_orif"),
        (r"\bolecranon\b.*\b(plating|fixation|tension band)\b", "olecranon_fracture_orif"),
        (r"\b(plating|fixation|tension band)\b.*\bolecranon\b", "olecranon_fracture_orif"),
        (r"\b(distal humerus|distal humeral)\b.*\b(plating|fixation)\b", "distal_humerus_fracture_orif"),
        (r"\b(plating|fixation)\b.*\b(distal humerus|distal humeral)\b", "distal_humerus_fracture_orif"),
        (r"\b(radius|radial) shaft\b.*\b(plating|nailing)\b", "radial_shaft_fracture_orif"),
        (r"\b(plating|nailing)\b.*\b(radius|radial) shaft\b", "radial_shaft_fracture_orif"),
        (r"\b(ulna|ulnar) shaft\b.*\b(plating|nailing)\b", "ulnar_shaft_fracture_orif"),
        (r"\b(plating|nailing)\b.*\b(ulna|ulnar) shaft\b", "ulnar_shaft_fracture_orif"),
        (r"\b(direct anterior|anterior)\b.*\b(total hip|hip arthroplasty|hip replacement|tha)\b", "tha_anterior"),
        (r"\b(total hip|hip arthroplasty|hip replacement|tha)\b.*\b(direct anterior|anterior)\b", "tha_anterior"),
        (r"\b(infected|infection|pji|cement spacer|antibiotic spacer|explant)\b.*\b(tka|total knee|knee arthroplasty)\b", "revision_tka"),
        (r"\b(tka|total knee|knee arthroplasty)\b.*\b(infected|infection|pji|cement spacer|antibiotic spacer|explant)\b", "revision_tka"),
        (r"\bsubtrochanteric\b.*\b(nailing|fracture)\b", "subtrochanteric_femur_fracture_im_nail"),
        (r"\b(proximal femur|proximal femoral|intertrochanteric)\b.*\bnailing\b", "intertrochanteric_hip_fracture_orif"),
        (r"\bnailing\b.*\b(proximal femur|proximal femoral|intertrochanteric)\b", "intertrochanteric_hip_fracture_orif"),
        (r"\b(distal femur|distal femoral)\b.*\bnailing\b", "distal_femur_fracture_orif"),
        (r"\bnailing\b.*\b(distal femur|distal femoral)\b", "distal_femur_fracture_orif"),
        (r"\b(femur|femoral) shaft\b.*\bnailing\b", "femoral_shaft_im_nail"),
        (r"\bnailing\b.*\b(femur|femoral) shaft\b", "femoral_shaft_im_nail"),
        (r"\b(humerus|humeral) shaft\b.*\bnailing\b", "humerus_im_nail"),
        (r"\bnailing\b.*\b(humerus|humeral) shaft\b", "humerus_im_nail"),
        (r"\bclavicle\b.*\bnailing\b", "clavicle_fracture_orif"),
        (r"\bnailing\b.*\bclavicle\b", "clavicle_fracture_orif"),
        (r"^(?!.*\b(?:distal (?:radius|radial|ulna|ulnar)|radial (?:head|neck)|olecranon)\b).*\b(forearm|radius|radial|ulna|ulnar)\b.*\bnailing\b", "both_bone_forearm_fracture_orif"),
        (r"^(?!.*\b(?:distal (?:radius|radial|ulna|ulnar)|radial (?:head|neck)|olecranon)\b).*\bnailing\b.*\b(forearm|radius|radial|ulna|ulnar)\b", "both_bone_forearm_fracture_orif"),
        (r"\b(femoral neck|femur neck)\b.*\b(pinning|percutaneous screws?)\b", "femoral_neck_fracture_orif_young"),
        (r"\b(pinning|percutaneous screws?)\b.*\b(femoral neck|femur neck)\b", "femoral_neck_fracture_orif_young"),
        (r"\b(distal radius|wrist)\b.*\bpinning\b", "distal_radius_fracture_orif"),
        (r"\bpinning\b.*\b(distal radius|wrist)\b", "distal_radius_fracture_orif"),
        (r"\b(metacarpal|boxers?)\b.*\bpinning\b", "metacarpal_fracture_orif"),
        (r"\bpinning\b.*\b(metacarpal|boxers?)\b", "metacarpal_fracture_orif"),
        (r"\b(proximal humerus|proximal humeral)\b.*\bpinning\b", "proximal_humerus_fracture_orif"),
        (r"\bpinning\b.*\b(proximal humerus|proximal humeral)\b", "proximal_humerus_fracture_orif"),
        (r"\b(?:acl|anterior cruciate ligament)\b.*\barthroscopy\b", "acl_reconstruction"),
        (r"\barthroscopy\b.*\b(?:acl|anterior cruciate ligament)\b", "acl_reconstruction"),
        (r"\bmeniscus\b.*\b(?:repair|arthroscopy)\b", "meniscus_repair"),
        (r"\barthroscopy\b.*\bmeniscus\b.*\brepair\b", "meniscus_repair"),
        (r"\brotator cuff\b.*\barthroscopy\b", "rotator_cuff_repair"),
        (r"\barthroscopy\b.*\brotator cuff\b", "rotator_cuff_repair"),
        (r"\b(distal femur|distal femoral)\b.*\barthroscopy\b", "distal_femur_fracture_orif"),
        (r"\barthroscopy\b.*\b(distal femur|distal femoral)\b", "distal_femur_fracture_orif"),
        (r"\b(femur|femoral) shaft\b.*\bplating\b", "femoral_shaft_fracture_orif"),
        (r"\bplating\b.*\b(femur|femoral) shaft\b", "femoral_shaft_fracture_orif"),
        (r"\b(humerus|humeral) shaft\b.*\bplating\b", "humeral_shaft_fracture_orif"),
        (r"\bplating\b.*\b(humerus|humeral) shaft\b", "humeral_shaft_fracture_orif"),
        (r"\b(tibia|tibial) shaft\b.*\bplating\b", "tibial_shaft_fracture_orif"),
        (r"\bplating\b.*\b(tibia|tibial) shaft\b", "tibial_shaft_fracture_orif"),
        (r"^(?!.*\b(?:distal (?:radius|radial|ulna|ulnar)|radial (?:head|neck)|olecranon)\b).*\b(forearm|radius|radial|ulna|ulnar)\b.*\bplating\b", "both_bone_forearm_fracture_orif"),
        (r"^(?!.*\b(?:distal (?:radius|radial|ulna|ulnar)|radial (?:head|neck)|olecranon)\b).*\bplating\b.*\b(forearm|radius|radial|ulna|ulnar)\b", "both_bone_forearm_fracture_orif"),
        (r"\b(?:external fixation|ex fix|external_fixation)\b.*\b(femur|femoral) shaft\b", "femoral_shaft_fracture_orif"),
        (r"\b(femur|femoral) shaft\b.*\b(?:external fixation|ex fix|external_fixation)\b", "femoral_shaft_fracture_orif"),
        (r"\b(?:external fixation|ex fix|external_fixation)\b.*\b(humerus|humeral) shaft\b", "humeral_shaft_fracture_orif"),
        (r"\b(humerus|humeral) shaft\b.*\b(?:external fixation|ex fix|external_fixation)\b", "humeral_shaft_fracture_orif"),
        (r"\b(?:external fixation|ex fix|external_fixation)\b.*\b(tibia|tibial) shaft\b", "tibial_shaft_fracture_orif"),
        (r"\b(tibia|tibial) shaft\b.*\b(?:external fixation|ex fix|external_fixation)\b", "tibial_shaft_fracture_orif"),
        (r"\btriceps\b.*\b(repair|reconstruction)\b", "triceps_tendon_repair"),
        (r"\bpatellar tendon\b.*\b(repair|debridement|debreidment)\b", "patellar_tendon_repair"),
        (r"\b(meniscectomy|menisectomy|partial meniscectomy)\b", "partial_meniscectomy"),
        (r"\bposterior\b.*\b(fusion)\b.*\b(scoliosis|deformity)\b", "posterior_spinal_fusion_scoliosis"),
        (r"\b(volar |dorsal )?ganglion\b.*\b(excision|removal|release)?\b", "wrist_ganglion_excision"),
        (r"\bankle\b.*\b(arthrodesis|fusion)\b", "ankle_arthrodesis"),
        (r"\b(minimally invasive |endoscopic )?partial plantar fasciot\w*\b", "plantar_fasciitis_release"),
        (r"\bhip disarticulation\b", "hip_disarticulation"),
        (r"\b(proximal humerus|shoulder)\b.*\b(orif|fixation)\b", "proximal_humerus_fracture_orif"),
        (r"\b(tibia|tibial)\b.*\bnailing\b", "tibial_shaft_im_nail"),
        (r"\bnailing\b.*\b(tibia|tibial)\b", "tibial_shaft_im_nail"),
        (r"\b(orif|fixation)\b.*\b(proximal tibia|tibial plateau)\b", "tibial_plateau_fracture_orif"),
        (r"\bopen (tibia|tibial)( shaft)? fracture\b", "tibial_shaft_im_nail"),
    )
    for pattern, slug in deterministic_routes:
        if re.search(pattern, norm) and slug in SLUG_TO_DEF:
            return _result(original, slug, "modifier_alias", 100.0, 1.0, matched_alias=pattern)

    # Carpal tunnel release is one canonical procedure with approach-specific
    # branches. Generic requests require an explicit approach choice; explicit
    # open/endoscopic requests retain that identity without creating web-owned
    # pseudo-slugs.
    if re.search(r"\b(carpal tunnel (release|surgery)|ctr|ectr|octr)\b", norm):
        return _resolve_carpal_tunnel(original, norm)

    _log("ANATOMY INPUT:", original)

    # ---------------- Stage A: Exact Alias Match ----------------
    for definition in REGISTRY:
        if norm in {_normalize(a) for a in [definition.display_name, *definition.aliases]}:
            return _result(original, definition.slug, "alias", 100.0, 1.0, matched_alias=norm)

    # ---------------- Stage B/C: Token-anchored alias ranking ----------------
    # One ranking pass replaces the old substring ("contains") and WRatio
    # ("fuzzy") stages. Method is reported as "contains" when the winning alias
    # appears verbatim as a phrase and "fuzzy" when it was assembled from
    # scattered / near-miss tokens, so downstream confidence gates and the
    # existing test matrix keep their meaning.
    # A procedure from another body region is not a match, however well its
    # region-free alias scored; drop it so the prompt can resolve to nothing and
    # be prepped from the user's own words (on-demand brief) instead.
    ranked = [row for row in _rank_candidates(norm) if not region_conflict(row[1], original)]
    if ranked:
        top_score, top_slug, top_alias = ranked[0]
        runner_up = ranked[1] if len(ranked) > 1 else None
        if runner_up and (top_score - runner_up[0]) < _AMBIGUITY_MARGIN:
            # Two procedures are equally well supported by this prompt — e.g.
            # "acetabulum fracture" (anterior vs posterior approach). Guessing
            # here is exactly how a resident gets the wrong packet.
            return _result(
                original,
                None,
                "ambiguous",
                top_score,
                0.0,
                suggested=_suggestions_for(ranked),
                requires_clarification=True,
                clarification_reason=(
                    "That could be more than one procedure. Which one are you preparing for?"
                ),
            )
        exact_phrase = _phrase_in(top_alias, norm)
        method = "contains" if exact_phrase else "fuzzy"
        confidence = 0.95 if exact_phrase else 0.85
        return _result(
            original,
            top_slug,
            method,
            95.0 if exact_phrase else 88.0,
            confidence,
            matched_alias=top_alias,
        )

    # ---------------- Stage D: GPT Fallback Classifier ----------------
    # Only if A/B/C produced nothing. The classifier must be allowed to answer
    # "none": a forced choice over 60 slugs is what turned "distal biceps
    # repair" (not in the registry) into a confident Elbow Arthroscopy packet.
    gpt_slug: Optional[str] = None
    gpt_conf: float = 0.0
    if openai_client is None:
        try:
            from llm_client import make_llm_client

            openai_client = make_llm_client()
        except Exception:
            openai_client = None

    if openai_client is not None and openai_client is not _NO_LLM:
        try:
            allowed_lines = [f"{p.slug} - {p.display_name}" for p in REGISTRY]
            allowed_str = "\n".join(allowed_lines)
            sys_prompt = (
                "You are an orthopaedic procedure classifier for a surgical prep tool. "
                "Given a case description, return the single procedure_slug from the allowed "
                "list that names THE SAME operation the user described.\n"
                'Output strict JSON: {"procedure_slug": "<slug or none>", "confidence": <0.0-1.0>}.\n'
                'Return "none" (confidence 0) unless the described operation is genuinely on '
                "the list. A neighbouring procedure on the same joint is NOT a match: "
                '"distal biceps tendon repair" is not elbow arthroscopy, "shoulder arthroscopy" '
                'is not total shoulder arthroplasty, "ankle fracture" is not distal radius ORIF. '
                "Never invent slugs. Never guess to avoid returning none."
            )
            user_msg = (
                f"Case description:\n{original}\n\n"
                f"Allowed procedures (slug - name):\n{allowed_str}\n\nReturn JSON only."
            )

            resp = openai_client.chat.completions.create(
                model=os.getenv("ANATOMY_CLASSIFIER_MODEL", "gpt-4o-mini"),
                messages=[
                    {"role": "system", "content": sys_prompt},
                    {"role": "user", "content": user_msg},
                ],
                # The schema limits the answer to a registry slug or "none", so a
                # malformed or invented slug can no longer reach the packet.
                response_format={"type": "json_schema", "json_schema": {
                    "name": "procedure_classification", "strict": True,
                    "schema": {
                        "type": "object",
                        "properties": {
                            "procedure_slug": {"type": "string",
                                               "enum": [p.slug for p in REGISTRY] + ["none"]},
                            "confidence": {"type": "number"},
                        },
                        "required": ["procedure_slug", "confidence"],
                        "additionalProperties": False,
                    },
                }},
                reasoning_effort="low",
                max_tokens=80,
                temperature=0.0,
            )
            raw = (resp.choices[0].message.content or "").strip()
            data = json.loads(raw)
            cand = (data.get("procedure_slug") or "").strip()
            conf = float(data.get("confidence") or 0.0)
            if (
                cand in SLUG_TO_DEF
                and conf >= 0.8
                and _gpt_answer_is_anchored(cand, norm)
                and not region_conflict(cand, original)
            ):
                gpt_slug = cand
                gpt_conf = conf
        except Exception:
            gpt_slug = None
            gpt_conf = 0.0

    if gpt_slug:
        return _result(original, gpt_slug, "gpt", gpt_conf * 100.0, gpt_conf)

    # ---------------- No confident resolution ----------------
    # Suggestions are best-effort only, and are explicitly NOT a resolution:
    # the packet engine treats a null slug as "prep from the user's own words".
    return _result(
        original,
        None,
        "none",
        0.0,
        0.0,
        suggested=_suggestions_for(_partial_candidates(norm, original=original)),
    )


def get_procedure_definition(slug: str) -> Optional[ProcedureDefinition]:
    return SLUG_TO_DEF.get(slug)


def is_certified(slug: str) -> bool:
    return slug in CERTIFIED_SLUGS


def list_certified_slugs() -> List[str]:
    return sorted(CERTIFIED_SLUGS)


if __name__ == "__main__":
    # Quick smoke for the success criteria
    tests = [
        "THA",
        "tha",
        "total hip arthroplasty",
        "total hip replacement",
        "hip replacement",
        "primary THA",
        "posterior THA",
        "anterior THA",
        "direct anterior hip replacement",
        "help me prepare for a total hip",
        "72 yo with hip OA undergoing THA",
        "72 year old with end stage hip arthritis scheduled for THA tomorrow",
        "Posterior approach total hip replacement",
        "Review anatomy for direct anterior THA",
    ]
    for t in tests:
        r = resolve_procedure(t)
        print("=>", r["procedure_slug"], r["match_method"], r.get("match_score"))
