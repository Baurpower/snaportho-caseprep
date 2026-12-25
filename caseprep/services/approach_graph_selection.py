"""Conservative choice construction using only this request's approved candidates.

Selection rules, in order:

1. Eligibility: only serving mappings, and never an option that contradicts the
   request (pediatric vs adult, open vs closed/percutaneous, periprosthetic,
   external-fixator pin zones nobody asked for, a bone/site the case does not
   involve, or an opposite side such as dorsal when the user said volar).
2. Named approach: when the prompt names approach terms (volar, Kocher-
   Langenbeck, direct anterior, cephalomedullary nail, ...), the options that
   match the most terms win; the mapping's applicability condition breaks ties.
   A unique winner is selected; a tie narrows the choice list to the tied rows.
3. A lone eligible option is selected; otherwise the user chooses.
"""
from copy import deepcopy
import re


def normalized(value):
    return ' '.join(re.findall(r'[a-z0-9]+', str(value).lower()))


# Multi-word phrases first: they rewrite to canonical tokens before splitting.
_PHRASES = (
    (r'\bcrpp\b', 'closed percutaneous pinning'),
    (r'\bectr\b', 'endoscopic carpal tunnel release'),
    (r'\boctr\b', 'open carpal tunnel release'),
    (r'\bperc\b', 'percutaneous'),
    (r'\b(?:peds|paeds|paediatric|pediatrics|child|children|kid|kids|infant|toddler)\b', 'pediatric'),
    (r'\b(?:ex fix|exfix|external fixation|external fixator)\b', 'exfix'),
    (r'\b(?:cmn|phn|pfn|pfna|gamma nail|tfn)\b', 'cephalomedullary nail'),
    (r'\b(?:im nail|imn|intramedullary nail|intramedullary nailing|im nailing)\b', 'nail'),
    (r'\bdirect anterior\b', 'anterior'),
    (r'\bdaa\b', 'anterior'),
    (r'\bsmith petersen\b', 'smithpetersen anterior'),
    (r'\bwatson jones\b', 'watsonjones anterolateral'),
    (r'\bkocher langenbeck\b', 'kocherlangenbeck posterior'),
    (r'\bmoore southern\b|\bsouthern moore\b', 'moore posterior'),
    (r'\bsafe zones?\b', 'safezone'),
    (r'\bpin (?:locations?|sites?)\b', 'safezone'),
)

_STEMS = {
    'palmar': 'volar', 'nailing': 'nail', 'approaches': 'approach', 'femoral': 'femur',
    'humeral': 'humerus', 'tibial': 'tibia', 'fibular': 'fibula', 'ulnar': 'ulna',
    'acetabular': 'acetabulum', 'pelvic': 'pelvis', 'calcaneal': 'calcaneus',
    'metacarpals': 'metacarpal', 'metatarsals': 'metatarsal', 'phalanges': 'phalanx',
    'cuneiforms': 'cuneiform', 'paediatric': 'pediatric', 'southern': 'moore',
}

# Terms that name a corridor or technique (not a site and not a diagnosis).
APPROACH_TERMS = {
    'volar', 'dorsal', 'anterior', 'posterior', 'lateral', 'medial', 'anterolateral',
    'posterolateral', 'anteromedial', 'posteromedial', 'dorsoradial', 'dorsoulnar',
    'deltopectoral', 'henry', 'fcr', 'thompson', 'kaplan', 'boyd', 'hardinge', 'transgluteal',
    'smithpetersen', 'hueter', 'watsonjones', 'moore', 'gibson', 'kocherlangenbeck', 'stoppa',
    'ilioinguinal', 'iliofemoral', 'piriformis', 'trochanteric', 'cephalomedullary', 'nail',
    'antegrade', 'retrograde', 'mipo', 'submuscular', 'arthroscopic', 'parapatellar',
    'subvastus', 'midvastus', 'spanning', 'bridge', 'percutaneous', 'flip', 'triceps',
    'endoscopic',
}
_DIRECTIONS = {
    'volar': {'volar'}, 'dorsal': {'dorsal'}, 'anterior': {'anterior'}, 'posterior': {'posterior'},
    'lateral': {'lateral'}, 'medial': {'medial'},
    'anterolateral': {'anterior', 'lateral'}, 'posterolateral': {'posterior', 'lateral'},
    'anteromedial': {'anterior', 'medial'}, 'posteromedial': {'posterior', 'medial'},
    'dorsoradial': {'dorsal'}, 'dorsoulnar': {'dorsal'},
}
_OPPOSITE = {'volar': 'dorsal', 'dorsal': 'volar', 'anterior': 'posterior', 'posterior': 'anterior',
             'medial': 'lateral', 'lateral': 'medial'}

SITES = {
    'fibula', 'ulna', 'radius', 'humerus', 'femur', 'tibia', 'patella', 'scaphoid', 'cuboid',
    'navicular', 'cuneiform', 'calcaneus', 'talus', 'metacarpal', 'metatarsal', 'olecranon',
    'coronoid', 'clavicle', 'scapula', 'glenoid', 'acetabulum', 'pelvis', 'sacrum', 'phalanx',
}
# Case words -> the bones/sites that case legitimately involves.
_SITE_CONTEXT = {
    'hip': {'femur', 'acetabulum', 'pelvis'}, 'intertrochanteric': {'femur'},
    'subtrochanteric': {'femur'}, 'thigh': {'femur'}, 'knee': {'femur', 'tibia', 'patella'},
    'plateau': {'tibia'}, 'pilon': {'tibia', 'fibula'}, 'plafond': {'tibia'},
    'ankle': {'tibia', 'fibula', 'talus'}, 'malleolar': {'tibia', 'fibula'},
    'bimalleolar': {'tibia', 'fibula'}, 'trimalleolar': {'tibia', 'fibula'},
    'leg': {'tibia', 'fibula'}, 'elbow': {'humerus', 'ulna', 'radius', 'olecranon', 'coronoid'},
    'supracondylar': {'humerus'}, 'condyle': {'humerus'}, 'capitellum': {'humerus'},
    'forearm': {'radius', 'ulna'}, 'galeazzi': {'radius', 'ulna'}, 'monteggia': {'radius', 'ulna'},
    'wrist': {'radius', 'ulna', 'scaphoid'}, 'druj': {'radius', 'ulna'},
    'shoulder': {'humerus', 'glenoid', 'scapula', 'clavicle'}, 'lisfranc': {'metatarsal', 'cuneiform'},
    'tarsometatarsal': {'metatarsal', 'cuneiform'}, 'midfoot': {'cuneiform', 'navicular', 'cuboid'},
    'hindfoot': {'calcaneus', 'talus'}, 'hand': {'metacarpal', 'phalanx'},
    'finger': {'phalanx', 'metacarpal'}, 'thumb': {'metacarpal', 'phalanx'},
    'boxer': {'metacarpal'}, 'bennett': {'metacarpal'}, 'jones': {'metatarsal'},
    'acetabulum': {'acetabulum', 'pelvis'}, 'pelvis': {'pelvis', 'acetabulum', 'sacrum'},
    # Sub-sites belong to their parent bone.
    'olecranon': {'olecranon', 'ulna'}, 'coronoid': {'coronoid', 'ulna'},
    'glenoid': {'glenoid', 'scapula'},
}
_NEGATIONS = (' without ', ' avoid ', ' not ', ' versus ', ' vs ', ' instead of ', ' rather than ')
_CONDITION_STOPWORDS = {
    'the', 'a', 'an', 'and', 'or', 'of', 'for', 'to', 'in', 'with', 'is', 'are', 'when', 'most',
    'fracture', 'fractures', 'approach', 'using', 'require', 'requires', 'needs', 'indicated',
}


def _expand(value):
    text = f' {normalized(value)} '
    for pattern in (r'\bectr\b', r'\boctr\b'):
        text = re.sub(pattern, dict(_PHRASES)[pattern], text)
    return text


def canonical_tokens(value):
    text = f' {normalized(value)} '
    for pattern, replacement in _PHRASES:
        text = re.sub(pattern, replacement, text)
    tokens = set()
    for token in text.split():
        tokens.add(_STEMS.get(token, token))
    return tokens


def _directions(tokens):
    out = set()
    for token in tokens:
        out |= _DIRECTIONS.get(token, set())
    return out


def _case_sites(query_tokens, procedure_tokens):
    tokens = query_tokens | procedure_tokens
    sites = tokens & SITES
    for token in tokens:
        sites |= _SITE_CONTEXT.get(token, set())
    return sites


# Corridors that are wrong for the routine version of a procedure: offered only when the prompt names them.
# (In situ SCFE pinning is percutaneous, not a surgical hip dislocation; pediatric supracondylar
# fractures are closed-pinned, and an open medial approach is the exception.)
_ONLY_WHEN_NAMED = {
    'scfe_pinning': {'proximal_femur_surgical_hip_dislocation': ('dislocation', 'ganz', 'open', 'dunn')},
    'supracondylar_humerus_fracture_pediatric': {'*medial*': ('open', 'medial', 'irreducible')},
}


def _named_only_excluded(approach_id, query, procedure_slug):
    for pattern, words in (_ONLY_WHEN_NAMED.get(procedure_slug) or {}).items():
        hit = (pattern.strip('*') in approach_id) if pattern.startswith('*') else pattern == approach_id
        if hit and not any(f' {w} ' in query for w in words):
            return True
    return False


# Fractures fixed through two or three incisions: no single approach packet is "the"
# approach, so an unnamed request is not asked to pick one. The case brief's variant
# supplies the incisions (v1.2 fills the approach sections from it).
MULTI_INCISION = {'ankle_fracture_orif', 'bimalleolar_ankle_orif', 'trimalleolar_ankle_orif',
                  'pilon_ankle_fracture_orif'}


def _name_terms(row):
    return canonical_tokens(row['packet'].get('name', '')) & APPROACH_TERMS


def _authored(row):
    return any(m.get('mapping_status') == 'authored_packet' for m in row['mappings'])


def _drop_duplicates(rows):
    """Two packets for one corridor ("Deltopectoral" / "Deltopectoral approach to the proximal
    humerus"): same approach terms and one name extends the other. Keep the authored mapping."""
    dropped = set()
    for a in rows:
        for b in rows:
            if a is b or id(a) in dropped or id(b) in dropped:
                continue
            na, nb = normalized(a['packet'].get('name', '')), normalized(b['packet'].get('name', ''))
            terms = _name_terms(a)
            if not terms or terms != _name_terms(b) or not (na and nb) or na == nb or not nb.startswith(na):
                continue
            # a's name is the shorter prefix of b's: keep the authored one (b on a tie).
            dropped.add(id(a) if _authored(b) or not _authored(a) else id(b))
    return [r for r in rows if id(r) not in dropped], [r for r in rows if id(r) in dropped]


def _exclusion_reason(row, query, query_tokens, procedure_tokens, procedure_slug):
    packet, mappings = row['packet'], row['mappings']
    # Old aliases explicitly identified as needing review are not serving permissions.
    if not mappings or not any(m.get('mapping_status') in {'authored_packet', 'procedure_id_alias', 'authored_v3_agent_review_pending'} for m in mappings):
        return 'not_serving'
    if _named_only_excluded(row['approach_id'], query, procedure_slug):
        return 'unusual_corridor_not_requested'
    raw_label = normalized(' '.join([packet.get('name', ''), row['approach_id']]))
    label = canonical_tokens(' '.join([packet.get('name', ''), row['approach_id'], *packet.get('aliases', [])]))
    pediatric_case = 'pediatric' in query_tokens or 'pediatric' in procedure_tokens
    if 'pediatric' in label and not pediatric_case:
        return 'pediatric_option_for_adult_case'
    if 'adult' in query_tokens and 'pediatric' in label:
        return 'pediatric_option_for_adult_case'
    if 'antegrade' in query_tokens and 'retrograde' in label and 'antegrade' not in label:
        return 'opposite_nail_direction'
    if 'retrograde' in query_tokens and 'antegrade' in label and 'retrograde' not in label:
        return 'opposite_nail_direction'
    closed_case = bool({'closed', 'percutaneous'} & query_tokens)
    if closed_case and not ({'percutaneous', 'closed', 'pinning', 'pin', 'nail', 'entry'} & label):
        return 'open_approach_for_closed_case'
    if 'open' in query_tokens and 'percutaneous' in label and 'open' not in label:
        return 'percutaneous_option_for_open_case'
    if 'open' in query_tokens and 'endoscopic' in label and 'endoscopic' not in query_tokens:
        return 'endoscopic_option_for_open_case'
    if 'endoscopic' in query_tokens and 'endoscopic' not in label and 'open' in label:
        return 'open_option_for_endoscopic_case'
    if 'periprosthetic' in raw_label and 'periprosthetic' not in query and 'periprosthetic' not in procedure_slug:
        return 'periprosthetic_mismatch'
    if ({'exfix', 'safezone'} & label) and not ({'exfix', 'safezone', 'pin', 'pins', 'schanz'} & query_tokens):
        return 'pin_safe_zone_not_requested'
    label_sites = label & SITES
    case_sites = _case_sites(query_tokens, procedure_tokens)
    if label_sites and case_sites and not (label_sites & case_sites):
        return 'different_site'
    # "...proximal fibula" for a tibial plateau: the corridor targets a region of
    # a bone the case does not involve, even if another site in the label matches.
    regional = {
        _STEMS.get(m, m)
        for m in re.findall(r'\b(?:proximal|distal) ([a-z]+)', ' '.join([raw_label, *map(normalized, packet.get('aliases', []))]))
    }
    if case_sites and ((regional & SITES) - case_sites - query_tokens):
        return 'different_region'
    query_dirs = _directions(query_tokens & APPROACH_TERMS)
    label_dirs = _directions(label & APPROACH_TERMS)
    if query_dirs and label_dirs and not (query_dirs & label_dirs) and any(
        _OPPOSITE.get(d) in label_dirs for d in query_dirs
    ):
        return 'opposite_side'
    return None


def _named_score(row, query_tokens):
    packet = row['packet']
    label = canonical_tokens(' '.join([packet.get('name', ''), row['approach_id'], *packet.get('aliases', [])]))
    primary = len(query_tokens & APPROACH_TERMS & label)
    condition_tokens = set()
    for mapping in row['mappings']:
        condition_tokens |= canonical_tokens(mapping.get('condition') or '')
    secondary = len((query_tokens - _CONDITION_STOPWORDS) & (condition_tokens - _CONDITION_STOPWORDS))
    return primary, secondary


def select_graph_approach(prompt, response):
    procedure_slug = response.get('procedure_slug', '') or ''
    if procedure_slug == 'carpal_tunnel_release':
        from procedure_registry import carpal_tunnel_technique
        prompt = carpal_tunnel_technique(prompt)[1]  # "open release, prior endoscopic" is an open case
    query = f' {normalized(prompt)} '
    query_tokens = canonical_tokens(prompt)
    procedure_tokens = canonical_tokens(procedure_slug.replace('_', ' '))
    candidates, excluded, exclusion_reasons = [], [], {}
    for row in response.get('candidates', []):
        reason = _exclusion_reason(row, query, query_tokens, procedure_tokens, procedure_slug)
        if reason:
            excluded.append(row['approach_id'])
            exclusion_reasons[row['approach_id']] = reason
            continue
        candidates.append(row)

    # An explicit approach id (the clarification card's "using <id>") wins, unless the
    # same words also name another option (a shared name/alias is still ambiguous).
    def _phrase_hits(r):
        phrases = [r['approach_id'], r['packet'].get('name', ''), *r['packet'].get('aliases', [])]
        return any(normalized(s) and f' {normalized(s)} ' in query for s in phrases)

    candidates, duplicates = _drop_duplicates(candidates)
    for r in duplicates:
        excluded.append(r['approach_id'])
        exclusion_reasons[r['approach_id']] = 'duplicate_corridor'
    query_expanded = f' {normalized(_expand(prompt))} '
    explicit = [r for r in candidates if f' {normalized(r["approach_id"])} ' in query]
    if not explicit:  # the clarification card's readable form: "using the <name>"
        named = [r for r in candidates if normalized(r['packet'].get('name', ''))
                 and f' using the {normalized(r["packet"]["name"])} ' in query]
        explicit = named if len(named) == 1 else []
    if not explicit:  # the prompt says a packet's own name or alias ("open carpal tunnel release")
        aliased = [r for r in candidates if any(
            normalized(a) and len(normalized(a).split()) >= 2 and f' {normalized(a)} ' in query_expanded
            for a in [r['packet'].get('name', ''), *r['packet'].get('aliases', [])])]
        explicit = aliased if len(aliased) == 1 else []
    if len(explicit) == 1 and any(_phrase_hits(r) for r in candidates if r is not explicit[0]):
        explicit = []
    # A tapped option ends the prompt with "using the <name or alias>". It decides, whatever
    # the typed text before it says ("... without tourniquet" must not ask again).
    tapped = [r for r in candidates if any(
        normalized(n) and query.endswith(f' using the {normalized(n)} ')
        for n in [r['packet'].get('name', ''), *r['packet'].get('aliases', [])])]
    if len(tapped) == 1:
        explicit = tapped
    negated = len(tapped) != 1 and any(word in query for word in _NEGATIONS)
    if negated:
        matches = []
    elif len(explicit) == 1:
        matches = explicit
    else:
        scored = [(_named_score(r, query_tokens), r) for r in candidates]
        best_primary = max((s[0] for s, _ in scored), default=0)
        matches = []
        if best_primary > 0:
            top = [(s, r) for s, r in scored if s[0] == best_primary]
            best_secondary = max(s[1] for s, _ in top)
            matches = [r for s, r in top if s[1] == best_secondary]
    if not matches and procedure_slug in MULTI_INCISION and not negated:
        decision = {
            'approaches': [], 'selected_approach_id': None, 'selected_approach_ids': [],
            'status': 'unavailable', 'message': 'Multi-incision case: approaches follow the case brief.',
            'selection_reason': 'multi_incision_brief', 'excluded_approach_ids': excluded,
            'exclusion_reasons': exclusion_reasons,
        }
        return decision, []
    if 1 < len(matches) < len(candidates):
        candidates = matches  # Narrow the choice to the options the prompt actually named.
    # A lone eligible option is the answer: asking the resident to confirm it is a wasted tap.
    if not matches and len(candidates) == 1 and not negated:
        matches = list(candidates)
    selected = matches[0] if len(matches) == 1 else None
    options = [{
        'approach_id': r['approach_id'], 'name': r['packet'].get('name', r['approach_id']),
        'aliases': r['packet'].get('aliases', []), 'role': 'applicable',
        'selection_indications': [m.get('condition', '') for m in r['mappings'] if m.get('condition')],
        'selection_limitations': [], 'content_status': r['packet'].get('content_status'),
        'review_status': 'approved', 'content_hash': r['content_hash'],
    } for r in candidates]
    if selected:
        reason = ('explicit_exact_match' if selected in explicit
                  else 'only_eligible_option' if len(candidates) == 1 and not explicit and not _named_score(selected, query_tokens)[0]
                  else 'named_approach_match')
    else:
        reason = 'ambiguous_or_unspecified' if options else 'no_eligible_mapping'
    decision = {
        'approaches': options, 'selected_approach_id': selected['approach_id'] if selected else None,
        'selected_approach_ids': [selected['approach_id']] if selected else [],
        'status': 'selected' if selected else ('choice_required' if options else 'unavailable'),
        'message': 'Explicit approach selected.' if selected else 'Confirm the approach and its listed applicability conditions.',
        'selection_reason': reason,
        'excluded_approach_ids': excluded,
        'exclusion_reasons': exclusion_reasons,
    }
    packets = []
    if selected:
        packet = deepcopy(selected['packet'])
        packet['_graph'] = {k: deepcopy(v) for k, v in selected.items() if k != 'packet'}
        packets.append(packet)
    return decision, packets
