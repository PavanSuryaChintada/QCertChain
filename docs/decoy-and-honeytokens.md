# Decoys and honey tokens

QCertChain confirms a phishing domain only on page evidence that the confirmation gate accepts. Decoys and honey
tokens add a second kind of evidence: the attacker's own infrastructure touching something only we know about. They
can help confirm a domain. They can never confirm one by themselves.

## What we run

* **Decoy routes.** A small web server with paths attackers scan for: `/.env`, `/wp-admin/config.bak`,
  `/api/v1/admin/export`, `/api/v1/keys/list`. Each answers with a fixed-length body that echoes nothing back from the
  request. Every request is logged with its source IP, path and redacted headers, plus a hash of the body.
* **OpenCanary.** Fake FTP, HTTP and SSH services. Their logs are read the same way. Passwords and keys are stored only
  as hashes.
* **Honey tokens.** Fake API keys (`hk_` plus 39 random characters) planted as bait in `/.env.bak` and in a hidden
  login-form field. The database stores only each token's SHA-256 hash. When a request presents a token, it is matched
  against those hashes in constant time.
* **Canary webhook.** `POST /hooks/canary` accepts alerts from Canarytokens behind a shared secret. Only a canary that
  QCertChain placed counts as a token use. Any other alert is stored as weak context.

All of these run in Docker on their own internal network. Nothing in that network has a route out, a published port,
a database address or a key.

## What each signal means

| Signal | Strength | Meaning |
|---|---|---|
| `decoy_hit_linked_infra` | strong | A decoy was hit from the candidate domain's own IP, or from an IP that shares its phishing-kit fingerprint. |
| `decoy_hit_unlinked` | moderate | A hit from the same /24 (or /48) network within an hour of the domain appearing. A neighbour, not proof. |
| `honeytoken_presented` | strong | A token we planted came back the way a key is used (for example as a request header) on a route other than where it was planted, or from the domain's own IP. Someone harvested it and used it. |
| `honeytoken_presented` | weak | The token came back where it was planted (a crawler resubmitting the form), or in a way that key is never used. Ambiguous. |
| `canary_alert_unplaced` | weak | A canary alert that does not name a canary we placed. Context only. |

## Why no signal confirms alone

The gate (paper eq. 2) confirms a domain only when it finds **two strong signals from different detectors that rest on
different evidence**. The database enforces the same rule as a constraint, so no code path can skip it.

* Every decoy and honey-token signal carries the same evidence tag for its domain (`attribution:<domain>`). So decoy
  and token signals together count as **one** strong signal at most, however many there are.
* A decoy link made through a shared kit fingerprint also carries that fingerprint. It cannot pair with the page's
  own kit-match signal, because both rest on the same hash.
* So a domain needs at least one strong signal **from its page**: a credential form that posts to a foreign site, a
  brand favicon, a known kit. Deception evidence alone leaves the domain a candidate.
* Deception evidence can raise only a domain we already track. It never creates a new one.

`scripts/demo_decoy_flow.py --no-docker` shows this. A probe, a bait read and a token replay from one test IP give two
strong deception signals, which count as one. With a plain page the domain stays a candidate. With a phishing-kit page
it is confirmed.

## What leaves the system

* **Nothing automatically.** A decoy hit, a token use or a canary alert never sends an email, files a report, requests
  a takedown or writes to the chain.
* **Evidence bundles** gain two files, `decoy_events.json` and `honeytoken_events.json`, sealed by the same Merkle root
  and Ed25519 signature as before. Bundles made before this change still verify.
* **On-chain**, only hashes. When `ANCHOR_CASES=true`, a confirmed case can also be minted as a non-transferable
  ERC-721 token. Its metadata holds only the bundle's root hash, the campaign id and a schema name: no IPs, no page
  content, no WHOIS data.

## Checked on Docker (2026-12-18, local database and chain)

`python -m scripts.demo_decoy_flow --live` against the `deploy/decoy/` containers: the attacker container's requests
to `/.env` and `/api/v1/keys/list` were logged (`authorization` header stored as `[redacted]`, no key in the log), the
ingester turned them into one decoy hit and one honey-token use, the domain went from candidate to confirmed, the
bundle carried `decoy_events.json` and `honeytoken_events.json`, and the anchor worker minted the case token. Verify
passed; a simulated flip of `decoy_events.json` failed it. From inside the decoy container an outbound request failed
with "Network is unreachable". OpenCanary's FTP and HTTP logins were ingested with the password stored only as a hash.
This shows the wiring works. It is not a detection rate.

## Not implemented

* ERC-7943 (the real-world-asset token interface). Left out on purpose; the decision is pending with our mentor.
* No decoy is exposed to the internet. That is a separate decision, not made here.
* We report no detection rates for decoys or tokens: we have no measured data for them yet.
