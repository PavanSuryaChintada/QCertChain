# Prompt for a new Claude session: rewrite the QCertChain paper in strict IEEE format

Attach these two things before you send the prompt (zip the folder if the chat will not take a folder):

1. The old draft: `QCertChain_IEEE_Paper_with_figures.docx`
2. The whole folder `paper/tif_results/`:
   - `tif/`: the 19 figures as 600 dpi TIFF, each one IEEE column (3.5 in) wide
   - `pdf/`: the same 19 figures as vector PDF (LaTeX needs these; Claude can open them, it cannot open TIFF)
   - `figure_explanations/`: one `.md` per figure: what it shows, the numbers to quote, the limits
   - `results/`: one `.json` per figure with the exact plotted numbers, sources and dates
   - `INDEX.md`: all figures, draft captions, and the "Text fixes for the paper" list at the end

Then paste everything below the line.

---

You are rewriting a research paper for submission to an IEEE conference. The attached draft is the starting point;
the attached figures, figure explanations and results files are the only source of our own numbers. Work carefully
and slowly. Accuracy matters more than length or polish.

## The paper

**QCertChain**: phishing campaign interdiction from Certificate Transparency. The argument, in order:

1. Attackers who want an HTTPS padlock must publish a certificate in public Certificate Transparency (CT) logs, so a
   phishing domain can be seen before the phishing email is sent.
2. The CT stream is huge (a median of 6,365 new names a minute in our capture, R4) and phishing is rare (working estimate
   1 in 1,000). At that base rate even a very good classifier is wrong on most of its alarms (R1, R2, R3). So a
   classifier score must never be a verdict.
3. Our design: a cheap rules triage that only decides what to fetch (R6, R7, R8); an evidence gate that confirms a
   domain only on two independent strong signals from its page (D2, R9); clustering into campaigns by shared
   infrastructure; and choosing the fewest takedowns that kill the most domains. That last step is budgeted maximum
   coverage, which is NP-hard (D3, R12, R13, R14).
4. Each confirmed domain gets a signed evidence bundle (Merkle tree plus Ed25519); only its root hash is anchored on
   a permissioned ledger (D4). Abuse reports are generated, never sent automatically.
5. A live run on the real CT stream reports, honestly, zero confirmed catches in that window and explains why (R10,
   R11).

## Hard rules: break none of them

1. **Strict IEEE conference format.** Use LaTeX with `\documentclass[conference]{IEEEtran}`: two columns, 10 pt,
   US Letter.
   - Abstract of 150 to 250 words, with no citations, no equations and no abbreviations left undefined.
   - "Index Terms" in alphabetical order.
   - Sections numbered I, II, III (Roman), subsections A, B, C.
   - Figure captions go below the figure ("Fig. 1."); table captions go above the table ("TABLE I").
   - Equations numbered, with every symbol defined at first use.
   - SI units with a thin space (227\,µs).
   - "Acknowledgment" spelled without an "e".
   - IEEE numeric references, numbered in order of first citation, in IEEE reference style. Use BibTeX with
     `IEEEtran.bst`.
   - Keep it tight: cut words, never the font size, margins or figures (see "Figures" below).
2. **Every claim needs a source.** Every sentence that states a fact must be supported by one of:
   - a citation to a real, published source, or
   - our own measured result, cited as a figure or table of this paper.

   Do not write a claim you cannot support; cut it.
3. **Never invent a reference.** Before you cite anything, check that it exists: authors, title, venue, year, and a
   DOI, RFC number or arXiv id. Use web search if you have it. If you cannot verify a reference, do not use it;
   write `[CITATION NEEDED: <what is needed>]` in the text and list it for me at the end. The old draft's references
   [3], [4], [15], [16], [20] and [22] are suspect: verify each one or replace it.
4. **Our numbers come only from the attached results files.** Every number about QCertChain must appear in
   `results/<ID>.json` or in a figure explanation, and you must quote it exactly as given. Never round in a way
   that changes meaning, never extrapolate, never combine numbers from different runs into a new claim. Where the
   old draft's numbers disagree with the results files, the results files win. Apply every item in the
   "Text fixes for the paper" list at the end of `INDEX.md`.
5. **Quantum framing.** The word "quantum" never appears in the title, a section heading, a figure title or the
   abstract's first sentence. Never claim quantum advantage or speed-up. Wherever QAOA appears, use this sentence
   verbatim, at least once:
   "Takedown-set selection is formulated as a QUBO. It runs on OR-Tools CP-SAT in production; the same formulation
   runs on QAOA. Quantum is not in the critical path."
   R15 shows QAOA losing to CP-SAT; report that loss plainly.
6. **Candidate is not a verdict.** A name match is a "candidate". A domain is "confirmed" only after page evidence
   (two independent strong signals). Never call a candidate malicious.
7. **Nothing is sent.** Takedown requests and abuse reports are generated with evidence, never submitted. Say so
   once, clearly.
8. **Only hashes on-chain.** No page content and no personal data go on the ledger; say so where the ledger appears.
9. **Do not claim unbuilt features.** These are planned but not built: planting honey tokens in live phishing kits,
   the live takedown drill, and visual brand matching. Do not present them as results. At most, mention them in one
   sentence of Future Work. Decoys and honey tokens on our own decoys ARE built (`docs/decoy-and-honeytokens.md`),
   but have no measured results: describe the mechanism and its place in eq. 2, never a detection rate.
10. **No measured lead time.** We did not measure how much earlier we see a phishing domain than blocklists do
    (the attempt returned zero usable matches; text fix 14 in `INDEX.md`). The "before the email is sent" argument
    rests on how CT works (RFC 6962) and on cited studies. Do not present it as our measurement.
11. **Report the limits.** Each result paragraph carries its main limit in one clause, taken from that figure's
    "Honest limits" section. Examples: the 9-domain brand set in R6, the small 54-page test in R9, zero live
    confirmations in R10, synthetic campaigns in R12–R14, a simulator in R15.

## Make the maths and the results the centre of the paper

Cut marketing language, repetition, generic background, and anything that does not support the argument above.
Use the space for these, as numbered equations or a short algorithm block:

- **Base-rate precision**: $\mathrm{Prec}(\pi) = \frac{\mathrm{TPR}\,\pi}{\mathrm{TPR}\,\pi + \mathrm{FPR}\,(1-\pi)}$.
  Show it with numbers from R1/R3: the best classifier at recall 0.8 has 82% precision on a balanced test and
  0.45% at $\pi = 10^{-3}$. Even an idealised classifier with 99.9% specificity and 90% recall reaches only 47%.
  Cite the base-rate fallacy literature (e.g. Axelsson, ACM TISSEC 2000; verify it).
- **Confirmation rule** as a logical condition: confirmed iff at least two strong signals from different detectors
  on disjoint artifacts (D2).
- **Budgeted maximum coverage**: nodes $V$, domains $D$ with weights $w_d$, dependency sets $N(d) \subseteq V$,
  budget $k$; maximise $\sum_d w_d y_d$ subject to $y_d \le \sum_{v \in N(d)} x_v$ and $\sum_v x_v \le k$, with
  binary $x$ and $y$. State that it is NP-hard and that greedy achieves $1 - 1/e$ (Nemhauser, Wolsey and Fisher
  1978; Khuller, Moss and Naor 1999; Feige 1998 for the hardness of approximation). Verify all three.
- **QUBO form**: the objective as an x-only QUBO with a budget penalty (from the draft; check it against
  `packages/interdict` if it is attached). Cite Lucas 2014 and Glover et al. 2019 for QUBO formulations, Farhi et
  al. 2014 for QAOA, and Egger et al. 2021 for warm-starting. Verify all of them.
- **Complexity in numbers** (R13): exhaustive search passes 1 s at n = 24, 1 h at n = 40, 1 year at n = 56, while
  CP-SAT stays between 0.67 s and 1.91 s up to n = 80 with proven optimality.
- **Evidence integrity**: leaf = SHA-256(0x00 ‖ name ‖ 0x00 ‖ SHA-256(content)); node = SHA-256(0x01 ‖ left ‖
  right); an Ed25519 signature over the root (D4). Cite Merkle and Bernstein et al. (Ed25519).

## Figures: use all 19, every one of them

There are 19 figures: R1–R15 (results) and D1–D4 (system diagrams). **Every one of them goes in the paper.** Do
not leave any out, do not move any to an appendix, and do not replace a figure with a table or with text. The old
draft's figures are all replaced by these; none of the old figure images is used.

- Every figure is one IEEE column wide (3.5 in), so every figure is a single-column `figure`, never `figure*`:
  `\includegraphics[width=\columnwidth]{pdf/<ID>_<slug>.pdf}`. Do not scale a figure below column width.
- The `tif/` folder holds the same figures as 600 dpi TIFF for the publisher's upload or for Word; the PDFs in
  `pdf/` are the same images in vector form for LaTeX. To see a figure, open its PDF (you cannot open TIFF) and
  read its file in `figure_explanations/`.
- Number the figures in the order they are first referenced. Suggested order, following the argument:
  1. D1 (the system as built)
  2. R4, R5 (the CT stream and how well we heard it)
  3. R1, R2, R3 (why a classifier alone fails at the base rate)
  4. R6, R7, R8 (triage: threshold, score distribution, speed)
  5. D2, R9 (the confirmation gate and its labelled test)
  6. R10, R11 (the live run and its latencies)
  7. D3, R12, R13, R14, R15 (takedown planning: the problem, the solvers, scaling, greedy, the QUBO on QAOA)
  8. D4 (the evidence bundle)
- Start each caption from the draft caption in `INDEX.md`, shorten it to IEEE style, and keep every number it states
  exactly. Panels are labelled (a) and (b) in R6, R10, R12 and R15; name them in the caption.
- Each figure is referenced in the text before it appears and is discussed in at least one sentence that states
  what it shows, not only shown.
- Several tables in the old draft duplicate figures ("Duplicates" in `INDEX.md`). Keep the figure and drop the
  table.
- Page count: 19 figures need room. Cut words, never figures, font size or margins. Tell me the final page count;
  if it is over the venue's limit, tell me which text you would cut next, not which figure.
- At the end, list all 19 figures with their Fig. number, so I can check none is missing.

## Related work

Compare against existing phishing-domain and URL classifiers (lexical and character n-gram models, CT-based
detection) and existing takedown or phishing life-cycle studies. Every work you name needs a verified citation. Our
R2 baselines are seven scikit-learn models of the kinds used in prior work. Describe them as that, not as
reproductions of specific papers unless you verify the paper's exact method.

Candidate references to verify (do not trust this list blindly):

- RFC 6962 and RFC 9162 (Certificate Transparency)
- Scheitle et al., IMC 2018 (CT ecosystem)
- Fasllija et al., "Phish-Hook", 2019
- Drichel et al., "Finding Phish in a Haystack", ARES 2021
- Sahingoz et al., Expert Systems with Applications 2019
- Le et al., "URLNet", 2018
- Kintis et al., combosquatting, CCS 2017
- Oest et al., USENIX Security 2020 (phishing life cycle; PhishTime)
- Pedregosa et al., scikit-learn, JMLR 2011
- OR-Tools CP-SAT (software citation)
- Qiskit (Javadi-Abhari et al., 2024)

## What to give back

1. `main.tex` and `refs.bib`, compiling with IEEEtran, with all 19 figures included from `pdf/`, plus the figure
   list (Fig. number → file name).
2. A claim table: every factual sentence in the paper → its source (reference number, or our Fig./Table plus the
   results-file field it came from).
3. A list of every `[CITATION NEEDED]` and every reference you could not verify.
4. A change log against the old draft: what you cut and why, what you corrected (old number → new number, with
   source), and what you added.
5. Anything in the old draft that you think is wrong but could not settle from the attachments, as a question for
   me.

Ask me before you start if anything in these instructions conflicts with the attachments.
