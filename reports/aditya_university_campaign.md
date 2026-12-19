# Aditya University lookalike campaign: investigation report

Generated 2026-12-20 from QCertChain's database and live DNS. Organisation: **Aditya University** (`aditya-university`).
Real domains (allowlisted): `adityauniversity.in`, `aditya.ac.in`. Lookalike: `adityauniversty.in` (one letter dropped).

## Verdict

**19 candidates, 0 confirmed.** Every site impersonates the brand, but none has the two independent strong signals (credential POST to a foreign origin, the brand's real favicon, a known phishing-kit DOM) the evidence gate requires. They stay candidates and are shown amber, never red. No takedown request was generated or sent.

## Common infrastructure (why this is one campaign)

- **One registrable domain:** all 19 hosts are subdomains of `adityauniversty.in`.
- **One host:** every subdomain is a CNAME to `cname.vercel-dns.com` (Vercel); 16 distinct IPs, all Vercel anycast.
- **One CA, one window:** every certificate is Let's Encrypt, logged to CT between 19:28 and 21:14 UTC on 19 Dec 2026.
- **One kit:** identical single-page-app shell; each page title is `<Portal> | Aditya University`.

## Signals found (count of sites)

| Signal | Strength | Sites |
|---|---|---|
| `obfuscated_js` | moderate | 19 |
| `recently_registered` | weak | 19 |
| `issuer_is_free_ca` | weak | 19 |
| `title_impersonates_brand` | moderate | 18 |
| `password_field_present` | moderate | 2 |

## Sites

| Host | Logged to CT (UTC) | Cert serial | IPs | Verdict | Confidence | Asks for a password |
|---|---|---|---|---|---|---|
| `360feedback.adityauniversty.in` | 2026-12-19 19:28:36 | `06e14a59f41bf607…` | 66.33.60.193, 76.76.21.241 | candidate | 0.7 | no |
| `apply.adityauniversty.in` | 2026-12-19 21:14:35 | `057ea6c790750a10…` | 66.33.60.34, 76.76.21.164 | candidate | 0.62 | no |
| `aura.adityauniversty.in` | 2026-12-19 21:10:49 | `065b16f69396367d…` | 66.33.60.66, 76.76.21.142 | candidate | 0.7 | no |
| `blooddonation.adityauniversty.in` | 2026-12-19 21:14:23 | `06fd3b801f27a3d4…` | 66.33.60.34, 76.76.21.164 | candidate | 0.7 | no |
| `codeforge.adityauniversty.in` | 2026-12-19 21:10:34 | `053bc57cea35cee6…` | 66.33.60.66, 76.76.21.142 | candidate | 0.7 | no |
| `curriculumportal.adityauniversty.in` | 2026-12-19 21:07:39 | `05320c1a6bda5f5a…` | 66.33.60.129, 76.76.21.22 | candidate | 0.7 | no |
| `driveready.adityauniversty.in` | 2026-12-19 21:08:39 | `053b7942ef6aef36…` | 66.33.60.129, 76.76.21.22 | candidate | 0.7 | no |
| `erp.adityauniversty.in` | 2026-12-19 21:14:15 | `06e128e18ecee1d8…` | 66.33.60.66, 76.76.21.142 | candidate | 0.78 | yes |
| `global.adityauniversty.in` | 2026-12-19 21:14:21 | `06f854abba91377d…` | 66.33.60.35, 76.76.21.123 | candidate | 0.7 | no |
| `ignitecoder.adityauniversty.in` | 2026-12-19 21:10:24 | `05a1506f22cef408…` | 66.33.60.193, 76.76.21.241 | candidate | 0.7 | no |
| `internship.adityauniversty.in` | 2026-12-19 19:29:26 | `05ed4b2475d683e3…` | 66.33.60.194, 76.76.21.93 | candidate | 0.7 | no |
| `maya.adityauniversty.in` | 2026-12-19 21:11:02 | `06b9fb34b29a8477…` | 66.33.60.130, 76.76.21.61 | candidate | 0.7 | no |
| `mycampus.adityauniversty.in` | 2026-12-19 21:03:32 | `059c55745c889270…` | 66.33.60.66, 76.76.21.142 | candidate | 0.7 | no |
| `myhub.adityauniversty.in` | 2026-12-19 21:03:20 | `0626347db24dbea8…` | 66.33.60.194, 76.76.21.93 | candidate | 0.78 | yes |
| `online.adityauniversty.in` | 2026-12-19 21:14:29 | `068d92baf47ce6de…` | 66.33.60.194, 76.76.21.93 | candidate | 0.7 | no |
| `payments.adityauniversty.in` | 2026-12-19 21:14:32 | `06d4d644f0f9fff5…` | 66.33.60.193, 76.76.21.241 | candidate | 0.7 | no |
| `sabl.adityauniversty.in` | 2026-12-19 21:07:50 | `05afc3e82fe75691…` | 66.33.60.35, 76.76.21.123 | candidate | 0.7 | no |
| `skillup.adityauniversty.in` | 2026-12-19 21:08:37 | `054b71975a623431…` | 66.33.60.67, 76.76.21.98 | candidate | 0.7 | no |
| `upskill.adityauniversty.in` | 2026-12-19 19:30:06 | `0516ac6f6523f88e…` | 66.33.60.129, 76.76.21.22 | candidate | 0.7 | no |

## What would confirm a site

Two of: a password form whose `action` posts to another registrable domain; the real Aditya University favicon (mmh3 `-1544540841` or `306587177`; these sites serve `433981832`); a DOM matching a known kit (follows automatically once one site is confirmed).

## Provenance

Certificates are the ones each host serves; `Logged to CT` is the earliest SCT in the certificate, the time a CT log accepted it. The live firehose sample did not contain them, so they were fed with `scripts/ct_from_host.py`. Triage, the page fetch and the verdicts are the production pipeline's. Certificate fingerprints (SHA-256):

- `360feedback.adityauniversty.in`: `c4861835740f3fd06c40cd98ec26a9ad10ef32ca28bfe5a505318fa3c0f19dcb`
- `apply.adityauniversty.in`: `4520d5ef3a7ad3dc43c5b23e3f85ec148b1827c9953a37e1d4aa164ce74df653`
- `aura.adityauniversty.in`: `dc6f670693160cece44b1e5b39657b7a05322768e26cc836fbfb5237a4c6d25a`
- `blooddonation.adityauniversty.in`: `770c37142c467dddebf3ee4c47cd7bf98743efb3b4b595b57fa848e8f98267d2`
- `codeforge.adityauniversty.in`: `c80375c4f0352ea5ec56f68f46c5340a0618cdf6c9fdc56ada09e466fcbf8590`
- `curriculumportal.adityauniversty.in`: `96de7197cce3e50916118d600ccdf0a44831c56ffac78787bbd760808b14e386`
- `driveready.adityauniversty.in`: `e2926869783fdd8da4d88d87b4f17d94224033b8a364d3c26fcced2585457724`
- `erp.adityauniversty.in`: `1e575bde4db67e626a1335a56a312091ee0af8f48c81e21e310842d52b59d926`
- `global.adityauniversty.in`: `1eaa0e3d051ae88f437ee6c63a1958251063479b2348529f0b27b16c1a93b959`
- `ignitecoder.adityauniversty.in`: `dc1842cb55b243cf3802c66727423dc205c47496a089646e2f623c31c1e9f38b`
- `internship.adityauniversty.in`: `df0ed63ac4c4825c06752e32d31dd9934d8aa20cfc9ef88716889a3afcb28df1`
- `maya.adityauniversty.in`: `f8a4804e3cfe9b58e63dffac7bf526bb8fa1eee2176b2e8173b51178f7d9012e`
- `mycampus.adityauniversty.in`: `4822c0226400bc660a549d2cfd27f9be90669b6644465efd5fcc836aa6eb3a25`
- `myhub.adityauniversty.in`: `0163a57bb01dca6e2b9baf064c552f9deb7dc8ae24b6ddfce9bdc533c73c660d`
- `online.adityauniversty.in`: `ce604a5b8e3664563c6e6f8ee862c8f20d8056993c0ab8b18092b49879e0a3c6`
- `payments.adityauniversty.in`: `1f91ec317197962451ea61948810de97094ba41d8bdc76c91b523356cb47dee1`
- `sabl.adityauniversty.in`: `6696a4d4817e98c9f485be798b53c3709cff648cdfdb11ff44d3a71f2d908aca`
- `skillup.adityauniversty.in`: `4d2b155dc20500f6464fd3d7e1cb4140420d71a7446c972234a8c0c533d3b476`
- `upskill.adityauniversty.in`: `7670171645c9817418911f24b0da14dd30573c9a48d797cd9f26e0bddce4edb6`
