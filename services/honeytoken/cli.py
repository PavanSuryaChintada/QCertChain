"""Mint a honey token. The plaintext is printed ONCE and written only into the bait the decoy serves.

    python -m services.honeytoken.cli mint --placement decoy_api_key
    python -m services.honeytoken.cli mint --placement fake_login_form_field --domain-scope sbi-kyc-verify.top
    python -m services.honeytoken.cli mint --placement canarytoken      # prints the memo to give canarytokens.org

Stores token_id + SHA-256 in `honeytokens` (on behalf of DECOY_ORG, default PIPELINE_ORG), and writes the decoy's
read-only config: data/decoy/config/tokens.json (hashes only) and placements.json (the bait plaintext, by placement).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import sqlalchemy as sa

from services.config import ROOT, SETTINGS
from services.honeytoken import PLACEMENTS, TokenRecord, mint

BAITED = ("decoy_api_key", "fake_login_form_field")   # placements whose plaintext the decoy serves


def store(c: sa.Connection, rec: TokenRecord) -> None:
    c.execute(sa.text("""insert into honeytokens (token_id, token_sha256, placement, issued_route, domain_scope)
                         values (:i, :h, :p, :r, :d)"""),
              {"i": rec.token_id, "h": rec.sha256, "p": rec.placement, "r": rec.issued_route, "d": rec.domain_scope})


def write_decoy_config(config_dir: Path, rec: TokenRecord, plaintext: str) -> None:
    config_dir.mkdir(parents=True, exist_ok=True)
    reg_path, bait_path = config_dir / "tokens.json", config_dir / "placements.json"
    reg = json.loads(reg_path.read_text(encoding="utf-8")) if reg_path.exists() else {"tokens": []}
    reg["tokens"] = [t for t in reg["tokens"] if t["token_id"] != rec.token_id] + [rec.public()]
    reg_path.write_text(json.dumps(reg, indent=1), encoding="utf-8")
    if rec.placement in BAITED:
        bait = json.loads(bait_path.read_text(encoding="utf-8")) if bait_path.exists() else {}
        bait[rec.placement] = plaintext
        bait_path.write_text(json.dumps(bait, indent=1), encoding="utf-8")


def main() -> None:
    from services.api.db import org_transaction
    from services.decoy.ingest import _org_id
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("mint")
    m.add_argument("--placement", required=True, choices=sorted(PLACEMENTS))
    m.add_argument("--domain-scope", default=None)
    m.add_argument("--config-dir", default=str(ROOT / "data/decoy/config"))
    a = ap.parse_args()
    plaintext, rec = mint(a.placement, domain_scope=a.domain_scope)
    with org_transaction(_org_id(SETTINGS.decoy_org or SETTINGS.pipeline_org)) as c:
        store(c, rec)
    write_decoy_config(Path(a.config_dir), rec, plaintext)
    print(f"token_id   {rec.token_id}\nplacement  {rec.placement} (route {rec.issued_route or '-'})")
    if rec.placement == "canarytoken":
        print(f"memo       qcertchain:{rec.token_id}    <- put this in the canary token's memo")
    else:
        print(f"plaintext  {plaintext}    <- shown once; only its SHA-256 is stored")


if __name__ == "__main__":
    main()
