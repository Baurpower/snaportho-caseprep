"""Correct clinically wrong statements in certified CasePrep content (2026-12-03 audit).

Exact-string replacements applied to every copy under data/ (certified payloads,
modules, exports, playbooks), then each touched procedure's manifest
``source_payload_hash`` is recomputed so the curated store keeps loading it.
Idempotent: re-running after a successful pass changes nothing.

Usage: python scripts/fix_certified_clinical_errors.py [--check]
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SKIP_DIRS = {"approach_library"}  # newer AO/OB-sourced packets; already correct
SUFFIXES = {".json", ".jsonl", ".yaml", ".yml", ".pre_harden_v2"}

SUPINATE_HENRY = (
    "fully supinate the forearm so the PIN moves laterally away from the field, then detach "
    "supinator subperiosteally from its insertion on the radius"
)

FIXES: list[tuple[str, str]] = [
    # ── Supracondylar humerus: AIN, not radial, is the most common nerve palsy ──
    (
        "A: Radial nerve (most common). Document wrist extension and thumb extension/abduction "
        "(first dorsal web sensation also). Neurapraxia is common but must be recorded.",
        "A: Anterior interosseous nerve (most common; radial nerve is second). Document FPL and "
        "index FDP flexion ('OK' sign), wrist/thumb extension (radial), and finger abduction "
        "(ulnar) before and after reduction/pinning. Most are neurapraxias but must be recorded.",
    ),
    # ── Distal radius: FCR approach plane ──
    (
        "Internervous plane in FCR approach between FCR (median n.) and FPL (AIN).",
        "FCR (modified Henry) approach works through the FCR sheath, between FCR ulnarly and the "
        "radial artery radially; the classic Henry internervous plane is brachioradialis "
        "(radial n.) and FCR (median n.).",
    ),
    # ── Henry approach: supinate (not pronate) to protect the PIN ──
    (
        "Lies in supinator; pronation moves it away.",
        "Lies in supinator; supination moves it laterally away from a Henry exposure.",
    ),
    (
        "If Henry needed, fully pronate forearm before incising supinator mid-belly.",
        "If proximal Henry extension is needed, " + SUPINATE_HENRY + ".",
    ),
    (
        "A: Fully pronate the forearm before incising supinator mid-belly; limit proximal extension "
        "for pure FCR cases.",
        "A: Fully supinate the forearm so the PIN moves laterally away, then detach supinator "
        "subperiosteally from its radial insertion; limit proximal extension for pure FCR cases.",
    ),
    (
        "For Henry extension, pronate forearm to protect PIN in supinator.",
        "For Henry extension, supinate the forearm to carry the PIN in supinator away from the field.",
    ),
    (
        "PIN in Henry/supinator - pronate fully before mid-belly split;",
        "PIN in Henry/supinator - supinate fully and detach supinator from its radial insertion;",
    ),
    (
        "Deep: pronate the forearm to move the PIN laterally/posteriorly in supinator before incising "
        "the supinator mid-belly for plate placement.",
        "Deep: fully supinate the forearm to move the PIN laterally away, then detach supinator "
        "subperiosteally from its radial insertion for plate placement.",
    ),
    (
        "incising the supinator without pronation or identification risks direct injury.",
        "incising the supinator without full supination or identification risks direct injury.",
    ),
    (
        "For Henry: fully pronate the forearm to translate the PIN posteriorly/laterally, then incise "
        "supinator in its mid-belly over the plate position.",
        "For Henry: " + SUPINATE_HENRY + ".",
    ),
    (
        "PIN in supinator deep (pronation protects).",
        "PIN in supinator deep (full supination protects).",
    ),
    (
        "Injury to PIN in supinator during Henry approach (failure to pronate or incise too anteriorly "
        "in supinator)",
        "Injury to PIN in supinator during Henry approach (failure to fully supinate, or splitting "
        "supinator instead of detaching its radial insertion)",
    ),
    (
        "A: Fully pronate the forearm to translate the PIN posteriorly and laterally before incising "
        "the supinator mid-belly.",
        "A: Fully supinate the forearm to move the PIN laterally away, then detach the supinator "
        "subperiosteally from its radial insertion.",
    ),
    (
        "pronate for Henry supinator work to protect PIN",
        "supinate for Henry supinator work to protect PIN",
    ),
    (
        "Deep: pronate the forearm to move the PIN posteriorly in the supinator, then incise the "
        "supinator mid-belly over the planned plate.",
        "Deep: fully supinate the forearm to move the PIN laterally away, then detach supinator "
        "subperiosteally from its radial insertion over the planned plate.",
    ),
    ("PIN (in supinator - pronate to protect)", "PIN (in supinator - supinate to protect)"),
    (
        "Pronation is the key maneuver for PIN safety.",
        "Full supination is the key maneuver for PIN safety.",
    ),
    (
        "- pronate for Henry, limit distal dissection",
        "- supinate for Henry, limit distal dissection",
    ),
    (
        "PIN protection (pronation in Henry, limited distal in Kocher)",
        "PIN protection (supination in Henry; pronation and limited distal dissection in Kocher)",
    ),
    (
        "pronation maneuver, and specific nerve consequences",
        "supination maneuver for Henry, and specific nerve consequences",
    ),
]


# Second pass (2026-12-03 full sweep of all 24 certified payloads). Scoped by
# procedure: applied to data/caseprep/procedures/<id>/ and to that procedure's
# own line in the .jsonl exports, never globally, because several snippets are
# correct in another procedure (e.g. ACL harvest landmarks, meniscus horns).
SCOPED_FIXES: dict[str, list[tuple[str, str]]] = {
    "acetabulum_fracture_orif_anterior": [
        ("middle (between iliopsoas and femoral vessels for pelvic brim / quadrilateral surface / corona mortis), medial (medial to femoral vessels for pubic rami / obturator canal)",
         "middle (between iliopsoas/femoral nerve and external iliac vessels for pelvic brim / quadrilateral surface), medial (medial to the vessels for superior pubic ramus / symphysis / retropubic space, where the corona mortis is found)"),
        ("at risk with lateral dissection over the superior pubic ramus in the middle window",
         "encountered on the superior pubic ramus in the medial (retropubic) window"),
        ("Middle window (pelvic brim / quadrilateral surface / corona mortis)", "Middle window (pelvic brim / quadrilateral surface)"),
        ("Exposes the pelvic brim, quadrilateral surface, and corona mortis (ligate if needed).",
         "Exposes the pelvic brim and quadrilateral surface."),
        ("Medial window (pubic rami / obturator canal)", "Medial window (superior pubic ramus / symphysis / retropubic space)"),
        ("Exposes the superior and inferior pubic rami and obturator canal.",
         "Exposes the superior pubic ramus, symphysis and retropubic space (corona mortis: ligate if needed)."),
        ("Superior and inferior pubic rami", "Superior pubic ramus and symphysis"),
        ("at risk with lateral dissection in the middle window of the ilioinguinal approach",
         "encountered in the medial (retropubic) window of the ilioinguinal approach"),
        ("Identify and ligate or control the vessel(s) early in the middle window",
         "Identify and ligate or control the vessel(s) early in the medial window"),
        ("Failure to identify and control the corona mortis in the middle window",
         "Failure to identify and control the corona mortis in the medial window"),
        ("Middle: pelvic brim / quadrilateral surface / corona mortis, femoral nerve and external iliac vessels. Medial: pubic rami / obturator canal, obturator neurovascular bundle",
         "Middle: pelvic brim / quadrilateral surface, femoral nerve and external iliac vessels. Medial: superior pubic ramus / symphysis, corona mortis, obturator neurovascular bundle"),
        ("Encountered in the middle window during lateral dissection over the ramus.",
         "Encountered in the medial window over the superior ramus."),
        ("Middle window between iliopsoas and femoral vessels for brim/quadrilateral/corona (corona bleed + femoral n/vessel retraction risk). Medial window for rami/obturator (obturator bundle risk).",
         "Middle window between iliopsoas/femoral nerve and external iliac vessels for brim/quadrilateral (femoral n/vessel retraction risk). Medial window for superior ramus/symphysis (corona mortis bleed + obturator bundle risk)."),
        ("Corona mortis in middle window:", "Corona mortis in medial window:"),
    ],
    "acetabulum_fracture_orif_posterior": [
        ("Superior gluteal neurovascular bundle: at risk if the gluteus maximus split is extended too far proximally (superior gluteal n. exits the greater sciatic notch).",
         "Inferior gluteal nerve: at risk if the gluteus maximus split is extended too far proximally (denervates the upper maximus). The superior gluteal neurovascular bundle exits the greater sciatic notch and is at risk from retractors or dissection at the notch."),
        ("Exits the greater sciatic notch and supplies gluteus medius/minimus; at risk if the gluteus maximus split is carried too far proximally toward the notch.",
         "Exits the greater sciatic notch above piriformis and supplies gluteus medius/minimus; at risk from retractors or dissection at the notch, especially with superior exposure of the posterior column. A maximus split carried too far proximally endangers the inferior gluteal nerve instead."),
        ("Limit the proximal extent of the gluteus maximus split. Identify the bundle if exposure must extend superiorly. Use blunt dissection in the proximal gluteal interval.",
         "Avoid sharp retractors in the greater sciatic notch and identify the bundle if exposure must extend superiorly. Limit the proximal maximus split to protect the inferior gluteal nerve."),
        ("Proximal gluteus maximus split in Kocher-Langenbeck", "Greater sciatic notch in Kocher-Langenbeck"),
        ("Limit proximal split to protect superior gluteal structures.",
         "Limit the proximal split to protect the inferior gluteal nerve branches to the upper maximus."),
        ("Extending the gluteus maximus split too far proximally toward the greater sciatic notch, injuring the superior gluteal neurovascular bundle and causing abductor weakness or bleeding.",
         "Extending the gluteus maximus split too far proximally (inferior gluteal nerve injury), or placing retractors in the greater sciatic notch and injuring the superior gluteal neurovascular bundle (abductor weakness or bleeding)."),
        ("Q: What is the superior gluteal neurovascular bundle and how is it protected in the gluteus maximus split of Kocher-Langenbeck? A: The superior gluteal bundle exits the greater sciatic notch and supplies the abductors. Limit the proximal extent of the gluteus maximus split; identify the bundle if superior exposure is required. Proximal extension risks abductor denervation or bleeding.",
         "Q: Which gluteal neurovascular structures are at risk in Kocher-Langenbeck and how are they protected? A: The inferior gluteal nerve is at risk if the gluteus maximus split is carried too far proximally, so limit the split. The superior gluteal bundle exits the greater sciatic notch and supplies the abductors; avoid retractors in the notch and identify it if superior exposure is required. Injury risks abductor denervation or bleeding."),
        ("(limit proximal for superior gluteal)", "(limit proximal split for the inferior gluteal nerve)"),
        ("Limit proximal split to protect superior gluteal neurovascular bundle exiting the greater sciatic notch.",
         "Limit the proximal split to protect the inferior gluteal nerve; protect the superior gluteal neurovascular bundle at the greater sciatic notch."),
        ("Superior gluteal neurovascular bundle (if split too proximal)",
         "Inferior gluteal nerve (if maximus split too proximal); superior gluteal bundle (at the sciatic notch)"),
        ("proximal limit protects the superior gluteal structures.", "proximal limit protects the inferior gluteal nerve."),
        ("Superior gluteal neurovascular bundle: limit proximal gluteus maximus split; proximal extension risks abductor denervation or bleeding.",
         "Inferior gluteal nerve: limit the proximal gluteus maximus split. Superior gluteal bundle: avoid retractors in the greater sciatic notch (abductor denervation or bleeding)."),
    ],
    "acl_reconstruction": [
        ("just anterior to the posterior horn of the lateral meniscus and medial to the lateral tibial spine",
         "in line with the posterior edge of the anterior horn of the lateral meniscus and medial to the lateral tibial spine"),
        ("lateral meniscus posterior horn is adjacent to the ACL tibial footprint",
         "lateral meniscus anterior horn/root is adjacent to (and partly blends with) the ACL tibial footprint"),
        ("Lateral meniscus posterior horn / root (adjacent to tibial footprint)", "Lateral meniscus anterior horn / root (adjacent to tibial footprint)"),
        ("The posterior horn of the lateral meniscus is immediately adjacent to the ACL tibial footprint",
         "The anterior horn/root of the lateral meniscus is immediately adjacent to the ACL tibial footprint"),
        ("Identify the posterior horn under direct vision before tibial tunnel drilling.",
         "Identify the lateral meniscus anterior root under direct vision before tibial tunnel drilling."),
        ("Lateral meniscus posterior horn tear or root avulsion", "Lateral meniscus anterior root injury or avulsion"),
        ("Iatrogenic injury to the lateral meniscus posterior horn or root while preparing", "Iatrogenic injury to the lateral meniscus anterior root while preparing"),
        ("Tibial: center of plateau anterior to lateral meniscus posterior horn.", "Tibial: in line with the posterior edge of the lateral meniscus anterior horn."),
        ("Q: Describe the relationship of the lateral meniscus posterior horn to the ACL tibial footprint and the risk during tunnel placement. A: The posterior horn is immediately adjacent to the footprint.",
         "Q: Describe the relationship of the lateral meniscus anterior horn to the ACL tibial footprint and the risk during tunnel placement. A: The anterior horn/root is immediately adjacent to the footprint."),
        ("Tibial footprint is anterior to the posterior horn of the lateral meniscus.", "Tibial footprint is in line with the posterior edge of the lateral meniscus anterior horn."),
        ("Lateral meniscus posterior horn/root", "Lateral meniscus anterior horn/root"),
    ],
    "distal_femur_fracture_orif": [
        ("Tibial tubercle and pes anserinus for harvest; portals for notch and footprint access.",
         "Adductor tubercle, lateral epicondyle and joint line for plate position and articular reduction."),
    ],
    "distal_radius_fracture_orif": [
        ("Tibial tubercle and pes anserinus for harvest; portals for notch and footprint access.",
         "Radial styloid and watershed line for plate position."),
        ("Establishes the internervous plane between FCR (median) and FPL (AIN).",
         "No true internervous plane; works through the FCR sheath between FCR and the radial artery."),
        ("Use 23 degree elevated lateral or skyline views to confirm screw lengths and avoid penetration.",
         "Use the dorsal tangential (skyline) view to confirm dorsal screw lengths; the ~20-25 degree elevated lateral excludes intra-articular screws."),
    ],
    "femoral_shaft_fracture_orif": [
        ("Develop plane anterior to vastus lateralis or split it.",
         "Split vastus lateralis or elevate it from the lateral intermuscular septum along its posterior border."),
        ("use hip flexion/knee flexion if needed for relaxation", "use hip extension/knee flexion if needed for relaxation"),
        ("consider hip/knee flexion for relaxation in some positions", "consider hip extension with knee flexion to relax the nerve"),
        ("consider hip flexion/knee flexion for relaxation in some setups", "consider hip extension with knee flexion to relax the nerve"),
    ],
    "hallux_valgus_correction": [
        ("lateral plantar nerve (proper digital branch to hallux) at risk",
         "lateral plantar digital nerve of the hallux (first common plantar digital n., medial plantar n.) at risk"),
        ("the lateral plantar nerve (proper digital branch) to the hallux",
         "the lateral plantar digital nerve of the hallux (from the medial plantar nerve)"),
        ("Lateral plantar nerve (to hallux):", "Lateral plantar digital nerve of the hallux (medial plantar n.):"),
        ("A: Lateral plantar nerve (proper digital branch to the hallux).",
         "A: The lateral plantar digital nerve of the hallux (from the first common plantar digital nerve, a medial plantar nerve branch)."),
        ("Lateral plantar nerve (proper digital branch to hallux)", "Lateral plantar digital nerve of the hallux (medial plantar n. branch)"),
        ("Injury to lateral plantar nerve or dorsal", "Injury to the lateral plantar digital nerve of the hallux or dorsal"),
        ("Lateral plantar nerve (proper digital to hallux)", "Lateral plantar digital nerve of the hallux"),
        ("Lateral plantar nerve to hallux (numbness/neuropathy)", "Lateral plantar digital nerve of the hallux (numbness/neuropathy)"),
    ],
    "hip_hemiarthroplasty": [
        ("Acetabulum may be reamed lightly for bipolar if cartilage poor.",
         "The acetabulum is not reamed; size the head to the native acetabulum. Poor acetabular cartilage favors THA."),
    ],
    "humeral_shaft_fracture_orif": [
        ("exits spiral groove ~4-7 cm from acromion? (posterior to anterolateral at mid/distal third junction)",
         "crosses the posterior humerus in the spiral groove (~20 cm proximal to the medial and ~14 cm proximal to the lateral epicondyle)"),
        ("musculocutaneous lateral, radial medial", "musculocutaneous medial, radial lateral"),
        ("(musculocutaneous laterally, radial medially)", "(musculocutaneous medially, radial laterally)"),
        ("8-10 cortices total", "6-8 cortices on each side"),
        ("8-10 cortices", "6-8 cortices"),
    ],
    "meniscus_repair": [
        ("MCL can be tight (pie-crusting or figure-4 position for access)", "MCL can be tight (valgus stress or pie-crusting for access)"),
        ("Use figure-4 position or valgus stress carefully;", "Use valgus stress carefully;"),
    ],
    "monteggia_fracture_orif": [
        ("Bado Type I (anterior radial head dislocation) is most common in adults and children.",
         "Bado Type I (anterior radial head dislocation) is most common overall and in children; Bado II (posterior) predominates in adults."),
        ("Avoid the LCL complex (anterior to the interval) to prevent posterolateral rotatory instability.",
         "Keep the capsulotomy anterior to the LUCL (at or anterior to the radial head equator) to prevent posterolateral rotatory instability."),
        ("the LCL (lateral ulnar collateral ligament) lies anterior to the Kocher interval; violating it causes",
         "the LUCL (lateral ulnar collateral ligament) lies deep to the posterior part of the Kocher interval; keep the capsulotomy anterior to it, since violating it causes"),
        ("If Kocher is needed, stay posterior to the LCL (anconeus-ECU interval) and do not release",
         "If Kocher is needed, use the anconeus-ECU interval, keep the capsulotomy anterior to the LUCL, and do not release"),
        ("Protects the LCL if dissection stays posterior;", "Protects the LUCL if the capsulotomy stays anterior to the radial head equator;"),
        ("Stay posterior to the LCL complex (lateral ulnar collateral ligament);",
         "Keep the capsulotomy anterior to the LUCL (lateral ulnar collateral ligament);"),
        ("The LCL complex lies anterior to this interval; stay posterior to it.",
         "The LUCL lies deep to the posterior part of this interval; keep the capsulotomy anterior to it."),
        ("LCL complex (anterior to the interval - protect)", "LUCL (deep, posterior part of the interval - protect)"),
        ("LCL complex anterior to Kocher interval - stay posterior in anconeus-ECU plane;",
         "LUCL lies deep/posterior in the Kocher interval - keep the capsulotomy anterior to the radial head equator;"),
    ],
    "pelvis_ring_fracture_orif": [
        ("corona mortis (ligate in middle window)", "corona mortis (ligate in medial window)"),
        ("encountered during lateral or middle window dissection in ilioinguinal or Stoppa approaches",
         "encountered in the medial (retropubic) window of the ilioinguinal or during Stoppa dissection"),
        ("LFCN in lateral, corona in middle, obturator/femoral in medial.",
         "LFCN in lateral; femoral nerve/external iliac vessels in middle; corona mortis, obturator bundle and cord/round ligament in medial."),
        ("middle: between iliopsoas and femoral vessels;", "middle: between iliopsoas/femoral nerve and external iliac vessels;"),
        ("Middle window: between iliopsoas and femoral vessels (corona mortis on ramus).",
         "Middle window: between iliopsoas/femoral nerve and external iliac vessels."),
        ("Corona mortis (middle window on ramus)", "Corona mortis (medial window on ramus)"),
    ],
    "plantar_fasciitis_release": [
        ("abductor hallucis weakness", "abductor digiti minimi weakness"),
    ],
    "posterior_lumbar_decompression_fusion": [
        ("the superior half of the undersurface of the lamina above", "the undersurface of the lamina above from about its midpoint down"),
    ],
    "scfe_pinning": [
        ("(typically when physis is closed or near closed)", "(performed while the physis is open)"),
    ],
    "supracondylar_humerus_fracture_pediatric": [
        ("brachial artery and median nerve (AIN) at risk with flexion-type or severely displaced, radial nerve (most common neuropraxia in extension type)",
         "brachial artery and median nerve (AIN; most common neuropraxia, typically with posterolateral displacement), radial nerve (second most common, typically with posteromedial displacement)"),
        ("radial (most common in extension; document wrist and thumb extension), median (AIN branch with flexion-type or anterior displacement; document OK sign)",
         "radial (second most common, with posteromedial displacement; document wrist and thumb extension), median (AIN, most common, with posterolateral displacement; document OK sign)"),
        ("AIN is vulnerable with flexion-type fractures or when the anteriorly displaced proximal fragment spike compresses",
         "AIN is vulnerable with posterolateral displacement of the distal fragment, when the anteriorly displaced proximal fragment spike tents or compresses"),
        ("Most common nerve injury with extension-type supracondylar fractures",
         "Second most common nerve injury (after AIN), typically with posteromedial displacement"),
        ("without anterior superior penetration (chondrolysis risk)", "with bicortical purchase and maximal pin spread at the fracture site"),
        ("On lateral: avoid anterior superior penetration into the joint (chondrolysis).",
         "On lateral: confirm the pins cross the fracture in the center of the distal fragment with bicortical purchase."),
        ("Anterior superior pin penetration on lateral fluoro causing chondrolysis of the capitellum/trochlea",
         "Inadequate pin spread at the fracture site or unicortical purchase causing loss of reduction"),
        ("while minimizing anterior superior pin penetration (chondrolysis) or radial nerve injury?",
         "while maximizing pin spread at the fracture site and avoiding ulnar nerve injury?"),
        ("Lateral: slight anterior trajectory to avoid anterior superior joint penetration; confirm center-center and no breach.",
         "Lateral: pins centered in the distal fragment with bicortical purchase; maximize spread at the fracture site, and avoid a blind medial pin (use a mini-open medial start) to protect the ulnar nerve."),
        ("and anterior superior pin chondrolysis avoidance", "and maximal pin spread at the fracture site"),
        ("Anterior superior pin penetration into the joint (chondrolysis of capitellum/trochlea) - confirm on true lateral fluoro before final seating",
         "Inadequate pin spread or unicortical purchase - confirm bicortical fixation and spread on AP and true lateral fluoro before final seating"),
    ],
    "tha_anterior": [
        ("Quadriceps weakness or foot drop (femoral n.)", "Quadriceps weakness and anteromedial thigh/medial leg numbness (femoral n.)"),
        ("No abductor violation or anterior-only ER release.", "No abductor violation or posterior short external rotator release."),
        ("limited extensibility anterior-onlyly", "limited extensibility for complex femoral or acetabular work"),
        ("No anterior-only structures or abductors are violated.", "No short external rotators or abductors are violated."),
        ("No abductor violation or anterior-only ERs.", "No abductor or short external rotator release."),
        ("No Hardinge, anterior-only, or other approach anatomy", "No Hardinge, posterior, or other approach anatomy"),
    ],
    "tha_posterior": [
        ("cross superficial to the nerve and are detached from the posterior femur.",
         "lie deep to the nerve (which exits below piriformis and runs over obturator internus/gemelli) and are detached from the posterior femur."),
        ("They cross superficial to the sciatic nerve on quadratus femoris.",
         "The sciatic nerve exits below piriformis and runs superficial to obturator internus, the gemelli and quadratus femoris."),
        ("are seen crossing the field superficial to the sciatic nerve.", "are seen deep to the sciatic nerve, which runs over them."),
    ],
}


def _apply_scoped(path: Path, text: str, counts: dict, unscoped_hits: list) -> str:
    """Apply SCOPED_FIXES to a procedure folder file or its own .jsonl line."""
    parts = path.relative_to(DATA).parts
    if parts[:2] == ("caseprep", "procedures") and parts[2] in SCOPED_FIXES:
        for old, replacement in SCOPED_FIXES[parts[2]]:
            counts[(parts[2], old)] += text.count(old)
            text = text.replace(old, replacement)
        return text
    line_scoped = path.suffix == ".jsonl" or path.name.endswith(".pre_harden_v2")
    if line_scoped:
        lines = text.split("\n")
        for index, line in enumerate(lines):
            for pid, pairs in SCOPED_FIXES.items():
                if f'"procedure_id": "{pid}"' not in line:
                    continue
                for old, replacement in pairs:
                    counts[(pid, old)] += line.count(old)
                    line = line.replace(old, replacement)
            lines[index] = line
        text = "\n".join(lines)
    # Report (never rewrite) scoped snippets left in files we cannot scope safely.
    for pid, pairs in SCOPED_FIXES.items():
        for old, _ in pairs:
            if old in text and not line_scoped:
                unscoped_hits.append(f"{path.relative_to(ROOT)}: [{pid}] {old[:60]}")
    return text


def _payload_hash(payload) -> str:
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()


def main(check: bool = False) -> int:
    changed: list[Path] = []
    counts = {old: 0 for old, _ in FIXES}
    scoped_counts = {(pid, old): 0 for pid, pairs in SCOPED_FIXES.items() for old, _ in pairs}
    unscoped_hits: list[str] = []
    for path in sorted(DATA.rglob("*")):
        if not path.is_file() or path.suffix not in SUFFIXES and not path.name.endswith(".pre_harden_v2"):
            continue
        if SKIP_DIRS & set(path.relative_to(DATA).parts):
            continue
        text = path.read_text(encoding="utf-8")
        new = text
        for old, replacement in FIXES:
            hits = new.count(old)
            if hits:
                counts[old] += hits
                new = new.replace(old, replacement)
        new = _apply_scoped(path, new, scoped_counts, unscoped_hits)
        if new != text:
            changed.append(path)
            if not check:
                path.write_text(new, encoding="utf-8")
    rehashed = []
    for payload_path in sorted((DATA / "caseprep" / "procedures").glob("*/certified_payload.json")):
        manifest_path = payload_path.with_name("manifest.json")
        if not manifest_path.exists():
            continue
        manifest_text = manifest_path.read_text(encoding="utf-8")
        old_digest = json.loads(manifest_text).get("source_payload_hash")
        digest = _payload_hash(json.loads(payload_path.read_text(encoding="utf-8")))
        # Only re-certify manifests whose payload this script just edited; a
        # pre-existing mismatch elsewhere is a real integrity failure to surface.
        if old_digest != digest and payload_path in changed:
            rehashed.append(manifest_path)
            if not check:
                # Swap the value in place so the manifest's formatting is untouched.
                manifest_path.write_text(manifest_text.replace(old_digest, digest), encoding="utf-8")
    for path in changed:
        print(("would fix " if check else "fixed ") + str(path.relative_to(ROOT)))
    for path in rehashed:
        print(("would rehash " if check else "rehashed ") + str(path.relative_to(ROOT)))
    unused = [old[:70] for old, n in counts.items() if n == 0]
    unused += [f"[{pid}] {old[:70]}" for (pid, old), n in scoped_counts.items() if n == 0]
    if unscoped_hits:
        print("scoped snippets also found outside their procedure (review by hand):", *unscoped_hits, sep="\n  ")
    if unused and changed:
        print("patterns with no hits:", *unused, sep="\n  ")
    return 1 if check and (changed or rehashed) else 0


if __name__ == "__main__":
    sys.exit(main(check="--check" in sys.argv))
