"""Keep a certified payload's approach-bound content out of a different approach.

Some certified payloads are written for one corridor (hip hemiarthroplasty is
written entirely for the direct lateral/Hardinge approach). When the user picks
another approach (Smith-Petersen, posterior, ...), serving that payload's
exposure, layers, danger zones and Hardinge pimp questions next to the selected
approach is wrong. This gate compares the payload's own approach with the
selected one and, on a clear mismatch, withholds the corridor-bound fields and
drops list entries that name the payload's corridor. The selected approach's
own packet then fills anatomy through ``payload_from_approach_prep``.

Conservative by design: a payload whose approach label names no corridor
(``distal_radius_fracture_orif``), or that shares any corridor term with the
selection (multi-approach payloads like Monteggia or pelvis), is left alone.
"""
from __future__ import annotations

import re
from copy import deepcopy
from typing import Any, Dict, Iterable, List, Optional, Set

from caseprep.services.approach_graph_selection import APPROACH_TERMS, canonical_tokens, normalized

_DIRECTION_TERMS = {
    'volar', 'dorsal', 'anterior', 'posterior', 'lateral', 'medial', 'anterolateral',
    'posterolateral', 'anteromedial', 'posteromedial',
}
_DIRECTION_PARTS = {
    'anterolateral': {'anterior', 'lateral'}, 'posterolateral': {'posterior', 'lateral'},
    'anteromedial': {'anterior', 'medial'}, 'posteromedial': {'posterior', 'medial'},
}
# Words that only appear when text is about that corridor (beyond its own name).
_SIGNATURES = {
    'hardinge': ('hardinge', 'transgluteal', 'direct lateral', 'gluteus medius split',
                 'split gluteus medius', 'split the gluteus medius', 'medius vl', 'abductor repair',
                 'anterior abductors', 'abductor flap', 'anterior flap', 'abductor detachment',
                 'superior gluteal'),
    'smithpetersen': ('smith petersen', 'hueter', 'direct anterior', 'lateral femoral cutaneous',
                      'tensor fascia', 'tfl sartorius'),
    'moore': ('moore', 'southern', 'posterior approach', 'short external rotators',
              'posterior capsule', 'piriformis'),
    'kocherlangenbeck': ('kocher langenbeck', 'short external rotators', 'piriformis'),
    'deltopectoral': ('deltopectoral', 'cephalic vein'),
}
# Fields that describe the exposure itself; withheld wholesale on a mismatch.
CORRIDOR_FIELDS = (
    'must_know_anatomy', 'surgical_approach_anatomy', 'surgical_layers', 'structures_at_risk',
    'key_landmarks', 'danger_zones', 'approach_specific_notes',
)
# Mixed fields: keep the entries that are not about the payload's corridor.
FILTERED_FIELDS = ('attending_pimp_questions', 'common_mistakes', 'fluoroscopy_checkpoints')


def _terms(label: str) -> Set[str]:
    return canonical_tokens(label) & APPROACH_TERMS


def _directions(terms: Iterable[str]) -> Set[str]:
    out: Set[str] = set()
    for term in terms:
        if term in _DIRECTION_TERMS:
            out |= _DIRECTION_PARTS.get(term, {term})
    return out


def _selected_label(approach_prep: Dict[str, Any]) -> str:
    coverage = approach_prep.get('coverage') or {}
    decision = approach_prep.get('decision') or {}
    selected = set(coverage.get('approach_ids') or []) | {coverage.get('approach_id')}
    parts: List[str] = [str(coverage.get('approach_id') or ''), str(coverage.get('approach_name') or '')]
    for option in decision.get('approaches') or []:
        if option.get('approach_id') in selected:
            parts += [str(option.get('name') or ''), *map(str, option.get('aliases') or [])]
    for packet in approach_prep.get('selected_packets') or []:
        parts += [str(packet.get('name') or ''), *map(str, packet.get('aliases') or [])]
    return ' '.join(parts)


def approach_mismatch(payload: Optional[Dict[str, Any]], approach_prep: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Return {payload_terms, selected_terms} when the payload is for another corridor."""
    if not payload or not approach_prep:
        return None
    coverage = approach_prep.get('coverage') or {}
    if not coverage.get('approach_id'):
        return None  # Nothing selected yet; the picker card is still showing.
    payload_id = str(payload.get('approach_id') or '')
    if payload_id and payload_id in (coverage.get('approach_ids') or [coverage.get('approach_id')]):
        return None
    payload_terms = _terms(f"{payload_id} {payload.get('approach_name') or ''}")
    selected_terms = _terms(_selected_label(approach_prep))
    if not payload_terms or not selected_terms or payload_terms & selected_terms:
        return None
    payload_named = payload_terms - _DIRECTION_TERMS
    selected_named = selected_terms - _DIRECTION_TERMS
    if payload_named and selected_named:
        mismatch = True  # Two different named corridors (Hardinge vs Smith-Petersen).
    else:
        payload_dirs, selected_dirs = _directions(payload_terms), _directions(selected_terms)
        mismatch = bool(payload_dirs and selected_dirs and not (payload_dirs & selected_dirs))
    if not mismatch:
        return None
    return {'payload_terms': sorted(payload_terms), 'selected_terms': sorted(selected_terms)}


def _signature_phrases(payload_terms: Iterable[str], selected_terms: Set[str]) -> List[str]:
    phrases: List[str] = []
    selected_dirs = _directions(selected_terms)
    for term in payload_terms:
        if term in _DIRECTION_TERMS:
            for direction in _DIRECTION_PARTS.get(term, {term}) - selected_dirs:
                phrases += [f'{direction} approach', f'direct {direction}']
            continue
        phrases.append(term)
        phrases += list(_SIGNATURES.get(term, ()))
    # A phrase that also describes the selected corridor is not evidence of a mismatch.
    for term in selected_terms:
        drop = set(_SIGNATURES.get(term, ())) | {term}
        phrases = [p for p in phrases if p not in drop]
    return sorted(set(phrases))


def _text(entry: Any) -> str:
    if isinstance(entry, dict):
        return ' '.join(str(v) for v in entry.values() if isinstance(v, (str, int, float)))
    return str(entry)


def _mentions(text: str, phrases: List[str]) -> bool:
    haystack = f' {normalized(text)} '
    return any(f' {normalized(p)} ' in haystack for p in phrases)


def gate_payload_to_approach(payload: Optional[Dict[str, Any]], approach_prep: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Return ``payload`` unchanged, or a copy without the other corridor's content."""
    mismatch = approach_mismatch(payload, approach_prep)
    if not mismatch:
        return payload
    phrases = _signature_phrases(mismatch['payload_terms'], set(mismatch['selected_terms']))
    gated = deepcopy(payload)
    withheld: Dict[str, int] = {}
    for field in CORRIDOR_FIELDS:
        value = gated.get(field)
        if value:
            withheld[field] = len(value) if isinstance(value, list) else 1
            gated[field] = [] if isinstance(value, list) else ''
    for field in FILTERED_FIELDS:
        entries = gated.get(field) or []
        kept = [e for e in entries if not _mentions(_text(e), phrases)]
        if len(kept) != len(entries):
            withheld[field] = len(entries) - len(kept)
            gated[field] = kept
    overview = str(gated.get('procedure_overview') or '')
    if overview:
        sentences = re.split(r'(?<=[.!?])\s+', overview)
        kept_sentences = [s for s in sentences if not _mentions(s, phrases)]
        if len(kept_sentences) != len(sentences):
            withheld['procedure_overview'] = len(sentences) - len(kept_sentences)
            gated['procedure_overview'] = ' '.join(kept_sentences)
    # The payload's own approach label no longer describes what is served.
    gated['approach_id'] = None
    gated['approach_name'] = None
    gated['approach_gate'] = {
        'status': 'withheld_other_approach',
        'payload_approach_id': payload.get('approach_id'),
        'payload_approach_name': payload.get('approach_name'),
        'selected_approach_id': ((approach_prep or {}).get('coverage') or {}).get('approach_id'),
        'withheld': withheld,
    }
    return gated
