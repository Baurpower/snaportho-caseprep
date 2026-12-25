"""Conservative choice construction using only this request's approved candidates.

Selection rules, in order:

1. Eligibility: only serving mappings, and never an option that contradicts the
   request (pediatric vs adult, open vs closed/percutaneous, periprosthetic,
   external-fixator pin zones nobody asked for, a bone/site the case does not
   involve, or an opposite side such as dorsal when the user said volar).
2. Named approach: when the prompt names approach terms (volar, Kocher-
   Langenbeck, direct anterior, cephalomedullary nail, ...), the options that
   match the most terms win. Direction words that describe the injury ("posterior
   malleolus", "dorsal comminution") are not approach terms. Among tied options, one
   that adds no unrequested technique or second corridor wins; then the prompt's own
   qualifiers found in a reviewed applicability condition. A unique winner is
   selected; a tie narrows the choice list to the tied rows.
3. With no approach named, an injury descriptor found in a reviewed condition
   ("posterior wall" -> Kocher-Langenbeck) selects or narrows.
4. A lone eligible option is selected, unless it is an add-on exposure (ETO,
   trochanteric osteotomy) or targets another bone than the procedure's own;
   otherwise the user chooses.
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
    (r'\bsinus tarsi\b', 'sinustarsi'),
    (r'\bolecranon osteotomy\b', 'transolecranon'),
    (r'\btriceps (?:split|splitting)\b', 'triceps split'),
    (r'\btriceps (?:sparing|on)\b', 'paratricipital'),
    (r'\bpin (?:locations?|sites?)\b', 'safezone'),
)

_STEMS = {
    'palmar': 'volar', 'nailing': 'nail', 'approaches': 'approach', 'femoral': 'femur',
    'humeral': 'humerus', 'tibial': 'tibia', 'fibular': 'fibula', 'ulnar': 'ulna',
    'acetabular': 'acetabulum', 'pelvic': 'pelvis', 'calcaneal': 'calcaneus',
    'metacarpals': 'metacarpal', 'metatarsals': 'metatarsal', 'phalanges': 'phalanx',
    'cuneiforms': 'cuneiform', 'paediatric': 'pediatric', 'southern': 'moore',
    'splitting': 'split', 'sparing': 'paratricipital',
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
    'endoscopic', 'suprapatellar', 'infrapatellar', 'transpatellar', 'transolecranon',
    'paratricipital', 'transdeltoid', 'extensile', 'esin', 'split', 'elevating', 'deltoid',
    'kocher', 'superior', 'anteroinferior', 'sinustarsi', 'swashbuckler', 'subcutaneous',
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
    'supracondylar_humerus_fracture_pediatric': {
        '*medial*': ('open', 'medial', 'irreducible'),
        # Exploration of the brachial artery / median nerve, not the routine case.
        '*anterior*': ('pulseless', 'dysvascular', 'vascular', 'pulse', 'white', 'pink', 'nerve',
                       'exploration', 'explore', 'anterior', 'brachial', 'artery', 'median', 'open',
                       'irreducible', 'pucker', 'entrapment'),
    },
    # Perthes surgery is usually a femoral varus or pelvic osteotomy; a Ganz surgical
    # dislocation is for selected salvage cases only.
    'perthes_disease_surgery': {'proximal_femur_surgical_hip_dislocation': (
        'dislocation', 'ganz', 'osteochondroplasty', 'open', 'relative', 'neck lengthening')},
}

# Add-ons that extend another exposure. They are offered, but never chosen for the
# resident unless the prompt names them: "revision THA" is not "an ETO".
_ADJUNCT_WORDS = ('osteotomy',)
_ADJUNCT_NAMED = ('osteotomy', 'eto', 'flip', 'trochanteric slide')


def _is_adjunct(row, query):
    name = normalized(row['packet'].get('name', ''))
    if not any(f' {w} ' in f' {name} ' for w in _ADJUNCT_WORDS):
        return False
    return not any(f' {w} ' in query for w in _ADJUNCT_NAMED)


# A direction word followed by an anatomy or fracture-pattern noun describes the injury
# ("posterior malleolus", "dorsal comminution", "lateral tibial plateau"), it does not
# name the surgical corridor.
_DESCRIPTOR_NOUNS = {
    'malleolus', 'malleolar', 'malleoli', 'wall', 'column', 'plateau', 'condyle', 'condylar',
    'comminution', 'comminuted', 'displacement', 'displaced', 'angulation', 'angulated', 'tilt',
    'fragment', 'fragments', 'pole', 'facet', 'lip', 'rim', 'cortex', 'cortical', 'tuberosity',
    'epicondyle', 'dislocation', 'dislocated', 'instability', 'impaction', 'translation',
    'shear', 'split', 'depression', 'compression',
    'subluxation', 'spike', 'beak', 'butterfly', 'wedge', 'corner', 'margin', 'segment',
    'fracture', 'fx', 'injury', 'ligament', 'labrum', 'capsule', 'plafond', 'process',
}
_DESCRIPTOR_SITE_WORDS = {
    'tibial', 'tibia', 'femoral', 'femur', 'humeral', 'humerus', 'radial', 'radius', 'ulnar',
    'ulna', 'acetabular', 'distal', 'proximal', 'pelvic', 'fibular', 'calcaneal', 'talar',
    'sacral', 'iliac', 'glenoid', 'patellar', 'articular', 'metaphyseal', 'diaphyseal',
}
_DIRECTION_WORDS = {'volar', 'palmar', 'dorsal', 'anterior', 'posterior', 'lateral', 'medial',
                    'anterolateral', 'posterolateral', 'anteromedial', 'posteromedial',
                    'dorsoradial', 'dorsoulnar'}


def _descriptor_spans(prompt):
    """(direction, noun) pairs that describe the injury, and the prompt with them masked."""
    words = normalized(prompt).split()
    phrases, masked = [], list(words)
    for i, word in enumerate(words):
        if word not in _DIRECTION_WORDS:
            continue
        nxt = words[i + 1] if i + 1 < len(words) else ''
        nxt2 = words[i + 2] if i + 2 < len(words) else ''
        if nxt == 'approach' or nxt2 == 'approach':
            continue
        noun = nxt if nxt in _DESCRIPTOR_NOUNS else (
            nxt2 if nxt in _DESCRIPTOR_SITE_WORDS and nxt2 in _DESCRIPTOR_NOUNS else None)
        if noun:
            phrases.append((_STEMS.get(word, word), noun))
            masked[i] = '_'
    return phrases, ' '.join(masked)


def _authored_conditions(row):
    """Reviewed applicability conditions. Legacy rows carry keyword trigger lists
    ("dorsal fragment or dorsal plate or dorsal comminution ...") that are not indications."""
    return [m.get('condition') or '' for m in row['mappings']
            if m.get('mapping_status') != 'legacy_review_required' and m.get('condition')]


def _condition_has_phrase(row, direction, noun):
    root = noun[:6] if len(noun) > 6 else noun
    pattern = rf'\b{direction}\w*\W+(?:[a-z]+\W+)?{root}'
    texts = _authored_conditions(row)
    return any(re.search(pattern, t.lower().replace('-', ' ')) for t in texts)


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


def _source_pages(row):
    return {str(s.get('url')).rstrip('/').lower() for s in row['packet'].get('sources') or []
            if isinstance(s, dict) and s.get('url')}


def _detailed_name(row):
    """The name plus an alias, for different approaches that share one name."""
    name = row['packet'].get('name') or row['approach_id']
    detail = next((a for a in row['packet'].get('aliases') or [] if normalized(a) != normalized(name)),
                  row['approach_id'].replace('_', ' '))
    return f'{name} ({detail})'


def _drop_duplicates(rows):
    """Two packets for one corridor ("Deltopectoral" / "Deltopectoral approach to the proximal
    humerus"): same approach terms and one name extends the other. Keep the authored mapping."""
    dropped = set()
    for a in rows:
        for b in rows:
            if a is b or id(a) in dropped or id(b) in dropped:
                continue
            na, nb = normalized(a['packet'].get('name', '')), normalized(b['packet'].get('name', ''))
            if not (na and nb):
                continue
            # One name and a shared source page: one approach written up twice. Keep the
            # fuller packet. Without a shared page they stay a choice, told apart by _detailed_name.
            if na == nb and _source_pages(a) & _source_pages(b):
                def keep_order(r):
                    return (not _authored(r), -len(r['packet'].get('claims') or []), r['approach_id'])
                dropped.add(id(max(a, b, key=keep_order)))
                continue
            terms = _name_terms(a)
            if not terms:
                continue
            same_corridor = terms == _name_terms(b) and na != nb and nb.startswith(na)
            # A legacy / review-pending row restating an authored corridor ("Palmar / volar
            # modified Henry (FCR)" next to "Modified Henry volar approach ...").
            legacy_restatement = (not _authored(a) and _authored(b) and len(terms & _name_terms(b)) >= 2
                                  and (terms <= _name_terms(b) or _name_terms(b) <= terms))
            if legacy_restatement:
                dropped.add(id(a))
                continue
            if not same_corridor:
                continue
            # a's name is the shorter prefix of b's: keep the authored one (b on a tie).
            dropped.add(id(a) if _authored(b) or not _authored(a) else id(b))
    return [r for r in rows if id(r) not in dropped], [r for r in rows if id(r) in dropped]


def _exclusion_reason(row, query, query_tokens, procedure_tokens, procedure_slug, approach_tokens, named):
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
    # A revision or primary THA is done around/for a prosthesis: the hip "periprosthetic"
    # corridor packets are the arthroplasty corridors for those procedures.
    arthroplasty_case = 'revision' in procedure_slug or procedure_slug.startswith('tha_')
    if ('periprosthetic' in raw_label and 'periprosthetic' not in query
            and 'periprosthetic' not in procedure_slug and not arthroplasty_case):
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
    # Mentioning the other bone ("plateau with a fibular head fracture") is not asking for
    # its approach: only naming the corridor itself is.
    if case_sites and ((regional & SITES) - case_sites) and not named:
        return 'different_region'
    label_dirs = _directions(label & APPROACH_TERMS)

    def _opposite(dirs):
        return dirs and label_dirs and not (dirs & label_dirs) and any(
            _OPPOSITE.get(d) in label_dirs for d in dirs)

    if _opposite(_directions(approach_tokens & APPROACH_TERMS)):
        return 'opposite_side'
    # tha_posterior: the procedure itself fixes the side, whatever else the prompt says.
    if _opposite(_directions(procedure_tokens & APPROACH_TERMS)):
        return 'opposite_side_for_procedure'
    return None


# Technique words an option can carry that the prompt may not ask for. An option that
# adds one ("Anterolateral transdeltoid approach for antegrade nailing" when the prompt said
# "anterolateral") loses to an option that does not.
_TECHNIQUE_TERMS = {'nail', 'antegrade', 'retrograde', 'cephalomedullary', 'percutaneous',
                    'arthroscopic', 'endoscopic', 'mipo', 'submuscular', 'spanning', 'bridge',
                    'piriformis', 'trochanteric', 'flip', 'exfix', 'safezone'}
_SIDE_TERMS = set(_DIRECTIONS)


def _label(row):
    packet = row['packet']
    return canonical_tokens(' '.join([packet.get('name', ''), row['approach_id'], *packet.get('aliases', [])]))


def _named_score(row, approach_tokens, query_tokens, procedure_tokens=frozenset()):
    """(approach words matched, -unrequested technique/corridor words, (qualifiers in a
    reviewed condition, routine-corridor flag))."""
    label = _label(row)
    primary = len(approach_tokens & APPROACH_TERMS & label)
    extra = len((label & _TECHNIQUE_TERMS) - approach_tokens)
    # A label naming two corridors ("anteromedial and anterolateral") adds one the prompt did
    # not ask for. "Posterior" and "posterolateral" in one label are the same corridor.
    sides = [_DIRECTIONS[t] for t in label & _SIDE_TERMS]
    multi_corridor = any(not (a <= b or b <= a) for a in sides for b in sides)
    if multi_corridor and (label & _SIDE_TERMS) - approach_tokens:
        extra += 1
    condition_tokens = set()
    for condition in _authored_conditions(row):
        condition_tokens |= canonical_tokens(condition)
    # Only the prompt's own qualifiers discriminate ("comminuted", "osteoporotic"): words of
    # the case itself ("femoral shaft", "hip") appear in every option's condition, and the
    # approach words were already scored above.
    case_words = _CONDITION_STOPWORDS | procedure_tokens | SITES | APPROACH_TERMS | {'fracture', 'orif'}
    secondary = len((query_tokens - case_words) & condition_tokens)
    # An authored "Most ... fractures" condition marks the routine corridor.
    default = int(any(c.lower().startswith('most ') for c in _authored_conditions(row)))
    return primary, -extra, (secondary, default)


def _off_procedure_site(row, procedure_tokens):
    proc_sites = _case_sites(set(), procedure_tokens)
    if not proc_sites:
        return False
    raw = ' '.join([row['packet'].get('name', ''), *map(str, row['packet'].get('aliases', []))])
    label_sites = canonical_tokens(raw) & SITES
    regional = {_STEMS.get(m, m) for m in re.findall(r'\b(?:proximal|distal) ([a-z]+)', normalized(raw))} & SITES
    sites = regional or label_sites
    return bool(sites) and not (sites & proc_sites)


def _other_side_named(row, approach_tokens):
    """The prompt names a side this option is not ("anterolateral" vs "posterolateral")."""
    label_sides = _label(row) & _SIDE_TERMS
    asked, has = _directions(approach_tokens & _SIDE_TERMS), _directions(label_sides)
    if not (asked and has):
        return False
    if asked == {'lateral'}:  # a direct lateral corridor is not the posterolateral one
        return 'lateral' not in label_sides
    return not (asked <= has or has <= asked)


def select_graph_approach(prompt, response):
    procedure_slug = response.get('procedure_slug', '') or ''
    if procedure_slug == 'carpal_tunnel_release':
        from procedure_registry import carpal_tunnel_technique
        prompt = carpal_tunnel_technique(prompt)[1]  # "open release, prior endoscopic" is an open case
    query = f' {normalized(prompt)} '
    query_tokens = canonical_tokens(prompt)
    # Direction words that describe the injury ("posterior malleolus", "dorsal comminution")
    # are masked before anything treats them as the name of a corridor.
    descriptors, masked_prompt = _descriptor_spans(prompt)
    approach_tokens = canonical_tokens(masked_prompt)
    procedure_tokens = canonical_tokens(procedure_slug.replace('_', ' '))
    candidates, excluded, exclusion_reasons = [], [], {}

    def _phrase_hits(r):
        phrases = [r['approach_id'], r['packet'].get('name', ''), *r['packet'].get('aliases', [])]
        return any(normalized(s) and f' {normalized(s)} ' in query for s in phrases)

    for row in response.get('candidates', []):
        reason = _exclusion_reason(row, query, query_tokens, procedure_tokens, procedure_slug,
                                   approach_tokens, _phrase_hits(row))
        if reason:
            excluded.append(row['approach_id'])
            exclusion_reasons[row['approach_id']] = reason
            continue
        candidates.append(row)

    # An explicit approach id (the clarification card's "using <id>") wins, unless the
    # same words also name another option (a shared name/alias is still ambiguous).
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
        for n in [r['packet'].get('name', ''), _detailed_name(r), *r['packet'].get('aliases', [])])]
    if len(tapped) == 1:
        explicit = tapped
    negated = len(tapped) != 1 and any(word in query for word in _NEGATIONS)
    if negated:
        matches = []
    elif len(explicit) == 1:
        matches = explicit
    else:
        # Add-ons (ETO, trochanteric osteotomy) never win on shared words alone.
        scored = [(_named_score(r, approach_tokens, query_tokens, procedure_tokens), r) for r in candidates
                  if not _is_adjunct(r, query)]
        best_primary = max((s[0] for s, _ in scored), default=0)
        matches = []
        if best_primary > 0:
            top = [(s, r) for s, r in scored if s[0] == best_primary]
            # Prefer options that add no technique or side the prompt did not ask for
            # ("anterolateral" -> the anterolateral corridor, not the antegrade-nail entry).
            # When every option adds one (antegrade vs retrograde nail), that is not a tie-break.
            plain = [(s, r) for s, r in top if s[1] == 0]
            top = plain or top
            best_secondary = max(s[2] for s, _ in top)
            matches = [r for s, r in top if s[2] == best_secondary]
        elif descriptors:
            # "posterior wall acetabular fracture": no corridor named, but the injury
            # descriptor appears in an option's applicability condition.
            matches = [r for r in candidates if not _is_adjunct(r, query) and any(
                _condition_has_phrase(r, d, n) for d, n in descriptors)]
            if len(matches) == len(candidates):
                matches = []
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
    # Add-on exposures do not count: with one primary corridor and an ETO, the corridor is it.
    primary_rows = [r for r in candidates if not _is_adjunct(r, query)]
    if not matches and len(primary_rows) == 1 and not negated:
        lone = primary_rows[0]
        if _off_procedure_site(lone, procedure_tokens) and not _phrase_hits(lone):
            # "tibial plateau with a fibular head fracture": the only option left is the
            # approach to the other bone. That is not the case's approach; serve none.
            candidates = []
            excluded.append(lone['approach_id'])
            exclusion_reasons[lone['approach_id']] = 'only_option_targets_other_bone'
        elif _other_side_named(lone, approach_tokens) and not _phrase_hits(lone):
            # "redo anterolateral THA" with only a posterolateral corridor: serve none.
            candidates = []
            excluded.append(lone['approach_id'])
            exclusion_reasons[lone['approach_id']] = 'only_option_is_another_side'
        else:
            matches = primary_rows
    elif not matches and not primary_rows and not negated and approach_tokens & _SIDE_TERMS:
        candidates = []  # only add-ons are left for the named side: not worth a question
    selected = matches[0] if len(matches) == 1 else None
    names = [normalized(r['packet'].get('name', '')) for r in candidates]
    options = [{
        'approach_id': r['approach_id'],
        'name': _detailed_name(r) if names.count(n) > 1 else r['packet'].get('name', r['approach_id']),
        'aliases': r['packet'].get('aliases', []), 'role': 'applicable',
        'selection_indications': [m.get('condition', '') for m in r['mappings'] if m.get('condition')],
        'selection_limitations': [], 'content_status': r['packet'].get('content_status'),
        'review_status': 'approved', 'content_hash': r['content_hash'],
    } for r, n in zip(candidates, names)]
    if selected:
        reason = ('explicit_exact_match' if selected in explicit
                  else 'only_eligible_option' if len(primary_rows) == 1 and not explicit and not _named_score(selected, approach_tokens, query_tokens)[0]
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
