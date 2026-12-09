# D4 — One evidence bundle, its Merkle tree, signature and ledger anchor, built by the shipped code

![D4](../figures/png/D4_merkle_bundle.png)

Files: `figures/png/D4_merkle_bundle.png` (to look at) · `figures/pdf/D4_merkle_bundle.pdf` (vector, for the paper) · `tif_results/tif/D4_merkle_bundle.tif` (600 dpi TIFF)

## What you are looking at

How we make evidence tamper-proof. When a domain is confirmed, everything we captured (the page, its certificate,
headers, registration data, a screenshot) is stored as files. This figure shows one real bundle built by our code from
a made-up drill example ("QCert Bank", with reserved .example domains).

## How to read it

- Bottom row: the five captured files, each with the start of its fingerprint (a SHA-256 hash, cut to 8 characters).
- Each level up combines two fingerprints into one, until a single fingerprint remains at the top: the root.
- The root is signed with our Ed25519 key, so anyone can check who produced it.
- Only the root (a short fingerprint) is written to the ledger. No page content and no personal data go on-chain.

## What it shows

- Change one byte in any file and its fingerprint changes, which changes every fingerprint above it and the root. We
  checked this when building the figure: flipping one byte of dom.html made verification fail and name that file.
- The same check on the stored bundles of the seeded campaign caught a one-byte change in
  25/25 cases and verified 25/25 untouched bundles.

## Numbers to quote

- Root f84f5c4a…, 5 artifacts, Ed25519 signature verified: True.
- Tamper test on stored bundles: 25/25 detected (reports/metrics.json, evidence_ledger).

## Honest limits

- The artifacts in this figure are fictitious and labelled so; the hashes and the signature are computed by the
  real code from those bytes.

## Where it goes in the paper

Section IV-D Evidence and ledger. Replaces: Fig. 4 (evidence chain). Overlaps with: no table.

## Draft caption

An evidence bundle built by packages/evidence from a fictitious artifact set for the drill brand (QCert Bank, .example domains). Leaves are SHA-256(0x00 ‖ name ‖ 0x00 ‖ SHA-256(content)), sorted by name; inner nodes SHA-256(0x01 ‖ left ‖ right); an odd node is promoted. Hashes are the real values, truncated to 8 hex digits. The root is signed with Ed25519 and only the root is anchored on the ledger. Flipping one byte of dom.html changes its leaf and the root, and verification names that file.

## Where the numbers come from

- packages/evidence build_bundle, verify_contents, merkle_levels (computed at build time)
- reports/metrics.json: evidence_ledger (stored-bundle tamper test)

Measured: 2026-10-06T19:18:24.150444+00:00. The exact plotted values are in `results/D4.json`.
