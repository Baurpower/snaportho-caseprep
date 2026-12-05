"""Shared helpers for the new-case packet pilot (offline, not used at runtime)."""
from __future__ import annotations

import fcntl
import json
import os
import re
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "pilot_out"
WEB_ENV = ROOT.parent / "snaportho-web" / ".env.local"
ROCK_DIR = ROOT.parent / "snaportho-web-claimorg" / "data" / "rock-corpus" / "chapters"
MILLERS = ROOT.parent / "snaportho-web" / "tmp" / "millers-enrichment" / "index" / "millers-corpus.json"
PP_BANK = ROOT / "normalized_pp_v1.jsonl"
APPROACHES = ROOT / "data" / "approach_library" / "authored"

OPUS = "claude-opus-5-5"
HAIKU = "claude-haiku-5-5"
SONNET = "claude-sonnet-5-5"
PRICES = {OPUS: (4.00, 20.00), SONNET: (2.00, 10.00), HAIKU: (0.10, 0.50)}  # $ per 1M input / output tokens
BUDGET_USD = float(os.getenv("PILOT_BUDGET_USD", "5"))
# v1 = books only (pilot_out/<slug>/); v2 = + Orthobullets claims (pilot_out/<slug>/v2/)
VARIANT = os.getenv("PILOT_VARIANT", "v1")


def run_dir(slug: str) -> Path:
    return OUT / slug if VARIANT == "v1" else OUT / slug / VARIANT

CASES = [
    {"slug": "distal_biceps_tendon_repair", "prompt": "distal biceps tendon repair"},
    {"slug": "achilles_tendon_repair", "prompt": "Achilles tendon rupture repair"},
    {"slug": "rotator_cuff_repair", "prompt": "arthroscopic rotator cuff repair"},
    {"slug": "bimalleolar_ankle_orif", "prompt": "bimalleolar ankle fracture ORIF"},
    {"slug": "galeazzi_fracture_orif", "prompt": "Galeazzi fracture ORIF"},
]


def client():
    """Anthropic client using the web repo's key, loaded in-process only."""
    import anthropic

    key = None
    for line in WEB_ENV.read_text().splitlines():
        if line.startswith("ANTHROPIC_API_KEY="):
            key = line.split("=", 1)[1].strip().strip('"')
    if not key:
        raise SystemExit("ANTHROPIC_API_KEY missing from snaportho-web/.env.local")
    return anthropic.Anthropic(api_key=key, max_retries=3)


class Spend:
    """Running cost ledger with a hard stop."""

    def __init__(self, path: Path = OUT / "spend.json", cap: float | None = None):
        self.path = path
        self.cap = BUDGET_USD if cap is None else cap
        self.lock = threading.Lock()
        self.data = json.loads(path.read_text()) if path.exists() else {"usd": 0.0, "calls": []}

    def add(self, model: str, usage, label: str, discount: float = 1.0) -> float:
        """discount=0.5 for Message Batches results."""
        pin, pout = PRICES[model]
        pin, pout = pin * discount, pout * discount
        tin = (usage.input_tokens or 0) + (getattr(usage, "cache_creation_input_tokens", 0) or 0) * 1.25 \
            + (getattr(usage, "cache_read_input_tokens", 0) or 0) * 0.1
        usd = tin * pin / 1e6 + (usage.output_tokens or 0) * pout / 1e6
        row = {"label": label, "model": model, "variant": VARIANT, "in": usage.input_tokens,
               "out": usage.output_tokens, "usd": round(usd, 5)}
        # Re-read under an OS lock so parallel processes append instead of overwriting each other.
        with self.lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path.with_suffix(".lock"), "w") as lk:
                fcntl.flock(lk, fcntl.LOCK_EX)
                data = json.loads(self.path.read_text()) if self.path.exists() else {"usd": 0.0, "calls": []}
                data["calls"].append(row)
                data["usd"] = round(data["usd"] + usd, 5)
                self.path.write_text(json.dumps(data, indent=1))
                self.data = data
        return usd

    def check(self, upcoming: float = 0.0):
        if self.path.exists():
            self.data = json.loads(self.path.read_text())
        if self.data["usd"] + upcoming > self.cap:
            raise SystemExit(f"Budget stop: spent ${self.data['usd']:.2f} + next ${upcoming:.2f} > cap ${self.cap:.2f}")


STOP = set("""the and for with that this from are was were has have had not but its into than then
which when where while also may can will should would could their there these those such been being
after before during over under between about other more most less least very each both only same""".split())


def tokens(text: str):
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) >= 3 and w not in STOP]


def text_of(resp) -> str:
    return "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")


def write(path: Path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, ensure_ascii=False))
