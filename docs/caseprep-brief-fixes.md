# CasePrep brief fixes, 2026-12-11

Every issue in the 2026-12-10 grades (`docs/caseprep-brief-grades.md`) was worked through by a clinical reviewer agent, one subspecialty at a time, using its own orthopaedic knowledge. **All edits need surgeon confirmation.** Each edited brief has a `revisions` entry; new facts the evidence did not support are cited to `R#` evidence lines marked "Claude review 2026-12-11, needs surgeon confirmation". Corrections that came from wrong evidence are also in `data/caseprep/briefs/evidence_overrides.json`, so a regeneration keeps them.

The 15 briefs that had a critical issue or a rework verdict were then graded again by fresh graders who had not seen the fixes. All 15 came back with **0 critical issues**; the 24 major issues they found were fixed as well (one plantar-fascia portal detail was softened to "confirm with the attending"). The other 74 briefs were fixed but not regraded.

| Brief | Grade before | Fixed | Declined | Variants added | Regrade after fixes |
|---|---|---|---|---|---|
| acdf | ship_after_fixes, 0/1/5 | 7 | 0 | - |  |
| acetabulum_fracture_orif_anterior | ship_after_fixes, 0/5/5 | 21 | 0 | acpht_quadrilateral: anterior column-posterior hemitransverse with quadrilateral plate displacement (modified Stoppa, infrapectineal buttress) |  |
| acetabulum_fracture_orif_posterior | ship_after_fixes, 0/1/3 | 5 | 0 | - |  |
| achilles_tendon_repair | ship_after_fixes, 0/1/1 | 5 | 0 | percutaneous_acute (Percutaneous / minimally invasive acute repair (jig-assisted)) |  |
| acl_reconstruction | ship_after_fixes, 0/2/1 | 4 | 1 | Adolescent near skeletal maturity (transphyseal soft-tissue graft), Quadriceps tendon autograft |  |
| ankle_arthrodesis | ship, 0/0/0 | 1 | 0 | arthroscopic (Arthroscopic ankle arthrodesis) |  |
| ankle_fracture_orif | ship, 0/0/1 | 1 | 0 | - |  |
| bimalleolar_ankle_orif | ship_after_fixes, 0/1/1 | 3 | 0 | - |  |
| both_bone_forearm_fracture_orif | ship, 0/0/2 | 2 | 0 | - |  |
| boxers_fracture_orif | ship_after_fixes, 0/1/3 | 4 | 0 | - |  |
| calcaneus_fracture_orif | ship_after_fixes, 0/1/2 | 4 | 0 | tongue_type_percutaneous: Displaced tongue-type: urgent Essex-Lopresti percutaneous fixation |  |
| carpal_tunnel_release | ship, 0/0/0 | 0 | 0 | - |  |
| cervical_laminectomy_fusion | ship_after_fixes, 0/3/2 | 5 | 0 | Extension to C2 only (cranial anchor, C1 spared), Extension across the cervicothoracic junction to T1-T2 (C7/T1 pedicle screws) |  |
| clavicle_fracture_orif | ship, 0/0/4 | 3 | 1 | - |  |
| cmc_arthroplasty | ship_after_fixes, 0/1/3 | 11 | 0 | early_disease |  |
| cubital_tunnel_release | ship_after_fixes, 0/2/1 | 5 | 0 | revision |  |
| ddh_surgery | ship_after_fixes, 0/2/5 | 6 | 1 | Isolated pelvic and/or femoral osteotomy for residual dysplasia after prior reduction (no open reduction), Pavlik harness management (0-6 months) |  |
| distal_biceps_tendon_repair | ship_after_fixes, 2/1/2 | 5 | 0 | chronic_graft (Chronic retracted rupture needing graft reconstruction (e.g., Achilles or hamstring allograft)) | ship_after_fixes, 0 critical / 1 major (fixed) |
| distal_biceps_tenodesis_proximal | ship, 0/0/2 | 2 | 0 | arthroscopic_suprapectoral (All-arthroscopic suprapectoral tenodesis) |  |
| distal_femur_fracture_orif | ship, 0/0/2 | 2 | 0 | - |  |
| distal_femur_periprosthetic_orif | ship, 0/0/4 | 4 | 0 | - |  |
| distal_humerus_fracture_orif | ship_after_fixes, 0/4/2 | 16 | 0 | coronal_shear |  |
| distal_radius_fracture_orif | ship_after_fixes, 0/1/3 | 9 | 2 | dorsal_plate |  |
| dupuytren_fasciectomy | ship_after_fixes, 2/1/0 | 3 | 0 | - | ship_after_fixes, 0 critical / 1 major (fixed) |
| elbow_arthroscopy | ship_after_fixes, 0/1/1 | 2 | 0 | valgus_extension_overload (Posteromedial impingement / valgus extension overload in throwers (limited olecranon osteophyte resection to protect the UCL)) |  |
| extensor_tendon_repair | ship_after_fixes, 0/1/2 | 4 | 0 | zone4, thumb |  |
| fasciotomy_leg | ship, 0/0/1 | 1 | 0 | - |  |
| femoral_neck_fracture_orif_young | ship_after_fixes, 0/2/3 | 14 | 0 | - |  |
| femoral_shaft_fracture_orif | ship_after_fixes, 0/1/4 | 9 | 0 | - |  |
| femoral_shaft_im_nail | ship, 0/0/2 | 2 | 0 | - |  |
| flexor_tendon_repair | ship_after_fixes, 0/2/0 | 2 | 1 | fpl_thumb, zone5_wrist |  |
| galeazzi_fracture_orif | ship, 0/0/1 | 4 | 0 | - |  |
| hallux_valgus_correction | ship_after_fixes, 1/2/1 | 4 | 2 | first_mtp_arthrodesis (First MTP arthrodesis (severe deformity, MTP arthritis, inflammatory arthritis, revision)) | ship_after_fixes, 0 critical / 4 major (fixed) |
| high_tibial_osteotomy | ship_after_fixes, 1/1/2 | 8 | 0 | - | ship_after_fixes, 0 critical / 2 major (fixed) |
| hip_arthroscopy | ship_after_fixes, 0/2/3 | 5 | 0 | - |  |
| hip_disarticulation | ship_after_fixes, 0/3/3 | 12 | 0 | nsti_sepsis, paraplegic_pressure_ulcer |  |
| hip_hemiarthroplasty | ship_after_fixes, 0/1/2 | 29 | 0 | posterior_approach: posterior approach hemiarthroplasty (rotator and capsule release and repair, sciatic protection, posterior precautions) |  |
| humeral_shaft_fracture_orif | rework, 0/5/1 | 21 | 1 | anterolateral_prox_mid | ship_after_fixes, 0 critical / 1 major (fixed) |
| humerus_im_nail | ship_after_fixes, 0/5/3 | 27 | 1 | - |  |
| intertrochanteric_hip_fracture_orif | ship_after_fixes, 0/1/1 | 2 | 0 | - |  |
| knee_arthroscopy | ship, 0/0/1 | 1 | 1 | Septic knee: arthroscopic irrigation and debridement |  |
| lateral_ankle_ligament_repair | ship_after_fixes, 0/2/3 | 5 | 0 | graft_reconstruction (Anatomic graft reconstruction (revision, poor tissue, generalized ligamentous laxity, high BMI)) |  |
| lateral_epicondylitis_release | ship_after_fixes, 0/2/2 | 5 | 0 | - |  |
| lisfranc_orif | ship_after_fixes, 0/1/0 | 2 | 0 | - |  |
| meniscus_repair | ship_after_fixes, 0/4/3 | 13 | 0 | Medial meniscus ramp lesion (meniscocapsular separation), Lateral meniscus posterior root tear (usually with ACL tear) |  |
| metacarpal_fracture_orif | ship_after_fixes, 0/1/1 | 2 | 0 | transverse_shaft, thumb_base |  |
| monteggia_fracture_orif | rework, 0/3/0 | 12 | 0 | posterior_fracture_dislocation | ship_after_fixes, 0 critical / 1 major (fixed) |
| mpfl_reconstruction | ship_after_fixes, 0/2/2 | 7 | 0 | Skeletally immature MPFL reconstruction (open physes) |  |
| olecranon_fracture_orif | ship, 0/0/1 | 2 | 0 | - |  |
| partial_meniscectomy | ship, 0/0/3 | 5 | 0 | Irreparable displaced bucket-handle tear (resection), Discoid lateral meniscus saucerization |  |
| patella_fracture_orif | ship_after_fixes, 0/1/3 | 4 | 1 | - |  |
| patellar_tendon_repair | ship, 0/0/1 | 3 | 0 | - |  |
| pelvis_ring_fracture_orif | rework, 1/4/5 | 75 | 0 | lc2_crescent: LC-II crescent fracture-dislocation, anterior_percutaneous: ramus screw, anterior external fixator or INFIX | ship_after_fixes, 0 critical / 3 major (fixed) |
| periacetabular_osteotomy | ship_after_fixes, 0/1/2 | 3 | 0 | - |  |
| periprosthetic_hip_fracture_orif | ship_after_fixes, 0/2/1 | 8 | 0 | b2_b3_revision: Vancouver B2/B3 loose stem, revision to long tapered fluted or diaphyseal-engaging stem plus cerclage, ag_trochanter: Vancouver AG displaced greater trochanter fracture (claw plate or cable-grip) |  |
| perthes_disease_surgery | ship_after_fixes, 0/2/3 | 5 | 0 | Shelf acetabuloplasty (labral support) for an older child or extruded head |  |
| pilon_ankle_fracture_orif | ship, 0/0/2 | 2 | 0 | - |  |
| plantar_fasciitis_release | rework, 1/2/3 | 23 | 0 | gastroc_recession (Gastrocnemius recession (isolated or combined) for recalcitrant plantar fasciitis with gastrocnemius contracture), release_baxter_decompression (Partial plantar fascia release combined with Baxter nerve (first branch of lateral plantar nerve) decompression) | ship_after_fixes, 0 critical / 1 major (fixed) |
| posterior_lumbar_decompression_fusion | ship_after_fixes, 0/2/3 | 5 | 0 | Interbody fusion (TLIF/PLIF) with its own steps and dangers |  |
| posterior_spinal_fusion_scoliosis | rework, 0/3/4 | 7 | 0 | Lenke 3/6 double major (fuse both curves, LIV L3 or L4), Lenke 5 thoracolumbar/lumbar curve (selective lumbar fusion, LIV L3 or L4), Neuromuscular scoliosis with fusion to pelvis (S2AI or iliac fixation) | ship_after_fixes, 0 critical / 1 major (fixed) |
| proximal_humerus_fracture_orif | ship, 0/0/1 | 1 | 0 | - |  |
| quadriceps_tendon_repair | ship_after_fixes, 0/1/3 | 13 | 0 | Midsubstance rupture: end-to-end repair |  |
| radial_head_fracture_orif | ship_after_fixes, 0/2/2 | 10 | 0 | - |  |
| radial_shaft_fracture_orif | ship, 0/0/2 | 7 | 0 | - |  |
| reverse_shoulder_arthroplasty | ship_after_fixes, 0/2/2 | 6 | 0 | proximal_humerus_fracture, glenoid_bone_loss, revision_to_rsa |  |
| revision_tha | ship_after_fixes, 0/1/4 | 9 | 0 | head_liner_exchange, recurrent_instability |  |
| revision_tka | ship_after_fixes, 0/2/5 | 7 | 2 | acute_pji_dair |  |
| rotator_cuff_repair | ship_after_fixes, 0/1/3 | 6 | 1 | - |  |
| scaphoid_fracture_orif | ship_after_fixes, 1/0/2 | 3 | 0 | dorsal_percutaneous | ship_after_fixes, 0 critical / 1 major (fixed) |
| scfe_pinning | ship_after_fixes, 0/3/3 | 6 | 0 | - |  |
| shoulder_arthroscopy | rework, 0/2/3 | 5 | 2 | Anterior instability: arthroscopic Bankart repair, Adhesive capsulitis: arthroscopic capsular release | ship_after_fixes, 0 critical / 3 major (fixed) |
| subtrochanteric_femur_fracture_im_nail | ship_after_fixes, 0/3/2 | 6 | 0 | pathologic_metastatic: metastatic or tumour subtrochanteric fracture (staging, biopsy, embolization, long CMN vs proximal femoral replacement) |  |
| supracondylar_humerus_fracture_pediatric | ship_after_fixes, 0/1/2 | 3 | 0 | Gartland type IV (multidirectionally unstable) fracture |  |
| tendon_transfer_hand | rework, 1/4/2 | 28 | 0 | pin_palsy, eip_to_epl | ship_after_fixes, 0 critical / 2 major (fixed) |
| tha_anterior | ship_after_fixes, 0/1/2 | 3 | 0 | - |  |
| tha_lateral | ship_after_fixes, 0/1/2 | 7 | 0 | femoral_neck_fracture |  |
| tha_posterior | ship_after_fixes, 0/3/3 | 7 | 0 | femoral_neck_fracture, conversion_failed_fixation |  |
| tibial_plateau_fracture_orif | ship_after_fixes, 0/1/3 | 4 | 1 | - |  |
| tibial_shaft_fracture_orif | rework, 0/4/3 | 16 | 0 | open_im_nail: Open fracture: irrigation and debridement plus IM nail | ship_after_fixes, 0 critical / 2 major (fixed) |
| tibial_shaft_im_nail | ship_after_fixes, 1/2/3 | 8 | 0 | - | ship_after_fixes, 0 critical / 1 major (fixed) |
| tka | ship_after_fixes, 0/1/4 | 6 | 0 | - |  |
| total_ankle_arthroplasty | rework, 1/3/1 | 6 | 0 | varus, fusion_conversion | ship_after_fixes, 0 critical / 1 major (fixed) |
| total_shoulder_arthroplasty | ship_after_fixes, 0/1/4 | 11 | 0 | young_hemi_ream_run |  |
| triceps_tendon_repair | ship, 0/0/0 | 0 | 0 | - |  |
| trigger_finger_release | ship, 0/0/0 | 1 | 0 | pediatric_thumb |  |
| trimalleolar_ankle_orif | ship, 0/0/1 | 1 | 0 | - |  |
| ulnar_shaft_fracture_orif | ship, 0/0/1 | 1 | 0 | - |  |
| wrist_arthroscopy_tfcc | ship, 0/0/2 | 3 | 0 | - |  |
| wrist_ganglion_excision | ship, 0/0/2 | 4 | 0 | - |  |

Totals: 651 edits, 18 issues declined, 69 variants added. Grade before is verdict, critical/major/minor.

## For the surgeon

- **hallux_valgus_correction, iatrogenic hallux varus:** the fix agent kept the tested board answer (fibular sesamoid excision); the regrader called excessive medial eminence resection and overcorrection the more common cause, and that edit was applied. Pick one.
- `grade.py --apply-status` reads the 12-10 grades, which predate these fixes. Do not run it on these briefs; regrade first or mark them reviewed.

## Declined issues (the reviewer judged the grader wrong or debatable)

- **acl_reconstruction** `missing_variants: Allograft / revision ACL reconstruction` (variant): Revision is usually booked as its own case with staged bone grafting and malalignment workup; not added here to stay within 5 variants.
- **clavicle_fracture_orif** `common.must_know[2]` (minor): >2 cm shortening is the standard tested nonunion risk factor (F3); >15 mm is the separate operative-indication threshold. Both are board facts in different contexts.
- **ddh_surgery** `common.steps[1]` (minor): Brief matches the tested teaching in its evidence (5-6 mm acceptable, over 6 mm predicts failure); published thresholds range 5-7 mm, so debatable.
- **distal_radius_fracture_orif** `common.must_know[5]` (minor): Vitamin C for CRPS is a tested board fact (cited F4, F9, tested 3x core); grader confidence low; left as standard teaching.
- **distal_radius_fracture_orif** `common.indication[2]` (minor): Age 60 cutoff is the tested board fact cited (F17) and matches meta-analyses using age 60; AAOS 65 is an alternative, not an error.
- **flexor_tendon_repair** `variants[1].decisions[0]` (major): Epitendinous-only repair for 60-75% width is a tested board fact (F3, tested 2x core; D40) and is still a repair, so it does not conflict with repairing lacerations over 60%.
- **hallux_valgus_correction** `common.must_know[5]` (major): F10 is a tested board fact (2x) naming fibular sesamoid excision as the most common cause; sources differ, so the brief keeps the board answer.
- **hallux_valgus_correction** `missing_variants[1]` (missing_variant): Akin is an adjunct added to whichever correction is done, so it is covered as a common decision rather than a separate variant.
- **humeral_shaft_fracture_orif** `common.indication[5]` (minor): Brachial plexus injury is listed among absolute indications in standard board teaching (F14, F22); brief matches tested fact.
- **humerus_im_nail** `common.indication[1]` (minor): Brachial plexus injury is listed among absolute indications in standard board teaching (D3, F14, F22); brief matches tested fact.
- **knee_arthroscopy** `missing_variants: Loose body removal / chondroplasty` (variant): Uses the default portals and survey; septic washout took the fifth variant slot as the more distinct case. 'debridement' removed from the meniscectomy variant instead.
- **patella_fracture_orif** `common.oral_questions[5]` (major): Anterior reattachment is the tested answer (Marder biomechanics, evidence D40/D78); posterior-margin teaching is older and debated, so not clearly wrong.
- **revision_tka** `variants[0].critical_moments[2]` (minor): Tested board facts in evidence: sleeves need circumferential containment, cones suit uncontained metaphyseal defects; keep.
- **revision_tka** `missing_variants: Second-stage reimplantation after spacer` (missing_variant): Brief already at 5 variants after adding DAIR; reimplantation follows the aseptic reconstruction steps, so a decision line was added to the infection variant instead.
- **rotator_cuff_repair** `common.decisions[0]` (minor): The 12-15 mm AP threshold is repeated across the evidence (three lines) and the grader's confidence is low; double-row in a 15 mm tear is not harmful. Left for surgeon review.
- **shoulder_arthroscopy** `common.decisions[1]` (minor): The 12-15 mm AP threshold appears in the evidence and grader confidence is low; double-row for a 15 mm tear is not harmful. Same line in variants[0].decisions[0] left too. For surgeon review.
- **shoulder_arthroscopy** `missing_variants: Distal clavicle excision / isolated biceps tenodesis` (variant): Five-variant cap; Bankart and capsular release change the operation more, and proximal biceps tenodesis has its own brief.
- **tibial_plateau_fracture_orif** `variants[0].decisions[0]` (major): Depression >10 mm (Ringus) is the tested board fact F9; Gardner's >6 mm is a second accepted threshold, so >10 mm is not wrong.

## Critical fixes

- **distal_biceps_tendon_repair** `common.plan`: "Anatomic reattachment of the ruptured distal biceps to the ulnar tuberosity with a button-based construct, protecting LABCN, PIN and recurrent radial vessels, f" → "Anatomic reattachment of the ruptured distal biceps to the ulnar aspect of the radial tuberosity with a button-based construct, protecting LABCN, PIN and recurrent radial vessels, followed by splint t"
- **distal_biceps_tendon_repair** `variants[0].critical_moments[1]`: "{"step": "Dock the tendon on the ulnar tuberosity with forearm supinated and elbow flexed.", "check": "Lateral fluoro shows flush button; tendon docked on ulnar" → "{"step": "Dock the tendon on the ulnar aspect of the radial tuberosity with forearm supinated and elbow flexed.", "check": "Lateral fluoro shows flush button; tendon docked on ulnar aspect; pull test "
- **dupuytren_fasciectomy** `common.danger[1]`: "Expect the bundle lateral and deep to the spiral cord distal to the MCP; verify its position before cutting." → "Distal to the MCP the cord runs lateral and deep, pulling the bundle midline and superficial; verify its position before cutting."
- **dupuytren_fasciectomy** `variants[0].critical_moments[1]`: "Bundle lies lateral and deep to the cord distal to the MCP; confirm before cutting." → "The cord runs lateral and deep, so the bundle is displaced midline and superficial near the palmodigital junction; trace it before cutting."
- **hallux_valgus_correction** `variants[0].critical_moments[0]`: "{"step": "Make the chevron osteotomy and translate the head medially, leaving a lateral hinge.", "check": "AP fluoro shows IMA corrected and head congruent with" → "{"step": "Complete the chevron osteotomy and translate the capital fragment laterally, about 3-5 mm or up to half the shaft width, then fix it.", "check": "AP fluoro shows IMA corrected and head congr"
- **high_tibial_osteotomy** `variants[1].approach_notes[1]`: "{"text": "Fibular osteotomy at the level of the planned wedge allows the lateral wedge to close.", "cite": ["K"]}" → "{"text": "Release the fibula by a separate shaft osteotomy at the middle-distal third, or by PTFJ release. Never cut at the fibular neck (peroneal nerve).", "cite": ["R1"]}"
- **high_tibial_osteotomy** `variants[1].danger[1]`: "{"structure": "Proximal tibiofibular joint", "when": "Fibular work near the PTFJ.", "protect": "Avoid unnecessary disruption of the PTFJ during fibular osteotom" → "{"structure": "Proximal tibiofibular joint and fibular neck", "when": "Fibular release for the closing wedge.", "protect": "Release the PTFJ deliberately or cut the fibular shaft distally. Never osteo"
- **pelvis_ring_fracture_orif** `variants[1].approach_name`: "Percutaneous iliosacral (open Kocher-Langenbeck if closed reduction fails)" → "Percutaneous iliosacral screws (open: anterior lateral window or prone posterior approach if closed reduction fails)"
- **pelvis_ring_fracture_orif** `variants[1].approach_notes[1]`: "text: Open reduction via Kocher-Langenbeck when closed reduction is not achieved." → "text: If closed reduction fails, open the SI joint anteriorly through the lateral ilioinguinal window, or prone through a vertical incision lateral to the PSIS."
- **pelvis_ring_fracture_orif** `variants[1].decisions[1]`: "title: Percutaneous or open? | text: Open Kocher-Langenbeck when closed reduction fails; percutaneous when the corridor is verified on fluoroscopy." → "title: Percutaneous or open? | text: Percutaneous when closed reduction is anatomic and the CT corridor is safe; open through the lateral window or posterior approach when it is not."
- **plantar_fasciitis_release** `common.approach.intervals[1]`: "{"text": "Deep plane between abductor hallucis and quadratus plantae to reach the central band; Baxter nerve lies in this plane."}" → "{"text": "Stay plantar to abductor hallucis and retract it dorsally to expose the medial plantar fascia; Baxter nerve lies deeper, between abductor and quadratus plantae."}"
- **scaphoid_fracture_orif** `common.steps[2].text`: "Reduce; correct humpback by extending the proximal pole with the lunate and flexing the distal pole. Goal: restored alignment and carpal kinematics." → "Reduce; flex the proximal pole and lunate (radiolunate pin if needed) and extend the distal pole to correct the humpback. Graft the volar defect."
- **tendon_transfer_hand** `variants[1].id`: "pin_radial" → "high_radial"
- **tendon_transfer_hand** `variants[1].label`: "High radial (PIN) palsy: wrist, finger and thumb extension" → "High radial palsy: wrist, finger and thumb extension"
- **tendon_transfer_hand** `variants[1].your_case`: "Persistent PIN palsy over 12 months or after failed repair, with wrist, finger and thumb drop." → "Persistent high radial nerve palsy over 12 months or after failed repair, with wrist, finger and thumb drop."
- **tibial_shaft_im_nail** `common.postop.red_flags[1]`: "New EHL weakness or first webspace numbness: deep peroneal neurapraxia." → "New EHL weakness or first web-space numbness: assume anterior compartment syndrome; examine, measure pressures, call the attending now."
- **total_ankle_arthroplasty** `variants[1].critical_moments[1]`: "{"step": "Medial soft-tissue release or deltoid assessment as needed.", "check": "Ankle stable to varus and valgus stress on trial and neutral alignment held."," → "{"step": "Release the tight lateral side and restore medial support (deltoid reconstruction, medializing calcaneal osteotomy) as needed.", "check": "Ankle stable to varus and valgus stress on trial an"
