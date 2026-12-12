# CasePrep brief grades (grade-v1)

89 briefs graded by claude-opus-5-5 (Claude Code subagent). Triage for a human reviewer, not clinical sign-off.

- rework: 9
- ship after fixes: 56
- ship: 24
- issues: 12 critical, 126 major, 194 minor

## By writer model and evidence base

| Group | Briefs | Rework | Fixes | Ship | Critical | Major | Major per brief |
|---|---|---|---|---|---|---|---|
| model: claude-haiku-5-5 | 69 | 9 | 46 | 14 | 12 | 115 | 1.7 |
| model: claude-opus-5-5 | 20 | 0 | 10 | 10 | 0 | 11 | 0.6 |
| base: ai_draft | 65 | 4 | 38 | 23 | 9 | 74 | 1.1 |
| base: certified | 24 | 5 | 18 | 1 | 3 | 52 | 2.2 |

## Evidence ids leaking into resident-visible text

7 briefs show raw evidence ids (D#/F#) outside citations:

- cmc_arthroplasty: F4
- galeazzi_fracture_orif: D23, D25, D39, D42, D43
- high_tibial_osteotomy: D2, F12, F7
- humerus_im_nail: F28
- radial_head_fracture_orif: D18, F14
- subtrochanteric_femur_fracture_im_nail: D2, D27, D3, D47, D80
- tha_lateral: D66, F10

## All briefs

| Brief | Verdict | Crit | Major | Minor | Acc | Safe | Compl | Var | Oral | Writer | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|---|
| pelvis_ring_fracture_orif | rework | 1 | 4 | 5 | 2 | 2 | 2 | 2 | 3 | haiku-5-5 | certified |
| tendon_transfer_hand | rework | 1 | 4 | 2 | 2 | 3 | 2 | 2 | 3 | haiku-5-5 | ai_draft |
| total_ankle_arthroplasty | rework | 1 | 3 | 1 | 3 | 2 | 3 | 2 | 4 | haiku-5-5 | ai_draft |
| plantar_fasciitis_release | rework | 1 | 2 | 3 | 2 | 3 | 3 | 2 | 4 | haiku-5-5 | certified |
| humeral_shaft_fracture_orif | rework | 0 | 5 | 1 | 3 | 3 | 2 | 2 | 3 | haiku-5-5 | certified |
| tibial_shaft_fracture_orif | rework | 0 | 4 | 3 | 3 | 3 | 2 | 2 | 4 | haiku-5-5 | certified |
| monteggia_fracture_orif | rework | 0 | 3 | 0 | 3 | 4 | 2 | 2 | 3 | haiku-5-5 | certified |
| posterior_spinal_fusion_scoliosis | rework | 0 | 3 | 4 | 3 | 4 | 3 | 2 | 4 | haiku-5-5 | ai_draft |
| shoulder_arthroscopy | rework | 0 | 2 | 3 | 4 | 4 | 3 | 2 | 4 | haiku-5-5 | ai_draft |
| distal_biceps_tendon_repair | ship_after_fixes | 2 | 1 | 2 | 3 | 4 | 4 | 3 | 4 | haiku-5-5 | ai_draft |
| dupuytren_fasciectomy | ship_after_fixes | 2 | 1 | 0 | 3 | 2 | 4 | 4 | 4 | haiku-5-5 | ai_draft |
| hallux_valgus_correction | ship_after_fixes | 1 | 2 | 1 | 3 | 3 | 4 | 3 | 3 | haiku-5-5 | certified |
| tibial_shaft_im_nail | ship_after_fixes | 1 | 2 | 3 | 4 | 3 | 4 | 4 | 4 | haiku-5-5 | ai_draft |
| high_tibial_osteotomy | ship_after_fixes | 1 | 1 | 2 | 4 | 3 | 4 | 4 | 4 | haiku-5-5 | ai_draft |
| scaphoid_fracture_orif | ship_after_fixes | 1 | 0 | 2 | 3 | 3 | 4 | 4 | 4 | haiku-5-5 | ai_draft |
| acetabulum_fracture_orif_anterior | ship_after_fixes | 0 | 5 | 5 | 3 | 3 | 3 | 3 | 3 | haiku-5-5 | certified |
| humerus_im_nail | ship_after_fixes | 0 | 5 | 3 | 3 | 3 | 3 | 2 | 3 | haiku-5-5 | ai_draft |
| distal_humerus_fracture_orif | ship_after_fixes | 0 | 4 | 2 | 4 | 4 | 4 | 3 | 4 | haiku-5-5 | ai_draft |
| meniscus_repair | ship_after_fixes | 0 | 4 | 3 | 3 | 4 | 3 | 3 | 3 | haiku-5-5 | certified |
| cervical_laminectomy_fusion | ship_after_fixes | 0 | 3 | 2 | 4 | 4 | 4 | 3 | 4 | haiku-5-5 | ai_draft |
| hip_disarticulation | ship_after_fixes | 0 | 3 | 3 | 3 | 3 | 3 | 3 | 4 | haiku-5-5 | ai_draft |
| scfe_pinning | ship_after_fixes | 0 | 3 | 3 | 4 | 3 | 4 | 4 | 4 | haiku-5-5 | certified |
| subtrochanteric_femur_fracture_im_nail | ship_after_fixes | 0 | 3 | 2 | 4 | 4 | 4 | 3 | 4 | haiku-5-5 | ai_draft |
| tha_posterior | ship_after_fixes | 0 | 3 | 3 | 3 | 4 | 3 | 3 | 3 | haiku-5-5 | certified |
| acl_reconstruction | ship_after_fixes | 0 | 2 | 1 | 4 | 3 | 4 | 3 | 4 | opus-5-5 | certified |
| cubital_tunnel_release | ship_after_fixes | 0 | 2 | 1 | 4 | 4 | 4 | 4 | 4 | haiku-5-5 | ai_draft |
| ddh_surgery | ship_after_fixes | 0 | 2 | 5 | 3 | 4 | 3 | 3 | 4 | haiku-5-5 | ai_draft |
| femoral_neck_fracture_orif_young | ship_after_fixes | 0 | 2 | 3 | 4 | 4 | 4 | 4 | 4 | haiku-5-5 | ai_draft |
| flexor_tendon_repair | ship_after_fixes | 0 | 2 | 0 | 4 | 4 | 4 | 3 | 4 | haiku-5-5 | ai_draft |
| hip_arthroscopy | ship_after_fixes | 0 | 2 | 3 | 4 | 4 | 4 | 3 | 4 | haiku-5-5 | ai_draft |
| lateral_ankle_ligament_repair | ship_after_fixes | 0 | 2 | 3 | 3 | 4 | 4 | 3 | 3 | haiku-5-5 | certified |
| lateral_epicondylitis_release | ship_after_fixes | 0 | 2 | 2 | 4 | 4 | 4 | 3 | 5 | haiku-5-5 | ai_draft |
| mpfl_reconstruction | ship_after_fixes | 0 | 2 | 2 | 4 | 3 | 3 | 3 | 4 | haiku-5-5 | ai_draft |
| periprosthetic_hip_fracture_orif | ship_after_fixes | 0 | 2 | 1 | 4 | 4 | 4 | 4 | 4 | haiku-5-5 | ai_draft |
| perthes_disease_surgery | ship_after_fixes | 0 | 2 | 3 | 4 | 4 | 3 | 4 | 4 | haiku-5-5 | ai_draft |
| posterior_lumbar_decompression_fusion | ship_after_fixes | 0 | 2 | 3 | 4 | 3 | 3 | 3 | 4 | haiku-5-5 | certified |
| radial_head_fracture_orif | ship_after_fixes | 0 | 2 | 2 | 4 | 4 | 4 | 4 | 3 | haiku-5-5 | ai_draft |
| reverse_shoulder_arthroplasty | ship_after_fixes | 0 | 2 | 2 | 4 | 3 | 3 | 3 | 3 | haiku-5-5 | certified |
| revision_tka | ship_after_fixes | 0 | 2 | 5 | 3 | 4 | 4 | 3 | 3 | haiku-5-5 | ai_draft |
| acdf | ship_after_fixes | 0 | 1 | 5 | 4 | 4 | 4 | 4 | 4 | haiku-5-5 | ai_draft |
| acetabulum_fracture_orif_posterior | ship_after_fixes | 0 | 1 | 3 | 4 | 4 | 3 | 4 | 4 | haiku-5-5 | certified |
| achilles_tendon_repair | ship_after_fixes | 0 | 1 | 1 | 4 | 4 | 4 | 3 | 5 | haiku-5-5 | ai_draft |
| bimalleolar_ankle_orif | ship_after_fixes | 0 | 1 | 1 | 5 | 4 | 4 | 4 | 4 | opus-5-5 | ai_draft |
| boxers_fracture_orif | ship_after_fixes | 0 | 1 | 3 | 4 | 4 | 4 | 4 | 4 | haiku-5-5 | ai_draft |
| calcaneus_fracture_orif | ship_after_fixes | 0 | 1 | 2 | 4 | 4 | 4 | 3 | 5 | haiku-5-5 | ai_draft |
| cmc_arthroplasty | ship_after_fixes | 0 | 1 | 3 | 4 | 4 | 4 | 3 | 4 | haiku-5-5 | ai_draft |
| distal_radius_fracture_orif | ship_after_fixes | 0 | 1 | 3 | 4 | 4 | 4 | 4 | 4 | opus-5-5 | certified |
| elbow_arthroscopy | ship_after_fixes | 0 | 1 | 1 | 4 | 4 | 4 | 4 | 4 | haiku-5-5 | ai_draft |
| extensor_tendon_repair | ship_after_fixes | 0 | 1 | 2 | 4 | 4 | 4 | 3 | 4 | haiku-5-5 | ai_draft |
| femoral_shaft_fracture_orif | ship_after_fixes | 0 | 1 | 4 | 4 | 4 | 3 | 4 | 4 | haiku-5-5 | certified |
| hip_hemiarthroplasty | ship_after_fixes | 0 | 1 | 2 | 5 | 4 | 4 | 3 | 5 | opus-5-5 | certified |
| intertrochanteric_hip_fracture_orif | ship_after_fixes | 0 | 1 | 1 | 5 | 4 | 4 | 5 | 5 | opus-5-5 | ai_draft |
| lisfranc_orif | ship_after_fixes | 0 | 1 | 0 | 5 | 4 | 4 | 4 | 5 | haiku-5-5 | ai_draft |
| metacarpal_fracture_orif | ship_after_fixes | 0 | 1 | 1 | 4 | 4 | 4 | 3 | 4 | haiku-5-5 | ai_draft |
| patella_fracture_orif | ship_after_fixes | 0 | 1 | 3 | 4 | 4 | 4 | 4 | 4 | haiku-5-5 | ai_draft |
| periacetabular_osteotomy | ship_after_fixes | 0 | 1 | 2 | 4 | 4 | 4 | 4 | 4 | haiku-5-5 | ai_draft |
| quadriceps_tendon_repair | ship_after_fixes | 0 | 1 | 3 | 4 | 4 | 4 | 4 | 4 | haiku-5-5 | certified |
| revision_tha | ship_after_fixes | 0 | 1 | 4 | 4 | 4 | 4 | 3 | 4 | haiku-5-5 | ai_draft |
| rotator_cuff_repair | ship_after_fixes | 0 | 1 | 3 | 4 | 4 | 4 | 4 | 4 | opus-5-5 | ai_draft |
| supracondylar_humerus_fracture_pediatric | ship_after_fixes | 0 | 1 | 2 | 4 | 4 | 4 | 4 | 5 | opus-5-5 | certified |
| tha_anterior | ship_after_fixes | 0 | 1 | 2 | 5 | 4 | 3 | 4 | 4 | opus-5-5 | certified |
| tha_lateral | ship_after_fixes | 0 | 1 | 2 | 4 | 4 | 4 | 3 | 4 | haiku-5-5 | ai_draft |
| tibial_plateau_fracture_orif | ship_after_fixes | 0 | 1 | 3 | 4 | 5 | 4 | 4 | 4 | opus-5-5 | ai_draft |
| tka | ship_after_fixes | 0 | 1 | 4 | 4 | 4 | 4 | 4 | 4 | opus-5-5 | certified |
| total_shoulder_arthroplasty | ship_after_fixes | 0 | 1 | 4 | 4 | 4 | 3 | 3 | 4 | haiku-5-5 | certified |
| ankle_arthrodesis | ship | 0 | 0 | 0 | 5 | 5 | 4 | 4 | 5 | haiku-5-5 | ai_draft |
| ankle_fracture_orif | ship | 0 | 0 | 1 | 5 | 5 | 4 | 4 | 5 | opus-5-5 | ai_draft |
| both_bone_forearm_fracture_orif | ship | 0 | 0 | 2 | 5 | 5 | 5 | 4 | 5 | opus-5-5 | ai_draft |
| carpal_tunnel_release | ship | 0 | 0 | 0 | 5 | 5 | 5 | 5 | 5 | opus-5-5 | ai_draft |
| clavicle_fracture_orif | ship | 0 | 0 | 4 | 4 | 5 | 5 | 5 | 4 | opus-5-5 | ai_draft |
| distal_biceps_tenodesis_proximal | ship | 0 | 0 | 2 | 4 | 5 | 4 | 4 | 4 | haiku-5-5 | ai_draft |
| distal_femur_fracture_orif | ship | 0 | 0 | 2 | 5 | 5 | 4 | 4 | 5 | opus-5-5 | certified |
| distal_femur_periprosthetic_orif | ship | 0 | 0 | 4 | 4 | 5 | 4 | 4 | 4 | haiku-5-5 | ai_draft |
| fasciotomy_leg | ship | 0 | 0 | 1 | 5 | 5 | 4 | 5 | 5 | haiku-5-5 | ai_draft |
| femoral_shaft_im_nail | ship | 0 | 0 | 2 | 5 | 5 | 4 | 5 | 5 | opus-5-5 | ai_draft |
| galeazzi_fracture_orif | ship | 0 | 0 | 1 | 5 | 5 | 5 | 5 | 4 | haiku-5-5 | ai_draft |
| knee_arthroscopy | ship | 0 | 0 | 1 | 5 | 5 | 4 | 4 | 5 | haiku-5-5 | ai_draft |
| olecranon_fracture_orif | ship | 0 | 0 | 1 | 5 | 5 | 5 | 4 | 5 | opus-5-5 | ai_draft |
| partial_meniscectomy | ship | 0 | 0 | 3 | 4 | 5 | 4 | 4 | 4 | haiku-5-5 | ai_draft |
| patellar_tendon_repair | ship | 0 | 0 | 1 | 5 | 5 | 4 | 4 | 4 | haiku-5-5 | ai_draft |
| pilon_ankle_fracture_orif | ship | 0 | 0 | 2 | 4 | 5 | 4 | 4 | 4 | opus-5-5 | ai_draft |
| proximal_humerus_fracture_orif | ship | 0 | 0 | 1 | 5 | 5 | 4 | 5 | 4 | opus-5-5 | ai_draft |
| radial_shaft_fracture_orif | ship | 0 | 0 | 2 | 5 | 5 | 5 | 4 | 5 | haiku-5-5 | ai_draft |
| triceps_tendon_repair | ship | 0 | 0 | 0 | 5 | 5 | 4 | 4 | 5 | haiku-5-5 | ai_draft |
| trigger_finger_release | ship | 0 | 0 | 0 | 5 | 5 | 5 | 4 | 5 | haiku-5-5 | ai_draft |
| trimalleolar_ankle_orif | ship | 0 | 0 | 1 | 5 | 5 | 4 | 5 | 5 | opus-5-5 | ai_draft |
| ulnar_shaft_fracture_orif | ship | 0 | 0 | 1 | 5 | 5 | 4 | 5 | 5 | haiku-5-5 | ai_draft |
| wrist_arthroscopy_tfcc | ship | 0 | 0 | 2 | 5 | 5 | 4 | 4 | 5 | haiku-5-5 | ai_draft |
| wrist_ganglion_excision | ship | 0 | 0 | 2 | 5 | 5 | 4 | 4 | 5 | haiku-5-5 | ai_draft |

## Critical and major issues

### pelvis_ring_fracture_orif (rework)

Pelvic ring brief is contaminated with acetabular content: it names Kocher-Langenbeck for open SI reduction and checks iliosacral screws for hip joint penetration, while missing the bladder and the S1 foramen check. Variant routing sends APC injuries to anterior-only fixation and omits LC and anterior percutaneous options.

- **critical** (high) `variants[1].approach_name`: "Percutaneous iliosacral (open Kocher-Langenbeck if closed reduction fails)" Kocher-Langenbeck is a posterior acetabular approach and does not expose the SI joint or sacrum. Open posterior ring reduction is via a posterior paramedian approach over the SI joint/sacrum or an anterior approach to the SI joint (lateral ilioinguinal window). **Fix:** Percutaneous iliosacral screws; if closed reduction fails, open reduction via a posterior approach over the SI joint or an anterior approach through the lateral window.
- **major** (high) `common.approach.name`: "Anterior (Pfannenstiel, ilioinguinal or modified Stoppa) or posterior (Kocher-Langenbeck); choose per variant" Same error carried into the common approach, incision ('posterior to the greater trochanter for posterior column/wall'), intervals[2], decisions[2] and danger[3]; these describe acetabular fixation, not posterior ring fixation. **Fix:** Anterior (Pfannenstiel/Stoppa or ilioinguinal) for symphysis and rami; posterior paramedian approach over the SI joint/sacrum, or percutaneous iliosacral screws, for the posterior ring.
- **major** (high) `variants[1].critical_moments[2]`: "STEP: Confirm no intra-articular hardware on Judet views." Iliosacral screws do not approach the hip joint. The real must-do check is that the screw is outside the S1 foramen and spinal canal (outlet view) and has not exited the anterior sacrum (inlet view). **Fix:** STEP: Confirm final screw on inlet, outlet and lateral views. CHECK: Not in the S1 foramen or canal, not out the anterior ala or anterior sacral body.
- **major** (high) `variants[0].match_terms`: "symphysis, pubic, anterior, ramus, diastasis, apc, plate, pfannenstiel, stoppa, ilioinguinal" 'apc' and 'diastasis' route APC-III injuries (complete SI disruption) to the anterior-only variant, where posterior fixation would be missed. **Fix:** symphysis, pubic, ramus, diastasis, apc-ii, open book, pfannenstiel, symphyseal plate
- **major** (high) `variants[0].critical_moments[0]`: "Develop the retropubic space and expose the superior rami and symphysis." The bladder is the key structure at risk in the space of Retzius during symphyseal plating and is missing from all danger lists; no Foley or bladder-injury check. **Fix:** Foley in place. Develop the space of Retzius, pack the bladder away with a malleable retractor, and check for bladder injury before plating.
- Missing variants: Lateral compression LC-II crescent fracture-dislocation (open reduction, LC-II screws); Anterior ring percutaneous superior ramus screw, anterior external fixator or subcutaneous internal fixator (INFIX); Spinopelvic dissociation (U-type sacral fracture) needing lumbopelvic fixation

### tendon_transfer_hand (rework)

Tenets and opponensplasty basics are fine, but the radial-palsy variant mixes up PIN and high radial palsy, high median donor limits are missing, and the claw transfer routing is wrong. The most common transfer (EIP to EPL) and ulnar-palsy pinch transfers are absent.

- **critical** (high) `variants[1].your_case`: "Persistent PIN palsy over 12 months or after failed repair, with wrist, finger and thumb drop." PIN palsy spares ECRL (and usually ECRB), so there is no wrist drop, only finger and thumb drop with radial deviation on wrist extension. PT to ECRB is for high radial nerve palsy; doing it in PIN palsy is an unnecessary transfer. **Fix:** Persistent high radial nerve palsy over 12 months or after failed repair, with wrist, finger and thumb drop. In PIN palsy, omit PT to ECRB.
- **major** (high) `variants[1].match_terms`: "radial nerve, pin, posterior interosseous, wrist drop" Sends typed PIN palsy cases to a plan that includes PT to ECRB. **Fix:** radial nerve, high radial, radial palsy, wrist drop, humeral shaft radial nerve, finger drop, thumb extension
- **major** (high) `variants[0].decisions[0]`: "FDS ring vs EIP donor: FDS ring for the strongest synergistic pull; EIP when the index extensor is expendable with independent extension." The variant matches 'high median', but in high median palsy the FDS and PL are paralyzed and cannot be donors. The brief never says so. **Fix:** Low median: FDS ring or EIP. High median: FDS and PL are paralyzed, so use EIP (or ADM).
- **major** (high) `variants[2].approach_notes[2]`: "Route the FDS dorsally into the lateral band to assist PIP extension." Leaves out the key routing. The slip must pass through the lumbrical canal palmar to the deep transverse metacarpal ligament to flex the MCP. Dorsal routing would extend the MCP and worsen the claw. **Fix:** Route each FDS slip through the lumbrical canal, palmar to the deep transverse metacarpal ligament, into the radial lateral band.
- **major** (medium) `common.steps[1]`: "Establish the pulley so the line of pull runs toward the pisiform, per the variant route." This is opponensplasty-specific content in the COMMON block. The radial palsy and claw transfers have no pisiform pulley. **Fix:** Create a pulley only where the variant needs one (opponensplasty: toward the pisiform); otherwise keep a straight line of pull.
- Missing variants: EIP to EPL transfer for attritional EPL rupture; True PIN palsy (FCR or FCU to EDC, PL to EPL, no PT to ECRB); Ulnar palsy key pinch and index abduction (adductorplasty; EIP or APL to first dorsal interosseous); Simple claw (positive Bouvier): FDS lasso or MCP capsulodesis

### total_ankle_arthroplasty (rework)

The common section is mostly accurate, but the valgus variant teaches medial release, the opposite of the correct balancing, which could destabilize a deltoid-deficient ankle. There is no varus variant, and the subtalar arthrosis decision contradicts the indications.

- **critical** (high) `variants[1].critical_moments[1]`: "STEP: Medial soft-tissue release or deltoid assessment as needed." This is the wrong direction for a valgus, deltoid-insufficient ankle. The medial side is already lax, so medial release worsens instability. Valgus needs lateral release and medial reconstruction; medial (deltoid) release is for varus ankles. **Fix:** STEP: Release the tight lateral side (lateral gutter, consider fibular osteotomy) and reconstruct or augment the medial side (deltoid or spring ligament, medializing calcaneal osteotomy) as needed.
- **major** (high) `variants[1].approach_notes[0]`: "Plan soft-tissue balancing and possible medial release before final implant." Same directional error: a valgus ankle with deltoid insufficiency should not get a medial release. **Fix:** Plan lateral release and medial stabilization (deltoid or spring ligament reconstruction, medializing calcaneal osteotomy) before final implant. Document preop deformity.
- **major** (high) `variants[1].danger[0]`: "Medial malleolus and deltoid | when: During medial release or forced correction" Assumes a medial release that should not be done in the valgus ankle. **Fix:** Medial malleolus and residual deltoid | when: Tibial cut, gutter debridement or forced correction | protect: Pin the malleolus, preserve remaining deltoid, confirm on fluoroscopy.
- **major** (medium) `common.decisions[1]`: "Insufficient talar stock or pre-existing subtalar arthrosis: arthrodesis including the subtalar joint rather than TAA." Contradicts indication[1]. Adjacent hindfoot (subtalar) arthritis favors TAA to preserve ankle motion, with subtalar fusion added if needed. Only insufficient talar stock forces TTC arthrodesis. **Fix:** Insufficient talar stock or talar osteonecrosis: TTC arthrodesis. Subtalar arthrosis alone is not a contraindication; TAA can be combined with or staged with subtalar fusion.
- Missing variants: Varus ankle deformity (medial/deltoid release, lateral ligament reconstruction, possible calcaneal or supramalleolar osteotomy); Conversion of ankle arthrodesis to TAA (fibula intact)

### plantar_fasciitis_release (rework)

Release limits, fat pad and lateral column warnings are right, but the approach sends the resident into the Baxter nerve plane to reach the fascia, and both variants make nerve visualization a required step. Gastrocnemius recession, now a mainstream option, is missing.

- **critical** (medium) `common.approach.intervals[1]`: "Deep plane between abductor hallucis and quadratus plantae to reach the central band; Baxter nerve lies in this plane." Wrong interval. The plantar fascia is plantar (superficial) to abductor hallucis and FDB. The abductor-quadratus plane is the nerve's own plane, deep to the fascia, so going there to reach the fascia endangers the Baxter nerve. **Fix:** Stay plantar to abductor hallucis; retract it dorsally to expose the medial plantar fascia. The Baxter nerve lies deeper, between abductor and quadratus plantae.
- **major** (medium) `common.steps[4]`: "Find Baxter nerve in the abductor-quadratus plane before any fascial cut." Partial fasciotomy does not routinely require exposing the nerve, and dissecting for it adds risk. If decompression is intended, release the deep abductor fascia. **Fix:** Protect the Baxter nerve by staying superficial to the abductor; release the deep abductor hallucis fascia only if decompressing the nerve.
- **major** (medium) `variants[1].critical_moments[0]`: "Central band and Baxter nerve visible through the scope before any cut." Endoscopic plantar fasciotomy does not visualize the Baxter nerve. Safety comes from keeping the cannula on the fascia and limiting the medial release. **Fix:** Fascia visualized through the scope with the cannula against it before any cut; the nerve lies deeper and is protected, not seen.
- Missing variants: Gastrocnemius recession (isolated or combined) for recalcitrant plantar fasciitis with gastrocnemius contracture; Partial plantar fascia release combined with Baxter nerve (first branch of lateral plantar nerve) decompression

### humeral_shaft_fracture_orif (rework)

The variant structure is inverted: distal-third and Holstein-Lewis fractures are routed to anterolateral plating, and the standard proximal or midshaft anterolateral case is missing. Posterior-approach setup and dangers (ulnar nerve) are incomplete, though the radial nerve teaching is otherwise sound.

- **major** (high) `common.decisions[1]`: "Anterolateral for distal fractures and radial nerve exploration. Posterior for direct groove access or posterior plating." This is inverted. The anterolateral approach is standard for proximal and middle-third fractures. Posterior (triceps-split or paratricipital) plating is preferred for distal-third fractures because the flat posterior surface takes a plate down to the olecranon fossa. **Fix:** Anterolateral for proximal and middle-third fractures. Posterior for distal-third and Holstein-Lewis fractures, where the flat posterior surface takes a plate to the olecranon fossa.
- **major** (high) `variants[0].your_case`: "Distal or Holstein-Lewis fracture, radial nerve exploration, or open fracture needing nerve access." The default anterolateral variant is built around distal-third fractures. The usual anterolateral case, a proximal or midshaft fracture, is not represented anywhere. **Fix:** Proximal or middle-third shaft fracture plated anterolaterally through a brachialis split, extensile proximally into the deltopectoral interval.
- **major** (high) `variants[0].match_terms`: "distal, holstein-lewis, distal third" These terms send typed distal-third and Holstein-Lewis cases to anterolateral plating. Those cases belong to the posterior variant, whose match_terms lack them. **Fix:** anterolateral, brachialis, proximal third, middle third, midshaft, anterior plate, deltopectoral extension (move distal, distal third, holstein-lewis to the posterior variant)
- **major** (medium) `common.setup[2]`: "Supine with the arm on a hand table, draped free for full humeral access." Common setup is meant to be true for every variant, but the posterior variant needs lateral decubitus or prone positioning. **Fix:** Anterolateral: supine with the arm on a hand table. Posterior: lateral decubitus or prone with the arm over a bolster. Drape the arm free.
- **major** (medium) `variants[1].danger[0]`: "Radial nerve in spiral groove" The posterior approach danger list omits the ulnar nerve, which runs medially and pierces the medial septum distally. It also omits the axillary nerve and posterior circumflex vessels at the proximal limit of the split. **Fix:** Ulnar nerve | when: Medial distal dissection and medial head elevation | protect: Identify it along the medial septum before medial retraction. Proximal limit: axillary nerve.
- Missing variants: Anterolateral plating of a proximal or middle-third shaft fracture (brachialis split, extensile to deltopectoral): the true default case

### tibial_shaft_fracture_orif (rework)

Generic brief that duplicates the IM-nail slug as its default yet omits guidewire, reaming and interlocking steps and gives an ambiguous start point. The open-fracture variant routes open shaft fractures to anterolateral plating and never mentions debridement, so the variant structure needs rework.

- **major** (medium) `variants[0].critical_moments[0]`: "AP: 3 mm medial to crest in line with canal" Ambiguous and misleading start point; 'medial to crest' can be read as medial to the tibial crest, which is the medial start that causes valgus. The AP landmark is the medial aspect of the lateral tibial spine. **Fix:** AP: just medial to the lateral tibial spine, in line with the canal; lateral: at the anterior edge of the articular margin.
- **major** (high) `variants[0].plan`: "Reamed intramedullary nail through a semi-extended suprapatellar entry, with reduction and rotation checked before reaming." The nailing variant never covers the ball-tip guidewire centred distally, reaming to chatter, nail sizing, or proximal/distal interlocking (static vs dynamic, perfect circles), nor the screw-related nerve and vessel risks. **Fix:** Ball-tip wire centred in the distal fragment, ream to chatter, nail 1-1.5 mm under the last reamer, lock distally with perfect circles, backslap, then lock proximally.
- **major** (high) `variants[2].match_terms`: "open, open fracture, medial wound, compromised skin, anterolateral, lateral plate, grade iii, contused" Routes every typed open tibial shaft fracture to anterolateral plating; the standard for open shaft fractures is I&D plus IM nailing (or staged ex-fix), with plating reserved for selected metaphyseal patterns. **Fix:** Restrict to 'compromised medial skin, distal-third plate' terms; route 'open', 'open fracture' and 'grade iii' to an I&D plus IM nail variant.
- **major** (high) `variants[2].plan`: "Anterolateral window with plate or fixation; antibiotics first; close skin and subcutaneous tissue only, leaving fascia open." An open-fracture variant with no irrigation and debridement step, no tetanus and no wound-management plan omits the core of open fracture care. **Fix:** Antibiotics and tetanus on arrival; formal irrigation and debridement of the wound first; then stabilize (nail preferred, plate or ex-fix per soft tissue); plan wound closure or coverage.
- Missing variants: Open tibial shaft fracture: irrigation and debridement plus IM nail (or staged ex-fix)

### monteggia_fracture_orif (rework)

Ulna-first principles and PIN and LUCL dangers are correct. The irreducible-head pathway wrongly ends in radial neck osteotomy and omits annular ligament interposition, and there is no variant for the common adult Monteggia with a radial head or coronoid fracture.

- **major** (high) `common.must_know[3]`: "If the radial head stays unstable after ulnar fixation, revise the ulna before any radial neck osteotomy." In an acute Monteggia, a head that will not reduce after an anatomic ulna is usually blocked by the interposed annular ligament or capsule and needs open reduction. Radial neck osteotomy is a chronic or pediatric salvage, not an acute step. **Fix:** If the radial head stays out after ulnar fixation, first recheck the ulnar reduction; if it is anatomic, open-reduce through Kocher and clear the interposed annular ligament.
- **major** (high) `common.oral_questions[2]`: "Radial neck osteotomy is last resort." The expected oral-board answer, annular ligament interposition, is missing. Offering radial neck osteotomy for an acute injury is misleading. variants[1].decisions[0] repeats it. **Fix:** Recheck the ulna first. If it is anatomic, the annular ligament or capsule is usually interposed: open Kocher reduction, extract and repair the annular ligament.
- **major** (medium) `common.setup[0]`: "rule out associated injuries: radial head fracture, olecranon extension, DRUJ injury (Essex-Lopresti)." The brief notes a radial head fracture but has no plan for the most common adult pattern: posterior Monteggia with radial head and/or coronoid fracture and LCL injury. That pattern changes the operation. **Fix:** Rule out radial head and coronoid fractures, olecranon extension and LCL injury; Bado II with a head fracture needs head fixation or replacement plus LCL repair.
- Missing variants: Posterior (Bado II / Jupiter IIA) Monteggia with radial head and/or coronoid fracture: dorsal proximal ulna plate, radial head ORIF or arthroplasty, coronoid fixation, LCL repair

### posterior_spinal_fusion_scoliosis (rework)

Common technique, neuromonitoring response and safety content are good. Variant structure needs rework: double major is misrouted, Lenke 5 and neuromuscular variants are missing, and the immature-spine variant rests on outdated crankshaft teaching.

- **major** (high) `variants[0].your_case`: "Typical right thoracic or double major curve." Double major is Lenke 3: the structural lumbar curve is fused, LIV usually L3 or L4. Lenke 2 is double thoracic. The touched-vertebra LIV rule does not apply to double major. **Fix:** Typical right main thoracic (Lenke 1) or double thoracic (Lenke 2) curve. Double major (Lenke 3) fuses both curves, LIV usually L3 or L4.
- **major** (medium) `variants[1].plan`: "Thoracic-only fusion; LIV in the thoracic spine. Preserve lumbar mobile segments." Omits the key selective-fusion rule: do not overcorrect the thoracic curve beyond what the unfused lumbar curve can follow, or coronal decompensation results. LIV is often T12-L1. **Fix:** Thoracic-only fusion, LIV usually T11-L1. Do not overcorrect the thoracic curve beyond the lumbar curve's spontaneous correction, or the trunk decompensates.
- **major** (medium) `variants[2].critical_moments[1]`: "Posterior-only fusion in a growing spine. Consequence: progressive rotation and deformity." Outdated: segmental pedicle screw constructs control the anterior column and crankshaft is now rare; posterior-only fusion is standard even at Risser 0. **Fix:** MISTAKE: Hook or hybrid constructs in a very immature spine risk crankshaft; segmental pedicle screws largely prevent it, so anterior fusion is rarely needed.
- Missing variants: Lenke 5 thoracolumbar/lumbar curve (selective lumbar fusion, LIV L3 or L4); Lenke 3/6 double major (fuse both curves, LIV L3 or L4); Neuromuscular scoliosis with fusion to pelvis (S2AI or iliac fixation)

### shoulder_arthroscopy (rework)

Content within the cuff, SLAP and decompression variants is accurate. Instability is a core shoulder arthroscopy case with no variant, and 'labral tear' misroutes to SLAP repair.

- **major** (high) `common.indication[0]`: "Shoulder arthroscopy covers cuff disease, instability, labral and biceps pathology, loose bodies and septic-joint washout." Instability is listed, but there is no Bankart/capsulolabral repair variant. It is among the most common shoulder arthroscopies and changes positioning, portals, anchor sites and axillary nerve risk. **Fix:** Add an anterior instability (Bankart) variant: anteroinferior anchors at 3-6 o'clock, 5 o'clock portal caution, axillary nerve risk with inferior capsular plication.
- **major** (high) `variants[1].match_terms`: "slap, type ii slap, slap repair, biceps anchor, superior labrum, labral tear, biceps anchor detached" 'labral tear' routes Bankart and posterior labral cases to the SLAP variant, which gives wrong anchor positions and the age-based debride-or-tenodese logic. **Fix:** Remove 'labral tear'; route anterior or posterior labral tears to an instability variant.
- Missing variants: Anterior instability: arthroscopic Bankart repair; Adhesive capsulitis: arthroscopic capsular release; Distal clavicle excision / isolated biceps tenodesis

### distal_biceps_tendon_repair (ship_after_fixes)

Good approach, nerve and fixation content, but it repeatedly names the ulnar tuberosity instead of the radial tuberosity as the insertion. Chronic graft reconstruction is not covered.

- **critical** (high) `common.plan`: "Anatomic reattachment of the ruptured distal biceps to the ulnar tuberosity" The biceps inserts on the radial tuberosity (its ulnar aspect). The ulnar tuberosity is the brachialis insertion. **Fix:** Anatomic reattachment of the ruptured distal biceps to the ulnar aspect of the radial tuberosity
- **critical** (high) `variants[0].critical_moments[1]`: "Dock the tendon on the ulnar tuberosity with forearm supinated and elbow flexed." Wrong bone in the key operative step; the tendon docks on the radial tuberosity, ulnar side. **Fix:** Dock the tendon on the ulnar aspect of the radial tuberosity with forearm supinated and elbow flexed.
- **major** (high) `common.must_know[5]`: "mentally verify tendon docking on ulnar tuberosity." Same anatomic error in a must-know fact a resident may repeat when pimped. **Fix:** verify tendon docking on the ulnar aspect of the radial tuberosity.
- Missing variants: Chronic retracted rupture needing graft reconstruction (e.g., Achilles or hamstring allograft)

### dupuytren_fasciectomy (ship_after_fixes)

Good thresholds, cord anatomy and closure options, but the spiral-cord nerve position is reversed in two key safety lines. These must be corrected before a resident uses it.

- **critical** (high) `common.danger[1]`: "Expect the bundle lateral and deep to the spiral cord distal to the MCP; verify its position before cutting." Backwards, and it contradicts danger[0]. The spiral cord pulls the neurovascular bundle toward the midline, superficial (palmar) and proximal. Expecting it lateral and deep invites cutting the nerve. **Fix:** Expect the spiral cord to pull the bundle midline, superficial and proximal near the palmodigital junction; verify its position before cutting.
- **critical** (high) `variants[0].critical_moments[1]`: "Bundle lies lateral and deep to the cord distal to the MCP; confirm before cutting." Same reversed anatomy in the key safety CHECK. The bundle is displaced midline and superficial to the spiral cord. **Fix:** CHECK: Bundle is displaced midline and superficial by the spiral cord near the palmodigital junction; trace it before cutting.
- **major** (medium) `common.approach.intervals[0]`: "Develop the plane with blunt subcutaneous dissection centrally over the phalanx to avoid the neurovascular bundles." When there is a spiral cord, the bundle has been pulled to the midline just under the skin, so central dissection is not safe from it. **Fix:** Raise full-thickness flaps carefully; a spiral cord can pull the bundle midline and superficial, so trace it from proximal normal tissue first.

### hallux_valgus_correction (ship_after_fixes)

The default chevron variant describes medial head translation with a lateral hinge, which is the opposite of the correct technique. It also misstates the commonest cause of hallux varus. The rest is sound.

- **critical** (high) `variants[0].critical_moments[0]`: "Make the chevron osteotomy and translate the head medially, leaving a lateral hinge." Wrong direction and wrong osteotomy type. The chevron is a complete osteotomy, and the capital fragment is translated laterally to reduce the IMA. Medial translation worsens the deformity. **Fix:** Complete the chevron osteotomy and translate the capital fragment laterally (about 3-5 mm, up to ~50% of width), then fix it.
- **major** (high) `variants[0].approach_notes[0]`: "Make the chevron cut at the distal first metatarsal through the medial incision; keep a lateral hinge." A distal chevron has no hinge. It is a complete cut so the head can shift laterally. **Fix:** Make a complete apex-distal chevron cut at the distal first metatarsal through the medial incision, then shift the head laterally.
- **major** (medium) `common.must_know[5]`: "fibular sesamoid excision is most common." The classic most common cause of iatrogenic hallux varus is excessive medial eminence resection, often with overcorrection or overplication, not fibular sesamoidectomy. **Fix:** excessive medial eminence resection is classically the most common cause.
- Missing variants: First MTP arthrodesis (severe deformity, MTP arthritis, inflammatory arthritis, revision); Akin proximal phalanx osteotomy adjunct for hallux valgus interphalangeus

### tibial_shaft_im_nail (ship_after_fixes)

Strong technical brief (start point, reaming, locking sequence, blocking screws, posterior malleolus check), but it labels first web-space numbness and EHL weakness as neurapraxia instead of compartment syndrome. It also never tells the resident to check rotation before locking.

- **critical** (high) `common.postop.red_flags[1]`: "New EHL weakness or first webspace numbness: deep peroneal neurapraxia." First web-space numbness and EHL weakness after tibial nailing are early signs of anterior compartment syndrome; labelling them neurapraxia invites a missed compartment syndrome. **Fix:** New EHL weakness or first web-space numbness: assume anterior compartment syndrome until proven otherwise; examine, measure pressures, and call the attending now.
- **major** (medium) `common.oral_questions[5]`: "Peroneal neurapraxia of the deep peroneal branch, which interlocking screw placement can cause." The board answer must lead with anterior compartment syndrome; screw injury or traction neurapraxia is a diagnosis of exclusion. The same framing appears in common.danger[0]. **Fix:** Anterior compartment syndrome until proven otherwise; once excluded, deep peroneal injury from an interlocking screw or traction neurapraxia.
- **major** (high) `common.steps[7]`: "Lock distal then proximal: Lock distally freehand with perfect circles." There is no rotation check anywhere in the steps or critical moments; malrotation (usually external) is one of the most common nailing errors. **Fix:** Before locking, confirm rotation against the contralateral leg (foot position, cortical widths); then lock distally freehand with perfect circles.

### high_tibial_osteotomy (ship_after_fixes)

Accurate opening-wedge HTO brief with good guidewire, hinge, slope and patella baja teaching. The closing-wedge variant puts the fibular osteotomy at the peroneal nerve level, and the varus over 10 degrees contraindication needs correcting.

- **critical** (medium) `variants[1].approach_notes[1]`: "Fibular osteotomy at the level of the planned wedge allows the lateral wedge to close." The wedge level is the fibular head and neck, where the common peroneal nerve wraps. Cutting the fibula there risks foot drop. Standard options are a fibular shaft osteotomy at the mid-distal third (about 15 cm or more below the head) or PTFJ release or fibular head resection. **Fix:** Release the fibula through a separate fibular shaft osteotomy at the middle-distal third (about 15 cm below the head) or by PTFJ disruption, never at the fibular neck.
- **major** (medium) `common.must_know[3]`: "Varus over 10 degrees is a contraindication (board fact)." This appears to borrow the UKA fixed-varus cutoff. The usual HTO board answer is that a needed correction over about 15-20 degrees is a contraindication, and the same error is repeated in oral_questions[1]. **Fix:** A planned correction over about 15-20 degrees is a contraindication (consider double-level osteotomy). Varus thrust and lateral tibial subluxation over 1 cm are also contraindications.

### scaphoid_fracture_orif (ship_after_fixes)

Sound indications, blood supply, screw position and approach teaching. The humpback reduction maneuver is described backwards and must be fixed before release.

- **critical** (high) `common.steps[2]`: "correct humpback by extending the proximal pole with the lunate and flexing the distal pole." Backwards. In humpback, the proximal pole is already extended with the lunate (DISI) and the distal pole flexed. Doing this makes the deformity worse. **Fix:** Correct humpback by flexing the proximal pole and lunate (radiolunate pin if needed) and extending the distal pole, then graft the volar defect.
- Missing variants: Dorsal percutaneous antegrade screw for nondisplaced or minimally displaced waist fracture (Slade)

### acetabulum_fracture_orif_anterior (ship_after_fixes)

Solid ilioinguinal brief with sound window anatomy and corona mortis guidance, but it wrongly names femoral nerve palsy the most common nerve injury, mis-defines the both-column fracture, and omits the external iliac vessels and an intra-articular screw check. Fixable with line edits.

- **major** (high) `common.must_know[1]`: "Femoral nerve palsy is the most common neuropraxia, from medial retraction in the middle window" LFCN injury is the most common nerve complication of the ilioinguinal approach (roughly 10-25%); femoral nerve palsy is uncommon. Classic pimp question answered wrongly. **Fix:** LFCN injury is the most common nerve complication of the ilioinguinal approach; femoral nerve palsy is uncommon and comes from prolonged iliopsoas retraction in the middle window.
- **major** (high) `variants[1].your_case`: "Both anterior and posterior columns fractured; hemipelvis disconnected from the sacrum." In a both-column fracture the articular segments are detached from the intact posterior ilium, which stays attached to the sacrum through the SI joint. The hemipelvis is not disconnected from the sacrum; that describes a ring injury. **Fix:** Both columns fractured; no articular segment remains attached to the intact posterior ilium and sacrum (floating acetabulum). Spur sign on obturator oblique.
- **major** (high) `variants[1].approach_notes[1]`: "Both-column fractures lose the sacral connection; column reduction needs stable, broad exposure." Same error: the posterior ilium keeps its SI connection; it is the acetabular dome and columns that lose continuity with the axial skeleton. **Fix:** In both-column fractures the whole articular surface is detached from the intact ilium; reduce from the iliac crest down to the columns, building the acetabulum back onto the intact ilium.
- **major** (high) `common.steps[7]`: "Fix with plate along the anterior column and iliac fossa. Check screw paths on iliac oblique inlet view." No check for intra-articular screw penetration. Periarticular screws over the acetabulum must be confirmed extra-articular on AP and both Judet views (live rotation); a single inlet view is insufficient. **Fix:** Fix with a pelvic brim plate. Confirm every periarticular screw is extra-articular on AP, obturator and iliac oblique views, rolling the beam through the joint.
- **major** (high) `common.steps[3]`: "Develop between iliopsoas and femoral vessels. Retract with limited force and for limited time." External iliac artery and vein (with lymphatics) are retracted throughout the middle and medial windows and are at real risk of laceration or thrombosis, but are missing from the danger list and have no pulse check. **Fix:** Divide iliopectineal fascia to separate iliopsoas/femoral nerve from external iliac vessels. Keep vessels and lymphatics in their sheath; check distal pulses after prolonged retraction and at closure.
- Missing variants: Anterior column-posterior hemitransverse (often elderly with quadrilateral plate/medial wall displacement; ilioinguinal or AIP/Stoppa with infrapectineal buttress)

### humerus_im_nail (ship_after_fixes)

The antegrade default is largely correct, but it omits the axillary nerve risk from proximal locking screws and wrongly says to avoid AP distal screws. The retrograde variant has the wrong entry point and locking-end logic, and the beach-chair and supraspinatus common content does not apply to it.

- **major** (high) `common.danger[3]`: "Deltoid split extended too far; nerve runs on the deep deltoid." This omits the classic antegrade-nail axillary nerve risk: lateral-to-medial proximal locking screws. common.steps[5] also places proximal screws through the jig with no blunt dissection or sleeve. **Fix:** Axillary nerve | when: Deltoid split over 5 cm and lateral-to-medial proximal locking screws | protect: Split 5 cm or less; spread bluntly to bone and sleeve proximal screws.
- **major** (medium) `common.danger[1]`: "Dissect to bone before placing distal screws. Avoid anterior-to-posterior trajectories." Anterior-to-posterior distal locking is standard for many humeral nails. The rule is a small open approach with blunt dissection to bone, not avoiding AP screws. variants[0].critical_moments[2] repeats this as a mistake. **Fix:** For AP distal screws, make a small open incision, split brachialis bluntly to bone, protect the musculocutaneous nerve, and drill through a sleeve.
- **major** (medium) `common.setup[1]`: "Beach-chair position, arm draped free." Common setup, approach, entry and supraspinatus repair are written for antegrade nailing only. They are not true for the retrograde variant, which is done prone or lateral through a posterior elbow approach. **Fix:** Antegrade: beach-chair, arm draped free. Retrograde: prone or lateral with the arm over a bolster and the elbow flexed.
- **major** (medium) `variants[1].critical_moments[0]`: "Entry in the olecranon fossa, collinear with the canal before reaming." The standard retrograde entry is in the posterior distal humeral cortex, about 2-2.5 cm proximal to the olecranon fossa, not in the fossa itself. Entering too distally raises supracondylar fracture risk. **Fix:** STEP: Open an oval entry in the posterior cortex about 2 cm proximal to the olecranon fossa, collinear with the canal, before reaming.
- **major** (medium) `variants[1].critical_moments[2]`: "Place distal locks freehand, blunt to bone." In retrograde nailing the elbow-end locks go through the jig. The freehand locks are at the shoulder end, where the axillary nerve and biceps tendon are at risk, not the radial nerve. **Fix:** STEP: Place shoulder-end locks freehand, blunt to bone. | MISTAKE: Lateral screws injure the axillary nerve; anterior screws the biceps tendon.

### distal_humerus_fracture_orif (ship_after_fixes)

The core dual-plate principles, ulnar nerve handling, osteotomy technique and dangers are correct. Variant routing needs fixing: C3 goes to paratricipital, coronal shear fractures go to single-column plating, and low supracondylar fractures are given one plate.

- **major** (medium) `variants[0].match_terms`: "c1, c2, c3" This routes C3 (multifragmentary articular) fractures to the paratricipital default. C3 and most complex C2 fractures need olecranon osteotomy to see the joint. **Fix:** bicolumnar, c1, c2, simple articular, complete articular, paratricipital, dual plate, t fracture, y fracture (move c3 and articular comminution to the osteotomy variant)
- **major** (medium) `common.decisions[2]`: "switch to olecranon osteotomy if anterior comminution or poor articular view" The standard trigger for osteotomy is articular comminution (C3) or a coronal-plane articular fragment, not 'anterior comminution'. variants[1] repeats the same criterion. **Fix:** Paratricipital for extra-articular and simple articular (C1) fractures. Olecranon osteotomy for articular comminution (C3) or when the articular surface cannot be seen.
- **major** (high) `variants[2].match_terms`: "capitellum, trochlea" This routes coronal shear capitellum and trochlea fractures to single-column paratricipital plating. Those fractures need a lateral approach with anterior-to-posterior headless screws, with or without a posterior buttress. **Fix:** single column, milch, extra-articular, extraarticular, ao a, ao b, partial articular, lateral column, medial column (remove capitellum and trochlea)
- **major** (medium) `variants[2].your_case`: "Single-column or extra-articular fracture, or simple partial articular fracture, fixed with one plate through a paratricipital approach." Low extra-articular supracondylar fractures (AO 13-A2/A3) generally still need dual-column plating. One plate suits single-column or partial articular fractures, or higher extra-articular patterns. **Fix:** Single-column (Milch) or partial articular fracture fixed with one column plate. Low extra-articular supracondylar fractures still get a plate on each column.
- Missing variants: Coronal shear capitellum/trochlea fracture: lateral (Kocher or extensile lateral) approach, anterior-to-posterior headless compression screws, with or without a posterior buttress plate

### meniscus_repair (ship_after_fixes)

Sound on zones, nerves at risk and root biology, but the technique-by-location mapping is reversed and 'ramp' misroutes to root repair. Fix the device pairing and peroneal nerve guidance before release.

- **major** (medium) `common.decisions[1]`: "Inside-out is standard for posterior horn and bucket-handle tears; all-inside suits smaller, accessible tears." Location-to-technique mapping is muddled: all-inside devices are the usual choice for posterior horn tears, inside-out the gold standard for body/mid-third and bucket-handle tears, outside-in for anterior horn. **Fix:** Inside-out is the gold standard, best for body and bucket-handle tears; all-inside suits posterior horn tears; outside-in suits anterior horn tears.
- **major** (medium) `variants[0].plan`: "Repair the medial tear with all-inside for accessible body tears, or inside-out through a posteromedial safety incision for posterior horn or bucket-handle tears." Reverses the usual pairing: all-inside devices reach the posterior horn best, while body tears are the classic inside-out indication. Same error in must_know[4] and variants[0].decisions[0]. **Fix:** Repair with all-inside for posterior horn tears, or inside-out through a posteromedial safety incision for body and bucket-handle tears.
- **major** (high) `variants[2].match_terms`: "root, posterior root, medial root, root tear, extrusion, root repair, ramp" Ramp lesions are meniscocapsular separations of the medial posterior horn repaired with a suture hook via a posteromedial portal, not root tears; 'ramp' routes them to transtibial root fixation. **Fix:** Remove 'ramp' from root match_terms; route ramp lesions to the medial posterior horn variant or a dedicated ramp variant.
- **major** (medium) `variants[1].critical_moments[0]`: "Identify the common peroneal nerve posterior and lateral to the fibular head before posterolateral dissection." The posterolateral safety approach protects the peroneal nerve by staying anterior to the biceps femoris; routine exposure of the nerve is not done, and the nerve lies posteromedial to the biceps, wrapping the fibular neck. **Fix:** Stay anterior to the biceps femoris; the peroneal nerve lies posterior and medial to it. Place the retractor between lateral gastrocnemius and capsule.
- Missing variants: Ramp lesion (medial meniscocapsular separation) repair; Lateral meniscus posterior root tear (often with ACL tear)

### cervical_laminectomy_fusion (ship_after_fixes)

Common content on laminectomy-fusion, C5 palsy and alignment is sound. The upper-cervical variant conflates C2 extension with C1 fixation, has over-broad match terms and lacks the key C1 dangers.

- **major** (medium) `variants[1].plan`: "Extend fixation to C1-C2 when the construct needs upper cervical fixation, using a C1 lateral mass and C2 pars/pedicle or laminar screws." Conflates the common extension to C2 (cranial anchor or C2-3 stenosis) with C1 inclusion, which is rare in myelopathy and sacrifices about half of neck rotation. **Fix:** Usually extend only to C2 (pars, pedicle or laminar screw) for a strong cranial anchor; include C1 only for C1-C2 pathology or instability.
- **major** (medium) `variants[1].match_terms`: "c1, c2, c1-c2, upper cervical, occiput, extension to c2" "c2" and "extension to c2" send routine C2-C7 constructs to a variant planning C1 screws; "occiput" sends occipitocervical fusion to a variant with no occiput content. **Fix:** c1-c2, atlantoaxial, c1 lateral mass, upper cervical to c1 (route C2-only extension separately; remove occiput)
- **major** (medium) `variants[1].danger[0]`: "C1 lateral mass or C2 pars screw trajectory outside the safe corridor." Omits the classic C1 hazards: brisk C1-C2 venous plexus bleeding, the C2 root over the C1 entry point, and the ICA anterior to C1 with long bicortical screws. **Fix:** Also: the C1-C2 venous plexus bleeds briskly, the C2 root crosses the C1 entry, and the ICA lies anterior to C1; avoid overlong bicortical C1 screws.
- Missing variants: Extension across the cervicothoracic junction to T1-T2 with C7/T1 pedicle screws; Extension to C2 only (C2 pars, pedicle or laminar anchor) without C1

### hip_disarticulation (ship_after_fixes)

Sound vascular, nerve and muscle sequence with correct MFCA and gluteal flap teaching. The PJI salvage pathway (arthrodesis instead of Girdlestone), LFCN handling and the trauma closure plan need correcting.

- **major** (high) `common.indication[0]`: "Last-resort salvage for recurrent hip periprosthetic infection that repeatedly fails treatment, after options such as arthrodesis." Hip arthrodesis is not a realistic salvage for recurrent hip PJI. The standard step before disarticulation is resection arthroplasty (Girdlestone). The same error repeats in variants[1].your_case and decisions[0]. **Fix:** Last-resort salvage for recurrent hip PJI that fails repeated debridement, staged revision and resection arthroplasty (Girdlestone), or with life-threatening sepsis.
- **major** (medium) `common.danger[2]`: "Lateral femoral cutaneous nerve | when: Near anterior incision, about 10-15 mm medial to ASIS. | protect: Identify early and retract; avoid sectioning during flap raise." In a hip disarticulation the LFCN territory is removed. The nerve should be identified, put under traction and cut sharply so it retracts, as with the other nerves, not preserved; preserving it leaves a superficial neuroma risk. **Fix:** Lateral femoral cutaneous nerve | when: anterior limb of the incision near the ASIS | protect: identify, place under gentle traction and transect sharply so the end retracts away from the scar.
- **major** (medium) `variants[0].plan`: "Disarticulate through damaged tissue with early proximal femoral control and a flap viability check before closure." Implies primary closure. Traumatic disarticulations through a contaminated zone of injury are usually debrided and left open or temporarily closed (NPWT), with planned second look and delayed closure. Atypical flaps are often needed. **Fix:** Disarticulate with early proximal femoral control, debride to viable tissue, and leave open or under NPWT for planned second-look debridement and delayed closure with the best available flap.
- Missing variants: Necrotizing soft-tissue infection or sepsis: emergent open (guillotine-style) disarticulation with staged closure; Paraplegic patient with nonhealing ischial or trochanteric pressure ulcers and femoral osteomyelitis (often a total-thigh flap)

### scfe_pinning (ship_after_fixes)

Pinning technique, stability definition and perfusion content are accurate. Weight-bearing lines misapply a nonoperative statement, and the Dunn variant omits callus resection and neck shortening.

- **major** (medium) `common.postop.weight_bearing`: "Not specified in evidence; toe-touch is not recommended as initial management of SCFE." Misapplies a statement about nonoperative treatment. After in situ pinning, protected weight bearing on crutches is standard; the line implies the opposite. **Fix:** Stable slip: crutches, touch-down to partial weight bearing about 4-6 weeks, then advance. No running or contact sports until the physis closes.
- **major** (medium) `variants[1].weight_bearing`: "Not in evidence; toe-touch is not recommended as initial management, so confirm weight bearing with attending." For an unstable slip, protected (touch-down) weight bearing for about 6-8 weeks is standard; the line discourages the protection these hips need. **Fix:** Unstable slip: touch-down weight bearing on crutches for about 6-8 weeks, then advance per radiographs and attending.
- **major** (medium) `variants[2].critical_moments[2]`: "Develop retinacular flap and realign under direct vision without forced reduction." Omits the key modified Dunn step: resect posterior metaphyseal callus and slightly shorten the neck so realignment does not stretch the retinacular vessels. **Fix:** STEP: Develop the retinacular flap, resect posterior callus and slightly shorten the neck, then realign the epiphysis without tension on the retinaculum.

### subtrochanteric_femur_fracture_im_nail (ship_after_fixes)

Good subtrochanteric brief with correct deforming forces, reduction manoeuvres, start point and atypical-fracture content. Fix the reversed straight-nail/piriformis varus statement, make long nails the rule, and stop routing metastatic pathologic fractures to the bisphosphonate variant.

- **major** (medium) `variants[0].approach_notes[1]`: "Piriformis entry with a straight nail pushes the fracture into varus; trochanteric nails have a proximal lateral bend." Backwards. A straight nail is designed for the collinear piriformis portal; varus (and medial comminution) results from passing a straight nail through a lateral or trochanteric start. Trochanteric nails carry the proximal valgus bend to compensate. **Fix:** A straight nail through a trochanteric or lateral start drives varus; use a trochanteric nail with a proximal lateral bend, or a straight nail only through the piriformis fossa.
- **major** (medium) `variants[0].decisions[0]`: "Long nail for extension?: If the fracture extends distally, choose a long nail; its longer lever arm resists displacement." Implies a short nail is acceptable for a subtrochanteric fracture. Standard is a long cephalomedullary nail for all subtrochanteric fractures; a short nail ends near the fracture and risks stress-riser fracture and failure (common.decisions[0] has the same framing). **Fix:** Always use a long, statically locked cephalomedullary nail for a subtrochanteric fracture; a short nail ends too close to the fracture and fails.
- **major** (high) `variants[1].match_terms`: "atypical, bisphosphonate, black line, impending, prophylactic, pathologic, whole femur, thigh pain" 'pathologic' routes a metastatic or tumour subtrochanteric fracture to the bisphosphonate variant. Metastatic lesions need staging, biopsy if no known primary, consideration of embolization (renal/thyroid) and possibly endoprosthesis; none is covered. **Fix:** atypical, bisphosphonate, black line, impending atypical, prodromal thigh pain, lateral cortical beaking
- Missing variants: Pathologic (metastatic or tumour) subtrochanteric fracture: staging, biopsy if no known primary, preop embolization for renal/thyroid, long CMN versus proximal femoral replacement

### tha_posterior (ship_after_fixes)

Sciatic nerve protection and posterior repair are well covered, but the brief gives the inferior gluteal bundle as the quadratus femoris danger instead of the MFCA. Implantation, cup targets and stability testing are left as "standard technique".

- **major** (high) `common.danger[1]`: "Inferior gluteal artery and nerve | when: Aggressive deep dissection or retraction near quadratus femoris." The vessel at risk at quadratus femoris is the medial femoral circumflex artery. The inferior gluteal neurovascular bundle is at risk with a maximus split carried too far proximally or below piriformis. **Fix:** Medial femoral circumflex artery (deep to/within quadratus femoris): coagulate if releasing quadratus. Inferior gluteal nerve: limit the maximus split proximally to avoid denervating its upper fibers.
- **major** (high) `common.must_know[3]`: "The inferior gluteal artery and nerve lie near quadratus femoris and are injured by aggressive deep dissection." Same misattribution as danger[1]. On the oral boards, bleeding at quadratus femoris is from the MFCA. **Fix:** Releasing quadratus femoris bleeds from the MFCA. A maximus split carried too far proximally risks the inferior gluteal nerve.
- **major** (medium) `common.steps[5]`: "Ream, insert the acetabular and femoral components, and trial reduction using standard technique." The core of the case is left as "standard technique": no cup targets, no femoral version, and no posterior stability test. Those are key for posterior-approach dislocation prevention. **Fix:** Ream to the medial wall. Cup about 40 degrees inclination, 15-25 degrees anteversion. With trials, check stability at 90 degrees flexion with 45+ degrees IR and in extension-ER, plus leg length.
- Missing variants: THA for displaced femoral neck fracture (higher dislocation risk, no osteophytes, often cemented stem); Conversion THA after failed hip fixation (hardware removal)

### acl_reconstruction (ship_after_fixes)

Accurate, board-ready core content on tunnel position and failure modes. Add the posterior neurovascular bundle to danger and fix the 'adolescent' routing to the prepubescent ITB variant.

- **major** (high) `common.danger[2]`: "MCL and medial capsule | when: Tibial tunnel drilling and notch work" The posterior neurovascular bundle (popliteal artery, tibial nerve) is omitted from danger; it is at real risk when the tibial guide pin or reamer overshoots posteriorly. The MCL item is low-yield. **Fix:** Popliteal artery and tibial nerve | when: Advancing tibial guide pin and reamer | protect: Cap the pin with a curette; never advance past the footprint.
- **major** (high) `variants[2].match_terms`: "pediatric, skeletally immature, open physes, physeal sparing, kocher, itb, iliotibial band, adolescent" 'adolescent' routes near-mature adolescents (Tanner 3-4) to the prepubescent ITB physeal-sparing technique; they usually get transphyseal or partial transphyseal soft-tissue reconstruction. **Fix:** Remove 'adolescent'; keep this variant for prepubescent (Tanner 1-2) patients and route adolescents with little growth left to a transphyseal variant.
- Missing variants: Quadriceps tendon autograft; Adolescent near skeletal maturity: transphyseal or partial transphyseal soft-tissue graft; Allograft / revision ACL reconstruction

### cubital_tunnel_release (ship_after_fixes)

Good in situ release brief with correct anatomy, Osborne ligament, MABC risk and the C8 differential. The transposition variant needs a clear subcutaneous versus submuscular answer and the medial intermuscular septum excision step.

- **major** (medium) `variants[1].decisions[0]`: "subcutaneous is not recommended for idiopathic disease. Confirm the choice with the attending." Misleading. Transposition is not indicated for a stable nerve, but anterior subcutaneous transposition is a standard choice for an idiopathic subluxing nerve. As written, this variant has no usable option. **Fix:** Both subcutaneous and submuscular anterior transposition are accepted for an unstable nerve; submuscular is favored for revision or thin patients. Confirm with the attending.
- **major** (high) `variants[1].critical_moments[2]`: "STEP: Check for tethering or a kink after transposition." Leaves out the must-do steps of anterior transposition: excise the medial intermuscular septum and release the distal FCU and flexor-pronator fascia. These are the classic sites of new kinking and failure. **Fix:** STEP: Excise the distal medial intermuscular septum and release distal FCU and flexor-pronator fascia, then check for tethering or kink through full motion.
- Missing variants: Revision cubital tunnel surgery (prior transposition, submuscular transposition)

### ddh_surgery (ship_after_fixes)

Age ladder, safe zone, arthrogram and closed-reduction content are good. The anterior variant misplaces the femoral nerve and lacks sciatic notch protection for the pelvic osteotomy.

- **major** (high) `variants[2].danger[1]`: "Identify and retract. It lies medial to the iliopsoas." The femoral nerve lies on the anterior surface of the iliopsoas, lateral to the artery, so it sits on the tendon being lengthened; approach_notes[2] repeats the error. **Fix:** Femoral nerve lies on the anterior iliopsoas, lateral to the artery; identify and protect it before fractional psoas lengthening at the pelvic brim.
- **major** (medium) `variants[2].critical_moments[2]`: "Perform the pelvic osteotomy only after congruent reduction is confirmed on an abduction-internal rotation view." The variant has no protection of the sciatic nerve and superior gluteal vessels when the Salter/Pemberton cut or Gigli saw passes the sciatic notch. **Fix:** STEP: After congruent reduction, expose the sciatic notch subperiosteally from both tables with notch retractors before the Gigli saw or osteotome.
- Missing variants: Isolated pelvic and/or femoral osteotomy for residual dysplasia after prior reduction (no open reduction); Pavlik harness management (named in title, no variant)

### femoral_neck_fracture_orif_young (ship_after_fixes)

Strong young femoral neck brief with correct inverted triangle order, starting point, Smith-Petersen anatomy and variant split. Reduction tolerance is too lenient for a young patient and the derotation screw is sequenced after the lag screw.

- **major** (medium) `common.decisions[0]`: "Accept closed reduction only if malangulation is ≤10° and displacement is <5 mm in every view; otherwise go to open reduction." In the young patient the goal is anatomic reduction; 5-10° or 2-5 mm is a 'fair' reduction with higher failure, and any varus is unacceptable. The stated threshold invites accepting a poor reduction (repeated in must_know[1] and the variant checks). **Fix:** Goal is anatomic: displacement under 2 mm, angulation under 5°, no varus and no posterior sag. If closed reduction cannot achieve this, open it.
- **major** (medium) `variants[2].critical_moments[2]`: "STEP: Place the derotation screw to control rotation." Sequence: the anti-rotation wire or screw must be placed superior to the guide pin before reaming and inserting the lag screw, or the head can spin and displace during lag screw insertion. **Fix:** STEP: Place the anti-rotation wire superior to the guide pin before reaming; insert the lag screw, then convert the wire to a cannulated derotation screw.

### flexor_tendon_repair (ship_after_fixes)

Strong zone 2 brief with correct strand-count, pulley, quadriga and jersey-finger timing teaching. Fix the type III jersey reduction target and the partial-laceration repair rule.

- **major** (high) `variants[2].critical_moments[1]`: "STEP: Type III fragment: reduce at the A4 level and fix with screw or K-wire." The type III fragment is caught at A4. It has to be brought back and reduced anatomically to its bed at the volar base of the distal phalanx, not fixed at the A4 level. **Fix:** STEP: Type III fragment (caught at A4): retrieve, reduce anatomically to the volar base of the distal phalanx, and fix with screw or K-wire.
- **major** (medium) `variants[1].decisions[0]`: "For 60–75% width, epitendinous alone is enough. Adding core adds bulk without less gapping." Conflicts with the standard board answer and with common.indication[1]. Partial lacerations over 60% get core plus epitendinous repair. Trimming or epitendinous-only is for under 60%. **Fix:** Over 60% width: core plus epitendinous repair. Under 60%: trim frayed edges or epitendinous suture only, then early protected motion.
- Missing variants: FPL (thumb) flexor tendon laceration; Zone 5 wrist laceration with multiple tendons and median/ulnar nerve (spaghetti wrist)

### hip_arthroscopy (ship_after_fixes)

Sound FAI brief with correct portals, nerves and indications. Fix the variant 1 sequence that puts labral repair after osteoplasty, and add the rim over-resection/instability warning to the pincer variant.

- **major** (medium) `variants[1].critical_moments[2]`: "STEP: Repair the chondrolabral junction after osteoplasty." Contradicts the common sequence (labral repair under traction in the central compartment, then release traction for osteoplasty). Repairing after osteoplasty means re-applying traction and is unexplained. **Fix:** STEP: Repair the chondrolabral junction under traction before releasing it for osteoplasty, unless the attending uses a periphery-first sequence.
- **major** (medium) `variants[2].critical_moments[0]`: "STEP: Rim trim to resect overhang at the anterosuperior quadrant." Omits the key pincer risk: over-resecting the rim creates iatrogenic dysplasia and instability. Retroversion with posterior wall deficiency needs PAO, not rim trim. **Fix:** STEP: Trim only the measured overhang; recheck LCEA on fluoroscopy and do not drop it below about 25°. Retroversion with posterior wall deficiency needs PAO.

### lateral_ankle_ligament_repair (ship_after_fixes)

The Brostrom-Gould technique, nerve risks and hindfoot varus teaching are sound. It wrongly teaches that an anterior drawer in dorsiflexion tests the CFL, and it has no graft-reconstruction variant.

- **major** (high) `common.must_know[1]`: "Anterior drawer in plantarflexion tests ATFL. In dorsiflexion it tests CFL." The CFL is tested by talar tilt (inversion stress) in neutral or dorsiflexion, not by an anterior drawer. This is a classic pimp question. **Fix:** Anterior drawer in slight plantarflexion tests the ATFL. Talar tilt (inversion stress) in neutral or dorsiflexion tests the CFL.
- **major** (high) `common.oral_questions[0]`: "A: Anterior drawer in plantarflexion. Dorsiflexion tests the CFL." Wrong board answer: the CFL is assessed with the talar tilt (inversion) test. **Fix:** A: Anterior drawer in slight plantarflexion. The CFL is tested by talar tilt (inversion stress) in dorsiflexion.
- Missing variants: Anatomic graft reconstruction (revision, poor tissue, generalized ligamentous laxity, high BMI)

### lateral_epicondylitis_release (ship_after_fixes)

The open release content is accurate and board-ready. The arthroscopic variant has open-technique steps (capsule closure, scratch test) and reversed portal-risk teaching.

- **major** (medium) `variants[1].critical_moments[0]`: "Proximal anterolateral portal injures the radial nerve. Distal anterolateral portal injures the lateral antebrachial cutaneous nerve." This gets the risk backwards. The distal anterolateral portal sits closest to the radial nerve, and the proximal anterolateral portal is the safer working portal for ECRB release. **Fix:** Distal anterolateral portals sit closest to the radial nerve; view from the proximal anteromedial portal and work through a proximal anterolateral portal.
- **major** (medium) `variants[1].critical_moments[2]`: "STEP: Close the capsule and portals. | CHECK: Capsule is closed, with no fluid leak." Arthroscopic release resects the lateral capsule to reach the ECRB undersurface, and the capsule is not closed. This open-release step was copied into the wrong variant. **Fix:** STEP: Close portals only; the resected lateral capsule is left open. | CHECK: LUCL intact posterior to the radial head midline.

### mpfl_reconstruction (ship_after_fixes)

Strong on Schottle's point, tensioning and isolated-MPFL criteria. Add physeal protection for adolescents and the neurovascular danger for the tubercle osteotomy.

- **major** (high) `common.steps[3]`: "Under true lateral fluoroscopy, place the femoral guide pin at Schottle's point." Many MPFL patients are adolescents with open physes; Schottle's point lies just distal to the distal femoral physis, and the brief never mentions protecting it. **Fix:** In open physes, confirm the physis on AP and lateral fluoroscopy; keep the socket distal to it and angle the pin distally and anteriorly.
- **major** (high) `variants[2].danger[1]`: "Tubercle osteotomy site | when: Osteotomy and fixation. | protect: Stable fixation to reduce fracture and nonunion risk." Omits the deep peroneal nerve and anterior tibial artery, at risk where the oblique AMZ cut exits the posterolateral tibia and from overlong posterior screws. **Fix:** Deep peroneal nerve and anterior tibial artery | when: Osteotomy exits posterolateral cortex; screw drilling | protect: Retractor along posterolateral tibia, controlled saw exit, measured screws.
- Missing variants: Skeletally immature MPFL reconstruction (physeal-respecting femoral fixation)

### periprosthetic_hip_fracture_orif (ship_after_fixes)

Solid Vancouver B1/C/interprosthetic brief with correct stem-stability logic, bicortical screws around the stem and perforator/cerclage protection. Fix the Vancouver C plan to overlap the stem and replace the misapplied 2-cortical-diameter rule with a long-plate rule.

- **major** (high) `variants[1].plan`: "Retain both well-fixed components. Use a locking plate with or without cerclage, bypassing the fracture on both sides." For Vancouver C fractures the key teaching is that the plate must extend proximally to overlap the stem; leaving a gap between stem tip and plate end creates a stress riser and refracture. **Fix:** Retain the well-fixed stem. Use a long lateral locking plate that bridges the fracture and overlaps the stem proximally, leaving no unprotected bone between stem tip and plate.
- **major** (medium) `common.steps[4]`: "Apply a long lateral femoral locking plate that overlaps the stem and bypasses the fracture by at least 2 cortical diameters." The 2-cortical-diameter rule is the revision-stem rule (long stem bypassing the fracture). Periprosthetic plates should be long, typically spanning most of the femur to the distal metaphysis; this wording invites a short plate (repeated in must_know[3] and oral_questions[3]). **Fix:** Apply a long lateral locking plate that overlaps the stem and extends well distal to the fracture, ideally to the distal femoral metaphysis, to avoid a new stress riser.
- Missing variants: Vancouver B2/B3 loose stem found at surgery: revision to a long tapered fluted or extensively coated stem plus cerclage; Vancouver AG displaced greater trochanter fracture: trochanteric claw plate or cable-grip

### perthes_disease_surgery (ship_after_fixes)

Indications, Herring/Stulberg facts and the femoral varus technique are accurate. Add the timing rule for containment and fix the pelvic-osteotomy notch protection.

- **major** (medium) `common.indication[0]`: "Surgical containment helps lateral pillar B or B/C hips in children older than 8 years at onset." Omits timing: containment helps only early (before or in early fragmentation) while the head is moldable; late containment in reossification does not help. **Fix:** Containment helps lateral pillar B or B/C hips with onset after age 8, done early (before or in early fragmentation) while the head is still moldable.
- **major** (medium) `variants[1].critical_moments[0]`: "Fluoroscopy confirms cut position; bundle is seen and protected above piriformis." The superior gluteal bundle and sciatic nerve are not visualized in a Salter or triple osteotomy; they are protected by subperiosteal notch exposure and retractors. danger[0] also says avoid the notch, which the cut must enter. **Fix:** CHECK: Notch exposed subperiosteally from inner and outer tables, retractors in the notch before the Gigli saw; neurovascular structures stay outside the periosteum.
- Missing variants: Shelf acetabuloplasty (labral support) for an older child or extruded head

### posterior_lumbar_decompression_fusion (ship_after_fixes)

Decompression content is accurate and safe. The fusion default lacks great-vessel danger and any TLIF/PLIF technique even though it routes those cases.

- **major** (medium) `variants[0].danger[1]`: "Screw passes through anterior cortex." Does not name what is at risk: aorta, vena cava and iliac vessels anterior to the body and disc, from anterior screw perforation or a curette through the anterior annulus. Potentially lethal. **Fix:** Aorta, vena cava and iliac vessels lie anterior; screw perforation or a curette through the anterior annulus can be lethal. Unexplained hypotension: suspect vascular injury.
- **major** (medium) `variants[0].decisions[0]`: "Decide whether to add interbody support (TLIF or PLIF) based on the planned construct." match_terms route TLIF/PLIF here, but the variant has no interbody content: facetectomy, Kambin's triangle, exiting root above, disc prep limits, cage placement. **Fix:** TLIF: unilateral facetectomy, enter Kambin's triangle protecting the exiting root above and dura medially, keep disc prep inside the anterior annulus, place cage anteriorly.
- Missing variants: Interbody fusion (TLIF/PLIF) with its own steps and dangers

### radial_head_fracture_orif (ship_after_fixes)

The isolated radial head content (safe zone, PIN, LUCL, fragment count, Essex-Lopresti) is sound. The terrible triad variant gives the wrong repair sequence and garbled coronoid and MCL logic, a high-yield board topic.

- **major** (high) `variants[1].decisions[0]`: "can often skip coronoid fixation if the MCL is repaired first when stability returns" The logic is wrong. Small type I tip fragments may be left, or lassoed with the anterior capsule, if the elbow is stable after radial head and LCL treatment. MCL repair comes last, only for residual instability. **Fix:** Small type I tip fragments may be left or lassoed with the anterior capsule if the elbow is stable after radial head and LCL treatment; fix larger fragments first.
- **major** (medium) `variants[1].plan`: "Fix or replace the radial head first, repair the LUCL to the humerus, address the coronoid as indicated" Terrible triad repair goes deep to superficial: coronoid or anterior capsule first (often through the radial head defect), then radial head, then LCL, then MCL if needed. critical_moments[0] also starts with the head. **Fix:** Fix the coronoid or anterior capsule first, then fix or replace the radial head, repair the LCL to the humerus, and add MCL repair only for residual instability.

### reverse_shoulder_arthroplasty (ship_after_fixes)

Approach, nerve and notching content is correct and safe. The brief leaves out the risks of over-tensioning (acromial stress fracture, plexus traction) and has no fracture variant, which is a common RSA indication.

- **major** (medium) `common.decisions[2]`: "Set stem height and version so the deltoid is tensioned and the implant is stable at trial." Warns only about under-tensioning. Over-lengthening the arm causes acromial or scapular spine stress fracture and brachial plexus traction injury, both classic RSA complications that appear nowhere in the brief. **Fix:** Tension the deltoid enough for stability without over-lengthening. Excess lengthening risks acromial or scapular spine stress fracture and brachial plexus traction palsy.
- **major** (medium) `common.postop.red_flags[0]`: "New axillary nerve deficit or deltoid weakness" Red flags leave out acromial or scapular spine stress fracture: new focal acromial pain with loss of elevation weeks after surgery, which is RSA-specific and commonly tested. **Fix:** New axillary nerve deficit or deltoid weakness. New focal acromial or scapular spine pain with loss of elevation weeks postop: acromial stress fracture.
- Missing variants: RSA for proximal humerus fracture in the elderly (tuberosity repair, stem height from pectoralis major insertion or gothic arch, often cemented); RSA with glenoid bone loss or severe retroversion needing bone graft or augmented baseplate; Revision of failed hemiarthroplasty or anatomic TSA to RSA

### revision_tka (ship_after_fixes)

Comprehensive revision TKA brief with correct exposure, bone-loss and constraint algorithms. Fix the plan line that says lateral exposure and the outdated synovial WBC threshold, and consider adding a DAIR variant.

- **major** (high) `common.plan`: "revise from a lateral extensile exposure using bone-loss fixation sized to AORI" This contradicts the approach section. The standard is the most lateral usable skin incision with a medial parapatellar arthrotomy, not a lateral exposure, so the line could prompt a lateral arthrotomy. **Fix:** Revise through the most lateral usable prior incision and a medial parapatellar arthrotomy kept extensile, using bone-loss fixation sized to AORI.
- **major** (medium) `common.indication[1]`: "WBC >2,500 cells/mm3 with 60% PMNs is highly suggestive of infection." This threshold is outdated. Current MSIS/ICM 2018 chronic PJI cutoffs are synovial WBC >3,000 and PMN >80% (acute: >10,000 and >90%), and board answers follow them. **Fix:** Chronic PJI: synovial WBC >3,000 cells/uL and PMN >80% (ICM 2018). Add alpha-defensin or leukocyte esterase when results are equivocal.
- Missing variants: Acute PJI (early postoperative or acute hematogenous): DAIR with modular poly exchange; Second-stage reimplantation after spacer

### acdf (ship_after_fixes)

Accurate, safe ACDF brief with correct anatomy, airway risk factors and revision-side logic. Fix the c3-4 routing error and a few imprecise lines (SLN function, C5 palsy workup, kyphosis thresholds).

- **major** (high) `variants[1].match_terms`: "c3-c7, c3-4, c4-7" "c3-4" is a single level, so a typed single-level C3-4 ACDF routes to the 3+ level variant; variant 0 lists c4-5, c5-6, c6-7 but not c3-4. **Fix:** three level, 3 level, multilevel, multi-level, four level, 3-level, c3-c7, c4-7 (move c3-4 to the 1-2 level variant)

### acetabulum_fracture_orif_posterior (ship_after_fixes)

Accurate Kocher-Langenbeck brief with correct sciatic, superior gluteal and MFCA protection and correct Judet view assignments. Main gap is marginal impaction and loose-body management in posterior wall fracture-dislocations.

- **major** (high) `common.steps[3]`: "Assess the fragment: Confirm the fracture fragments and articular surface, using palpation of the quadrilateral surface to guide posterior column reduction." Omits marginal impaction and intra-articular debris, both common with posterior wall fracture-dislocations. Failure to elevate and graft impaction or to clear loose bodies is a classic cause of failure and a board question. **Fix:** Distract the head (traction or femoral Schanz pin), clear loose bodies, then elevate marginal impaction against the femoral head as a template and back-fill with graft before reducing the wall.

### achilles_tendon_repair (ship_after_fixes)

Strong acute and chronic content with correct sural, plantaris, FHL and gap-based teaching. The insertional variant leaves out calcaneal anchor reattachment and Haglund excision, and there is no percutaneous variant.

- **major** (medium) `variants[2].plan`: "Debride diseased distal tendon, repair with proximal lengthening, and augment with FHL transfer or reconstruction." Omits the defining steps of insertional repair: excise the Haglund prominence and bursa, and reattach the tendon to the calcaneus with suture anchors. Lengthening is only needed if the tendon will not reach. **Fix:** Debride diseased tendon, excise Haglund prominence and bursa, reattach to the calcaneus with suture anchors, and add FHL transfer; V-Y lengthen only if needed.
- Missing variants: Percutaneous / minimally invasive acute repair (jig-assisted)

### bimalleolar_ankle_orif (ship_after_fixes)

Accurate, well-organized bimalleolar brief with correct sequencing, syndesmosis testing and SAD handling. The Maisonneuve match term routes to a fibular-ORIF plan, and the dime-sign landmark is misnamed.

- **major** (medium) `variants[2].match_terms`: "stress positive, maisonneuve" Routes Maisonneuve injuries to a variant whose plan is fibular ORIF; the proximal fibula fracture is not plated (common peroneal nerve risk). Treatment is closed restoration of fibular length and rotation plus syndesmotic fixation. **Fix:** Remove 'maisonneuve' here, or add a note: Maisonneuve: do not plate the proximal fibula; restore length and rotation, reduce the syndesmosis openly and fix it.

### boxers_fracture_orif (ship_after_fixes)

Solid boxer's brief with correct tolerances, Jahss reduction, shortening and rotation teaching, and a useful fight-bite variant. Fix the dorsoulnar-approach CHECK that places the extensors on the wrong side.

- **major** (high) `variants[1].critical_moments[0]`: "Extensor mechanism lies ulnar to dissection." Wrong anatomy that contradicts approach_notes[1]. In the dorsoulnar approach the dissection runs ulnar to EDM/EDC, so the extensor mechanism lies radial to it. **Fix:** CHECK: Dorsal sensory branch identified and mobilized. Dissection stays ulnar to EDM; the extensor mechanism lies radial to it.

### calcaneus_fracture_orif (ship_after_fixes)

Accurate, board-strong extensile ORIF brief with correct Sanders logic, flap anatomy and FHL and SPR pitfalls. It lacks a tongue-type variant despite calling that injury urgent, plus minor fusion-position and varus wording fixes.

- **major** (medium) `common.decisions[0]`: "Tongue-type displacement needs urgent fixation." The brief flags displaced tongue-type fractures as urgent but gives no variant or technique; their usual operation (Essex-Lopresti reduction with percutaneous lag screws) differs from the extensile ORIF default. **Fix:** Displaced tongue-type: urgent closed or percutaneous Essex-Lopresti reduction with posterior-to-anterior lag screws, ideally within 24 hours, to save posterior skin.
- Missing variants: Displaced tongue-type / tuberosity fracture: urgent percutaneous (Essex-Lopresti) reduction and lag screw fixation

### cmc_arthroplasty (ship_after_fixes)

Accurate, evidence-aligned trapeziectomy brief with correct MCP hyperextension thresholds, Eaton IV logic and FCR handling. Fix the 'stage iii' match term that would send typical stage III patients to fusion.

- **major** (medium) `variants[1].match_terms`: "young laborer, manual laborer, stage iii, no sst" Bare 'stage iii' would send most typed stage III cases (older non-laborers, where trapeziectomy is the default) to arthrodesis. 'sst' is a typo for STT. **Fix:** arthrodesis, fusion, cmc fusion, young laborer, manual laborer, no stt arthritis
- Missing variants: Early disease (Eaton I-II): volar ligament reconstruction or first metacarpal extension osteotomy

### distal_radius_fracture_orif (ship_after_fixes)

Accurate, board-ready volar plating brief with correct interval, watershed, tilted lateral and EPL/FPL teaching. Main fix is that the COMMON block is volar-plate specific even though two variants use dorsal approaches.

- **major** (medium) `common.plan`: "Open reduction through the modified Henry (FCR) approach and volar locking plate." The COMMON block must be true for every variant, but its plan, approach, steps and wrist-motion postop are volar-plate specific; the bridge plate (variant 2) and radial styloid (variant 3) variants use dorsal approaches. **Fix:** Restore length, inclination, volar tilt and the joint surface with the fixation chosen by variant; a volar locking plate through the FCR approach is the default.
- Missing variants: Dorsal plating for a dorsal shear (dorsal Barton) or dorsal die-punch fragment

### elbow_arthroscopy (ship_after_fixes)

Accurate portal and nerve safety content. The stiffness-release variant needs explicit ulnar nerve decompression to prevent delayed ulnar neuritis.

- **major** (medium) `variants[1].danger[1]`: "Locate the nerve before release; work gently in the gutter." Omits the standard ulnar nerve decompression (usually open) before posterior MCL release and when preop flexion is limited (about <100°), which prevents delayed ulnar neuritis. **Fix:** Decompress the ulnar nerve before posterior MCL release, and routinely when preop flexion is under about 100°, to prevent delayed ulnar neuritis.
- Missing variants: Posteromedial impingement / valgus extension overload in throwers (limited olecranon osteophyte resection to protect the UCL)

### extensor_tendon_repair (ship_after_fixes)

Accurate repair thresholds, Elson test, juncturae pitfall and fight-bite management. Correct the claim that terminal PIN injury at the wrist causes extension loss, and consider thumb and zone IV variants.

- **major** (high) `variants[2].critical_moments[0]`: "MISTAKE: Iatrogenic PIN injury with loss of finger and thumb extension." On the floor of the fourth compartment the PIN is a terminal sensory and articular branch; its motor branches leave in the proximal forearm. Injury here causes no loss of extension, and it is often excised deliberately. **Fix:** MISTAKE: Traction or transection of the terminal PIN causes a painful neuroma; motor function is unaffected at this level.
- Missing variants: Zone IV (proximal phalanx) laceration; Thumb extensor (EPL/EPB, zones T-I to T-V) laceration

### femoral_shaft_fracture_orif (ship_after_fixes)

Accurate lateral femoral plating brief with correct perforator, nerve and occult neck fracture teaching and a sensible MIPO variant. Main fix is plate selection (broad 4.5 mm for adult femur) and adding stability and bridge-plating principles.

- **major** (medium) `common.decisions[1]`: "Broad or narrow plate?: Evidence allows either broad or narrow lateral plate. Choice is attending-dependent; confirm before the case." Standard teaching for the adult femur is a broad 4.5 mm plate (staggered holes, greater strength); a narrow plate is reserved for small femurs. Presenting them as equivalent is a pimpable error and risks plate failure. **Fix:** Adult femur: broad 4.5 mm plate, long enough for at least 8 cortices (4 bicortical screws) each side in compression plating; narrow plate only for a small femur.

### hip_hemiarthroplasty (ship_after_fixes)

Accurate, well-built Hardinge hemiarthroplasty brief with correct superior gluteal nerve limit, cementing advantages, anterior dislocation and abductor repair teaching. The main gap is the lack of a posterior-approach variant, which many residents will scrub.

- **major** (medium) `common.approach.name`: "Direct lateral (Hardinge/transgluteal)" The posterior approach is at least as common for hemiarthroplasty (the most common in many US centres) and changes the dissection, the structures at risk (sciatic nerve, short rotator repair), the dislocation manoeuvre and postop precautions. Every case is routed to Hardinge content. **Fix:** Add a posterior-approach variant: rotator and capsule release and repair, sciatic nerve protection, posterior dislocation in flexion-adduction-internal rotation, posterior hip precautions.
- Missing variants: Posterior approach hemiarthroplasty (short external rotator release and repair, sciatic nerve protection, posterior precautions)

### intertrochanteric_hip_fracture_orif (ship_after_fixes)

High-quality IT brief: correct TAD, lateral wall, reverse obliquity, nail start and anterior-perforation teaching, with sensible short nail, SHS and long nail variants. Only real gap is an explicit definition of an acceptable reduction.

- **major** (medium) `common.steps[1]`: "Confirm reduction: Check AP and lateral fluoroscopy before any implant goes in. Reduction quality matters more than implant choice." Never says what an acceptable reduction is. A PGY-2 must know: neck-shaft angle neutral or slight valgus versus the other side, no varus, no posterior sag or flexion on the lateral, and medial cortical contact. **Fix:** Acceptable reduction: neck-shaft angle equal to or slightly valgus versus the contralateral side, no varus, no posterior sag on the lateral, anteromedial cortices in contact.

### lisfranc_orif (ship_after_fixes)

Accurate Lisfranc brief with correct instability threshold, radiographic alignment checks, medial-versus-lateral column fixation and ORIF-versus-fusion logic. The compartment syndrome red flag wrongly points to reduction instead of fasciotomy.

- **major** (high) `common.postop.red_flags[0]`: "Tense skin or rising compartment pressure: urgent reduction" A rising compartment pressure means foot compartment syndrome and needs urgent foot fasciotomy, not just reduction; after ORIF the foot is already reduced. common.decisions[0] has the same gap. **Fix:** Tense foot, pain on passive toe stretch or rising pressures: suspect foot compartment syndrome; call the attending for urgent fasciotomy.

### metacarpal_fracture_orif (ship_after_fixes)

Accurate tolerances, rotation teaching and fixation logic, with good nerve and ECU protection. Fix the 'bennett' match term that would send thumb Bennett fractures to the small-finger CMC variant, and consider adding a thumb base variant.

- **major** (high) `variants[2].match_terms`: "baby bennett, bennett, fifth base, 5th base" The bare term 'bennett' would send a thumb Bennett fracture (first metacarpal base) to the small-finger CMC variant. **Fix:** baby bennett, reverse bennett, fifth base, 5th base, small finger cmc, ulnar cmc, carpometacarpal, fracture-dislocation, hamatometacarpal
- Missing variants: Thumb metacarpal base fracture (Bennett/Rolando); Transverse shaft fracture of a central metacarpal (dorsal plate or IM screw)

### patella_fracture_orif (ship_after_fixes)

Solid, correctly indicated tension-band brief with sensible variants. The partial patellectomy tendon-reattachment answer is likely wrong, and the tension-band step omits passing the band deep to the K-wires.

- **major** (medium) `common.oral_questions[5]`: "Anteriorly on the remaining patella." The classic teaching (Campbell's, Rockwood) is to reattach the tendon close to the articular surface to prevent patellar tilt and edge loading; the same claim appears in must_know[5] and variants[2].decisions[1]. **Fix:** Close to the articular (posterior) margin of the remaining patella, to avoid patellar tilt and abnormal patellofemoral contact.

### periacetabular_osteotomy (ship_after_fixes)

Accurate Bernese PAO brief with correct cut sequence, approach and retroversion logic. Fix the LCEA target, which as written permits overcorrection.

- **major** (medium) `variants[0].critical_moments[1]`: "LCEA 25-45 degrees, Tönnis 0-10 degrees, femoral head no more than 10 mm lateral to ilioischial line" LCEA 25-45 is the normal-population range, not the correction target; 40-45 is overcoverage that produces the pincer FAI this brief warns against. Target about 25-35. **Fix:** CHECK: LCEA about 25-35 degrees (avoid over 40), Tönnis 0-10, head within 10 mm of ilioischial line, no crossing sign, on AP and false profile.

### quadriceps_tendon_repair (ship_after_fixes)

Accurate layer anatomy, radiographic findings and fixation teaching. Change the full-ROM intraop check to a safe-arc check and add the risk-factor must-know.

- **major** (medium) `common.steps[6]`: "Take knee through full range; assess patellar tracking on trochlea, tension, and stability." Taking a fresh quad repair through full flexion can gap or pull out the sutures; the intraop goal is to find the safe flexion arc that guides rehab. **Fix:** Flex gently only until the repair begins to tension or gap (often about 90 degrees); record that safe arc to guide rehab.
- Missing variants: Midsubstance rupture: end-to-end tendon repair

### revision_tha (ship_after_fixes)

Strong revision THA brief: Paprosky typing, screw safe zones, ETO and constraint ladder are all correct. Add routing or a variant for isolated head and liner exchange, and tighten the IIIB definition.

- **major** (medium) `variants[1].match_terms`: "acetabular only, cup only, well-fixed stem, groin pain, loose cup, stem fine" No variant or term covers the common isolated head and liner exchange (poly wear, osteolysis, trunnionosis). Those cases fall to the default both-loose variant with an ETO plan. **Fix:** acetabular only, cup only, well-fixed stem, groin pain, loose cup, stem fine, liner exchange, head and liner exchange, poly wear, osteolysis, trunnionosis
- Missing variants: Isolated head and liner exchange with retained well-fixed components (wear, osteolysis, trunnionosis); Revision for recurrent instability with well-fixed components

### rotator_cuff_repair (ship_after_fixes)

Detailed, accurate cuff brief with good evidence-based decisions and beach-chair safety. Add nerve danger for subscapularis releases and fix the SCR Hamada criterion.

- **major** (high) `variants[3].plan`: "Identify the subscapularis tear intra-articularly, address the biceps, then mobilize and repair the subscapularis to the lesser tuberosity." The subscapularis variant has no danger entry. The axillary nerve (inferior) and the musculocutaneous nerve and plexus (medial to the coracoid) are at risk during releases. **Fix:** Danger: axillary nerve along the inferior subscapularis and musculocutaneous nerve/plexus medial to coracoid | protect: Release superior and anterior only, stay lateral to the coracoid.

### supracondylar_humerus_fracture_pediatric (ship_after_fixes)

Strong, accurate brief on reduction, pinning, nerve injury patterns and the dysvascular hand. Fix the anterior exploration interval, which points to the lateral side instead of the medial antecubital fossa.

- **major** (high) `variants[1].approach_notes[0]`: "Use the interval between brachioradialis and brachialis, or split the brachialis, to reach the brachial artery, median nerve and anterior spike." The brachioradialis-brachialis interval is lateral (radial nerve). The brachial artery and median nerve lie medial to the biceps tendon under the lacertus fibrosus. **Fix:** Transverse or lazy-S antecubital incision extended medially; divide the lacertus fibrosus and find the brachial artery and median nerve medial to the biceps tendon.
- Missing variants: Gartland type IV (multidirectionally unstable) fracture

### tha_anterior (ship_after_fixes)

Accurate DA THA brief: intervals, LFCN, LFCA and femoral-fracture teaching are all correct. Add cup inclination and anteversion targets and a real indication line.

- **major** (medium) `common.steps[4]`: "Ream under fluoro. Impact the cup and check its position on AP fluoro." Gives no cup target. Inclination and anteversion goals are core THA knowledge and the main point of fluoro in DA, and a PGY-2 will be asked for them. **Fix:** Ream medial to the teardrop. Target about 40 degrees inclination and 15-25 degrees anteversion (Lewinnek 40±10 / 15±10), matched to the C-arm-aligned AP pelvis.

### tha_lateral (ship_after_fixes)

Accurate Hardinge brief with correct medius split limits, SGN safe zone, Lewinnek targets and dislocation teaching. The spinopelvic variant needs to separate stuck-standing from stuck-sitting so the anteversion advice is not contradictory.

- **major** (medium) `variants[1].decisions[1]`: "Spinal stiffness may justify more anteversion to avoid femoral neck impingement, but excess combined version raises anterior risk." The variant never separates stuck-standing from stuck-sitting. Stuck-standing (the usual fusion pattern) needs more anteversion; stuck-sitting needs less. As written it conflicts with critical_moments[0] and could set the cup wrong. **Fix:** Stuck-standing pelvis (cannot tilt back when sitting): posterior instability, so add anteversion or use dual mobility. Stuck-sitting (fixed posterior tilt): anterior instability, so avoid excess anteversion.
- Missing variants: THA for displaced femoral neck fracture via direct lateral approach

### tibial_plateau_fracture_orif (ship_after_fixes)

Accurate, well-sequenced brief with correct approaches, intervals and staging; the one pimpable error is the >10 mm depression threshold for meniscal tear (should be >6 mm). Minor routing and wording fixes only.

- **major** (medium) `variants[0].decisions[0]`: "especially with widening >5 mm or depression >10 mm" The classic predictor of lateral meniscal tear is articular depression >6 mm with widening >5 mm (Gardner); >10 mm is a wrong, pimpable threshold. **Fix:** Expect a peripheral lateral tear, especially with condylar widening >5 mm or articular depression >6 mm.

### tka (ship_after_fixes)

Solid, safe primary TKA brief with sensible varus, valgus and stiff-knee variants. The main fix is the distal femoral cut angle: give the standard 5-7 degree mechanical answer and label LDFA 81 as anatomic.

- **major** (medium) `common.oral_questions[5]`: "The joint line averages about 9 degrees valgus (LDFA 81). Set the cut to that angle if you want it parallel to the native joint line." LDFA 81 is the anatomic LDFA (mechanical LDFA is about 87). The brief never gives the standard mechanical-alignment answer, so a resident may set 9 degrees on the IM guide. **Fix:** For mechanical alignment, set the IM guide to 5-7 degrees valgus (the anatomic-mechanical angle) so the cut is perpendicular to the mechanical axis. Native aLDFA is about 81, mLDFA about 87.

### total_shoulder_arthroplasty (ship_after_fixes)

Safe, accurate anatomic TSA brief with correct nerve anatomy, subscapularis teaching and cuff-integrity rules. The retroverted glenoid plan leaves out augmented glenoids and RSA, and press-fit glenoids should not be presented as equal to cemented all-poly.

- **major** (medium) `variants[1].decisions[0]`: "Eccentric reaming only for mild retroversion; posterior graft for significant retroversion with bone loss." This is outdated and incomplete. For B2/B3 glenoids beyond about 15 degrees, current options are posteriorly augmented glenoid components or RSA (especially in older patients); bone grafting under an anatomic glenoid has high failure rates. **Fix:** Eccentric reaming up to about 15 degrees. Beyond that, use a posteriorly augmented glenoid, bone graft, or convert to RSA (favored in older patients), per attending and CT plan.
- Missing variants: Capsulorrhaphy arthropathy after prior instability surgery (Putti-Platt, Latarjet) with internal rotation contracture needing subscapularis lengthening; Hemiarthroplasty or ream-and-run for the young, high-demand patient

### ankle_arthrodesis (ship)

Accurate, safe brief with correct fusion position, anterior TA-EHL interval, TTC indications and nail-entry risks. Arthroscopic fusion is mentioned only in passing and could be its own variant.

- Missing variants: Arthroscopic ankle arthrodesis

### distal_biceps_tenodesis_proximal (ship)

Accurate proximal LHB tenodesis brief with correct subpectoral anatomy, nerve risks and pulley/subscapularis logic. Note that the slug says 'distal_biceps' although the content is proximal, so check how cases are routed to it.

- Missing variants: All-arthroscopic suprapectoral tenodesis

### knee_arthroscopy (ship)

Accurate, safe and well organized, with correct portal, interval and nerve teaching across meniscal variants. Missing only non-meniscal arthroscopy variants.

- Missing variants: Loose body removal / chondroplasty; Synovectomy / septic knee washout

### partial_meniscectomy (ship)

Accurate and safe, with good repair-versus-resect teaching and root/OA caveats. Only minor wording fixes are needed.

- Missing variants: Irreparable displaced bucket-handle tear (resection); Discoid lateral meniscus saucerization

### trigger_finger_release (ship)

Accurate, safe adult A1 release brief with correct incision landmarks, A2/A4 and oblique-pulley preservation, thumb radial digital nerve course and Green grading. A pediatric trigger thumb variant would round it out.

- Missing variants: Pediatric trigger thumb (A1 release, Notta nodule, no injection)

