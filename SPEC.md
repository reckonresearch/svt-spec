# The Served Token (SVT) Specification

**Version 1.0.0 · January 5, 2027 · Reckon Research · Author: Sidney Scott**

Status: public comment draft. Comments close March 6, 2027. License: text CC BY 4.0, code Apache-2.0.

This document is the Specification that [The Compute Constitution](https://github.com/reckonresearch/compute-constitution/blob/main/CONSTITUTION.md) v0.1 calls for. The Constitution governs it. Until the Constitution is ratified, neither binds any party (Article XVIII, Section 4). The evidence for the unit is in [Goodput Is Not a Unit of Account](https://github.com/reckonresearch/compute-constitution/blob/main/papers/goodput-is-not-a-unit-of-account.md) v1.0.

**Contents:** [1 Scope](#1-scope-and-conformance-classes) · [2 Served token](#2-the-served-token) · [3 Service classes](#3-service-classes) · [4 Reasoning tokens](#4-reasoning-tokens) · [5 Input](#5-cached-input-and-input-weights) · [6 Grades](#6-deployments-grades-and-floors) · [7 Tokenizer](#7-reference-tokenizer-and-language-bands) · [8 Records](#8-records) · [9 Settlement](#9-reconciliation-and-settlement) · [10 Probes](#10-probes-and-assurance-levels) · [11 Cost of useful work](#11-cost-of-useful-work-and-valid-figures) · [12 Comparison](#12-comparison-across-models) · [13 Loss](#13-accounting-of-loss) · [14 Provenance](#14-provenance-labels) · [15 Capacity](#15-reference-rating-for-capacity) · [16 Goodput](#16-conversion-to-goodput) · [17 Index](#17-index-inputs) · [18 Certification](#18-meter-certification) · [19 Privacy](#19-privacy) · [20 Security](#20-security) · [21 Energy](#21-energy-disclosure) · [22 Versioning](#22-versioning-and-change-control) · [23 Open problems](#23-open-problems) · [24 Falsification](#24-what-would-falsify-this-specification) · [Appendix A](#appendix-a-parameters) · [Appendix B](#appendix-b-sources)

## Conventions

The key words MUST, MUST NOT, SHOULD and MAY are to be read as in RFC 2119 and RFC 8174, and only when they appear in capitals. They appear only in numbered rules.

Each rule has the form: **number**, text, then a tag that states the Articles it implements, the roles it binds and how it is checked. "II.1" means Article II, Section 1 of the Constitution.

- `computed`: a test vector runs the rule.
- `schema`: a JSON Schema enforces the rule.
- `declared`: no record can prove the rule. The party states that it meets it, with evidence, in a conformance statement (R-1.1). A certifier inspects the evidence.

Capitalized terms have the meaning given in Article I, Section 1 of the Constitution. Numbers fixed by the Constitution are in Table A.1. Every other number is **provisional** and is in Tables A.2 and A.3 with its rationale and source. "ppm" means parts per million. All times are integers in nanoseconds. All arithmetic is exact until the final rounding (R-9.15).

---

## 1. Scope and conformance classes

*Implements Articles I, V, X and XII.*

This Specification makes the Served Token countable, signable, reconcilable and reproducible from public material. It covers managed text inference, where the Seller runs the model. It does not govern how capacity is allocated, how safe a model is, or what anyone charges.

| Class | What it implements |
| --- | --- |
| **Seller** | Signs records and labels (8), qualifies Deployments (6), admits probes (10), posts a bond (9) |
| **Buyer client** | Signs each request and countersigns what it received (8) |
| **Meter** | Counts (2), reconciles (9), probes (10), holds a certificate (18) |
| **Administrator** | Publishes weights, Grades and the Index (5, 6, 17), runs change control (22) |

**R-1.1** A party that claims conformance MUST publish a conformance statement for its role that lists every `declared` rule for that role, states that it meets each one, and gives evidence for each. `[IV.1; X.2 · seller, buyer, meter, administrator · computed]`

**R-1.2** An implementation MUST reproduce the expected result of every vector in `vectors/` exactly. `[V.5 · meter · computed]`

**R-1.3** An implementation MUST reject a document that fails its JSON Schema, repeats a key within an object, or has an unknown `type`. `[V.5 · seller, buyer, meter, administrator · computed]`

**R-1.4** Where this Specification conflicts with the Constitution, a party MUST apply the Constitution. `[I.3 · seller, buyer, meter, administrator · declared]`

**R-1.5** A party MUST NOT require a signature, a payment or permission as a condition of using this Specification. `[XII.1 · meter, administrator · declared]`

**R-1.6** A party MUST NOT settle training, images, video, embeddings or simulation in Served Tokens. Those workloads await companion units. `[II.6 · seller, meter · declared]`

---

## 2. The served token

*Implements Article II, Section 1.*

> One Served Token is one output token, delivered to the Buyer from a qualified Deployment, within the limits of its Service Class.

The count runs over each request's output tokens in order, from 1 to *n*. Here *n* is the larger of the number the Seller claims and the number delivered under the evidence in use (Section 9 defines the three sets of evidence).

**R-2.1** The Meter MUST test every output token against D1, D2, D3 and D4 in that order, and MUST record the first test it fails as its outcome. A token that passes all four is a Served Token. `[II.1 · meter · computed]`

| Step | Test | Outcome when it fails |
| --- | --- | --- |
| D1 | The Deployment was qualified | `UNQUALIFIED_DEPLOYMENT` |
| D2 | The Deployment was above its Grade's floor | `BELOW_GRADE_FLOOR` |
| D3 | The token met the limits of its Service Class | `LATE_FIRST_TOKEN`, `SLOW_TOKEN` or `OUTSIDE_COMPLETION_WINDOW` |
| D4 | The token was delivered to the Buyer | `REASONING_BILLED_AS_SERVED` or `UNDELIVERED` |

**R-2.2** (D1) A Deployment MUST count as qualified at the moment a request arrived only if the public registry lists its identifier with the label's Grade and floor version, the moment lies in `[qualified_from, qualified_until)`, and no suspension covers it. `[II.1; IV.1; VII.6 · meter · computed]`

**R-2.3** (D2) Every token of a request that arrived inside a probe window whose floor verdict is `fail` (R-10.6) MUST fail D2. `[II.1; III.1 · meter · computed]`

**R-2.4** (D3) A token MUST meet every limit that Section 3 sets for its Service Class. A token with no delivery time cannot be tested here and passes to D4. `[II.1; II.2 · meter · computed]`

**R-2.5** (D4) A token MUST have a delivery time under the evidence in use. Let *e* be the position of a token past the last delivered one. It fails as `REASONING_BILLED_AS_SERVED` when *e* is at most the request's committed Reasoning Token count, and as `UNDELIVERED` otherwise. `[II.1; II.3 · meter · computed]`

**R-2.6** A token that fails any test MUST NOT be billed and MUST NOT enter the Index. `[II.1; III.1 · seller, meter, administrator · computed]`

**R-2.7** A latency equal to its limit MUST count as within it. Declared clock uncertainty MUST NOT move a limit in either direction. `[II.2; VII.3 · meter · computed]`

Why exact limits: if uncertainty widened a limit, a Seller could loosen its own deadline by declaring a worse clock. R-3.8 caps the uncertainty instead.

---

## 3. Service classes

*Implements Article II, Section 2 and Article VII, Section 3.*

Each class has a ceiling in Table A.2. A label may declare any limits at or below the ceiling. The label's limits are the ones that apply.

| Class | Limits | Ceiling in v1.0 (provisional) |
| --- | --- | --- |
| Interactive | Time to first token (TTFT); time per output token (TPOT) | TTFT 2 s plus 0.425 ms per input token; TPOT 200 ms |
| Asynchronous | Completion window | 2 h |
| Batch | Completion window | 24 h |

**R-3.1** A price label MUST declare one Service Class and every limit of that class, each no looser than the class ceiling. `[II.2; IV.1 · seller · computed]`

Let *A* be the time the complete request reached the Seller's edge, *T(i)* the time output token *i* left that edge, and *L* the declared input length in tokens.

**R-3.2** For the interactive class, TTFT is `T(1) - A` and its limit is `ttft_base_ns + ttft_per_input_token_ns × L`. When TTFT exceeds the limit, every token of the request MUST fail as `LATE_FIRST_TOKEN`. `[II.2; VII.3 · meter · computed]`

Why every token: the first token marks when the response began. If only the first token failed, an answer that began an hour late would cost the Seller one token.

**R-3.3** For the interactive class, output token *i*, for *i* of 2 or more, MUST satisfy `T(i) - T(1) ≤ (i - 1) × tpot_ns`, and otherwise fails as `SLOW_TOKEN`. `[II.2 · meter · computed]`

Why a schedule and not a gap: this gives each token its own due time. Servers that send tokens in groups, such as those using speculative decoding, are late only when the tokens in the group are late. A test on each gap would charge them for the shape of their delivery and would favor some architectures (Article VI, Section 5).

**R-3.4** The aggregate TPOT of a request is `(T(n) - T(1)) / (n - 1)`. A Meter MUST use it only to report latency margins (R-11.6), and MUST NOT use it in place of R-3.3. `[II.2; II.10 · meter · computed]`

The aggregate is MLPerf's definition of TPOT. A request meets it exactly when its last token meets R-3.3.

**R-3.5** For the batch and asynchronous classes, output token *i* MUST satisfy `T(i) - A ≤ window_ns`, and otherwise fails as `OUTSIDE_COMPLETION_WINDOW`. `[II.2 · meter · computed]`

**R-3.6** Every timestamp MUST be RFC 3339 in UTC with the suffix `Z` and exactly nine fractional digits. Second 60 is not valid. `[VII.3 · seller, buyer, meter, administrator · schema]`

**R-3.7** The Seller MUST take `received_at` and every delivery time at its network edge: the first point that holds the complete request, and the last point it controls before the token enters the public network. `[VII.3 · seller · declared]`

**R-3.8** Every record MUST declare its clock source and uncertainty. A record whose uncertainty exceeds the limit in Table A.2 MUST NOT be used in settlement. `[VII.3 · seller, buyer, meter · computed]`

**R-3.9** Each Index print MUST cover one Service Class. `[II.2; VI.1 · administrator · schema]`

---

## 4. Reasoning tokens

*Implements Article II, Section 3.*

A Reasoning Token is generated and not delivered. A reasoning trace that is streamed to the Buyer is delivered, so its tokens are output tokens.

**R-4.1** A Reasoning Token MUST NOT be counted or billed as a Served Token. `[II.3 · seller, meter · computed]`

**R-4.2** A Reasoning Token MUST NOT be billed unless the price label states a Reasoning Token price and the request's record carries a commitment to the count. `[II.3; III.10 · seller, meter · computed]`

**R-4.3** The commitment MUST use method `svt-coin-1`: a count and the root of a hash tree with one leaf per Reasoning Token, built as follows. `[II.3 · seller · computed]`

```
H        = SHA-256
leaf(i)  = H(0x00 || i as 8 bytes, big-endian || salt(i) || fingerprint(i)),  i from 0
node     = H(0x01 || left || right); an unpaired node moves up a level unchanged
root     = H(0x02 || count as 8 bytes, big-endian || top node)
```

`salt(i)` is 16 random bytes. `fingerprint(i)` is the token's fingerprint under the embedding model that the probe set names. The construction follows CoIn (Sun et al., arXiv 2505.13778), which commits to embeddings so that an auditor can check a count without reading the tokens. The count is hashed into the root, so one root cannot stand for two counts.

**R-4.4** The Seller MUST keep the salts and fingerprints until the later of 90 days after the period closes and the end of any dispute over it. `[II.3; VII.5 · seller · declared]`

**R-4.5** On audit, the Meter MUST check each opened leaf against the signed root and count. If any opening fails, the request's Reasoning Tokens MUST NOT be billed. `[II.3 · seller, meter · computed]`

**R-4.6** The Meter MUST open commitments only on its own probes, or on live requests with the Buyer's written consent or inside an attested enclave. `[III.6 · meter · declared]`

The hash tree proves how many leaves were committed. It does not prove that each leaf was useful reasoning. CoIn adds a learned check for that. v1.0 does not make the learned check normative (Section 23, problem 2).

---

## 5. Cached input and input weights

*Implements Article II, Section 4 and Article VI, Section 3.*

| Band | Input tokens in the request | Input weight | Cached input weight |
| --- | --- | --- | --- |
| C1 | up to 200,000 | 0.17 | 0.017 |
| C2 | above 200,000 | 0.34 | 0.034 |

**R-5.1** Every token record MUST state how many of the request's input tokens were served from cache. `[II.4; IV.1 · seller · schema]`

**R-5.2** Input MUST convert to Served Token equivalents as `(input - cached) × input weight + cached × cached weight`. The request's total input length, cached tokens included, sets one band for the whole request. `[II.4; VI.3 · seller, meter · computed]`

**R-5.3** A label, Seller or venue MUST NOT use any weight other than the published one. `[VI.3 · seller, meter, administrator · computed]`

**R-5.4** The charge for a request's input and Reasoning Tokens MUST be scaled by the request's served share: Served Tokens divided by output tokens claimed, and never above 1. A request with no Served Token carries no charge. `[III.1 · seller, meter · computed]`

Why: Article III, Section 1 bars billing for tokens that did not reach the Buyer within the limits. Input has value to the Buyer only through the output it led to.

**R-5.5** When a probe shows that a record misstates cached input, the Meter MUST correct that record and report `CACHE_MISREPORTED`. For every other request in the period whose countersignature expects more cached input than the record states, the Buyer's figure MUST then govern (`CACHE_CORRECTED`). With no such proof, the difference MUST be reported as `CACHE_DISPUTED` and changes no charge. `[II.4; VII.2; VII.5 · meter · computed]`

**R-5.6** The Seller MUST compare the input length the Buyer signed with its own count before serving, and refuse the request if they differ. A record whose input length differs from the signed request MUST NOT be used in settlement. `[VII.3 · seller, meter · computed]`

---

## 6. Deployments, grades and floors

*Implements Article VI, Sections 1 and 2, and Article IV, Section 1.*

### 6.1 Deployments

**R-6.1** A Deployment MUST be identified by `dep:` followed by the SHA-256 of the canonical JSON (R-8.1) of exactly six fields: `model`, `version`, `precision`, `tokenizer`, `serving_system` and `silicon_class`. `[I.1; II.9 · seller, meter · computed]`

**R-6.2** A Deployment whose identifier differs from a qualified one MUST qualify before any of its tokens are sold as Served Tokens. `[IV.1 · seller, meter · computed]`

**R-6.3** The Seller MUST treat as a Material Change any change to one of the six fields, and any other change that moves a suite score by 1% or more, or the 99th percentile of TTFT or TPOT by 5% or more, relative to the last qualification and in either direction. `[I.1; IV.1 · seller · computed]`

Changes that commonly do this without touching the six fields: new weights under an old version name, cache precision, a draft model, the chat template, the output parser, sampling defaults and the context limit. The notice schema lists them.

**R-6.4** A Material Change notice MUST be issued before the change takes effect, and the changed Deployment MUST requalify. `[IV.1 · seller · computed]`

**R-6.5** Every label MUST state the model, its version, precision, tokenizer, serving system and class of silicon. `[III.2; IV.1 · seller · schema]`

### 6.2 Grades

A Grade is a set of thresholds on a public suite. Floor version 2027.1 uses three tests: MMLU-Pro (knowledge), GPQA Diamond (reasoning) and IFEval (instruction following).

| Grade | MMLU-Pro | GPQA Diamond | IFEval |
| --- | --- | --- | --- |
| G1 | 45% | 30% | 78% |
| G2 | 65% | 45% | 85% |
| G3 | 80% | 75% | 85% |

**R-6.6** A Deployment qualifies for a Grade only if, on every suite, its score meets the Grade's threshold and is at least 99% of the reference run's score. A Meter MUST NOT register a Deployment that fails either test. `[IV.1; VI.1 · meter · computed]`

The reference run uses the same weights at the precision the maker released, with greedy decoding and the suite's own prompts. For closed weights it is the Seller's first qualification run, held by the Meter. The 99% test stops a strong model from being degraded to the threshold of its Grade unseen.

**R-6.7** Served Tokens MUST NOT be netted, averaged or ranked across Grades. `[VI.1 · meter, administrator · computed]`

**R-6.8** A floor version MUST NOT be used for a new qualification more than 12 months after it was published. `[VI.2 · meter, administrator · computed]`

**R-6.9** A contract MUST keep the floor version its label names until the contract expires. A registry entry under another floor version does not qualify the Deployment for that contract. `[VI.2; VII.7 · seller, meter · computed]`

**R-6.10** A Seller MUST give 90 days' notice before it withdraws a model or Grade a Buyer uses, with a migration path at an equal or lower effective price per Served Token. `[III.9 · seller · declared]`

**R-6.11** Every suspension from a Grade MUST be published in the registry with its dates and reason. Tokens served during it fail D1. `[VII.6 · meter · computed]`

---

## 7. Reference tokenizer and language bands

*Implements Article VI, Section 4.*

Contracts for one model count that model's own tokens. Figures that span models need one ruler. The reference tokenizer **SVT-RT1** is a rule rather than a vocabulary, so it favors no model maker and anyone can apply it from this page:

```
reference_tokens(text, band) = UTF-8 bytes of the NFC-normalized text / divisor(band)
```

The divisor of a band is 4 bytes times the median length of the band's languages relative to English, measured on the same document: the Universal Declaration of Human Rights. Equal content then counts about equally in every script. Table A.3 gives the divisors and the spread that remains inside each band.

**R-7.1** A figure or Index that spans models MUST count output in SVT-RT1 reference tokens. `[VI.4 · meter, administrator · computed]`

**R-7.2** The count MUST use the divisor of the text's language band. `[VI.4 · meter, administrator · computed]`

**R-7.3** A Meter MUST convert live counts with a factor measured for each tokenizer and band on a published corpus: total reference tokens divided by total raw tokens. It MUST NOT read a Buyer's output to do so. `[III.6; VI.4 · meter · computed]`

---

## 8. Records

*Implements Articles III, IV and XI.*

### 8.1 Form and signature

**R-8.1** Every document MUST be hashed and signed in the canonical form of RFC 8785 (JCS). Integers above 2^53 - 1 and all money amounts MUST be strings. `[V.5 · seller, buyer, meter, administrator · computed]`

**R-8.2** A signature MUST be Ed25519 over the canonical bytes of the document without its `signature` member. It names its key as `ed25519:` followed by the SHA-256 of the raw public key. `[IV.1; XI.1 · seller, buyer, meter, administrator · computed]`

`type` and `issued_at` are inside the signed bytes, so a signature on one kind of document is not valid on another.

### 8.2 The documents

| Document | Signed by | Schema |
| --- | --- | --- |
| Token record | Seller | `token-record` |
| Request authorization | Buyer client | inside `token-record` |
| Countersignature | Buyer client | `countersignature` |
| Price label | Seller | `price-label` |
| Material Change notice | Seller | `material-change` |
| Incident report | Seller, Meter or Administrator | `incident` |
| Probe result, reconciliation report | Meter | `probe-result`, `reconciliation-report` |

**R-8.3** The Seller MUST sign one token record for every request it serves. It states the arrival time, the time each token left, cache status and any Reasoning Token commitment. A request the Buyer countersigned and the Seller did not record MUST be reported as `SELLER_RECORD_MISSING` and MUST NOT be billed. `[IV.1; V.4 · seller, meter · computed]`

**R-8.4** A record MUST NOT hold a prompt, an output, or a hash of either. `[III.6 · seller, buyer, meter · schema]`

A hash of a short output can be reversed by trying likely outputs, so a hash is treated as content.

**R-8.5** The Buyer's client MUST sign each request before sending it, and MUST countersign what it received: the digest of the Seller's record, and the time and number of tokens in each arrival. `[III.5; VII.2 · buyer · computed]`

The signed request protects the Buyer, because a Seller cannot invent a request. It also protects the Seller, because a Buyer cannot escape a charge by withholding its countersignature (R-9.6).

**R-8.6** The Seller and the Meter MUST give the Buyer every countersigned record in this format, at no charge, for use with any other Seller, Meter or venue. `[III.5 · seller, meter · declared]`

**R-8.7** A Seller MUST issue a signed price label before any contract is formed, with every field of the `price-label` schema. `[III.10; IV.1 · seller · schema]`

**R-8.8** The price MUST be stated in US dollars per million Served Tokens, with the reservation fee stated apart from it. `[III.4; III.10; VII.1; XVI.4 · seller · schema]`

**R-8.9** A label MUST repeat its terms in plain language, as text that assistive technology can read. `[III.10 · seller · schema]`

**R-8.10** A Material Change notice MUST name the old and new Deployment, what changed, and when it takes effect. `[IV.1 · seller · schema]`

**R-8.11** An incident report MUST name what it affects, when it was discovered, the Deployments, keys and window involved, and the remedy. `[IV.1; XI.2 · seller, meter, administrator · schema]`

**R-8.12** A request ID MUST be unique within a contract. Exact copies of a document count once. Two different documents with one request ID MUST both be treated as void. `[IV.1; V.5 · seller, buyer, meter · computed]`

### 8.3 Exit and equal treatment

**R-8.13** A Seller MUST NOT bind a Buyer to more than two months' notice or charge for exporting records or data. It MUST support the Buyer's transition for 30 days and then hold its data for retrieval for 30 days. `[III.8 · seller · declared]`

**R-8.14** A Seller MUST NOT degrade a Buyer's Grade, routing or service because the Buyer used a right under the Constitution. `[III.12 · seller · declared]`

---

## 9. Reconciliation and settlement

*Implements Articles VII and X, Section 3.*

The inputs are the settlement terms, the key list, the Seller's log, the Buyer's log and the probe log. The output is a reconciliation report. Equal inputs give an equal report, whatever the order of the lines in each log.

**Step 1. Admit records.**

**R-9.1** The Meter MUST exclude a Seller record that fails its schema or signature, belongs to another contract, class or Deployment, reports more cached input than input, or has times that run backwards. It MUST refund in full any charge that rests on an excluded record. Records whose request arrived outside the period belong to another period. `[V.4; VII.2 · meter · computed]`

**Step 2. Count three times.** Each count applies Section 2 to the same requests with different evidence of delivery.

**R-9.2** The **Seller's count** MUST use the Seller's delivery times, up to the number of tokens the Seller claims. `[VII.2 · meter · computed]`

**R-9.3** The **Buyer's count** MUST cover only tokens the Buyer countersigned. Token *i*'s delivery time is the later of the Seller's time for it and the Buyer's arrival time less an allowance. The allowance is the transit allowance (1 s) plus both clocks' declared uncertainties. A token the Seller did not log takes the Buyer's arrival time. `[VII.2 · meter · computed]`

The allowance catches a backdated timestamp without charging the Seller for an ordinary network delay.

**Step 3. Compare.**

**R-9.4** The two counts agree when their difference is at most 0.1% of the larger. The test MUST be the same for excess and for deficiency. When they agree, the Seller's count MUST govern. `[VII.2; X.3 · meter · computed]`

**R-9.5** When they do not agree, the Meter's reconstruction MUST govern. `[VII.2 · meter · computed]`

**Step 4. Reconstruct.**

**R-9.6** The reconstruction MUST set each token's delivery time from the evidence in this order: `[VII.2 · meter · computed]`

1. A countersigned request uses the times of R-9.3.
2. A request with no countersignature, but with a valid signed request from the Buyer, uses the Seller's times.
3. A request with neither has no delivered tokens.
4. If probes measured a timing bias for the Deployment that exceeds the record's declared uncertainty, the bias is added to every delivery time.

The delivery logs are the `deliveries` of the Seller's record and the `receipts` of the countersignature. The probes supply the floor verdict, the cache findings and the timing bias.

**R-9.7** The party whose count lies further from the reconstruction MUST bear its cost. If both lie equally far, they share it equally. `[VII.2 · seller, buyer, meter · computed]`

**Step 5. Settle.**

**R-9.8** For each request, the charge owed is `(Served Tokens + served share × input equivalents) × price + served share × Reasoning Tokens × their price`. The refund MUST be the sum, over requests, of what was charged less what is owed, wherever that is positive. Undercharges are totaled apart and MUST NOT reduce a refund. `[III.1; III.7; VII.4 · seller, meter · computed]`

**R-9.9** A refund on charges already paid MUST be drawn from the Seller's bond without a claim by the Buyer. The Seller owes whatever the bond does not cover. Where the Buyer has not yet paid, the Seller invoices only what is owed. `[III.7; VII.4 · seller, meter · computed]`

**R-9.10** The bond MUST be at least the greater of the published floor and 10% of the trailing 90 days' billings, held by an independent custodian in a bankruptcy-remote account. `[IV.1 · seller · computed]`

**R-9.11** A Seller MUST restore a drawn bond within 30 days and is suspended from its Grades if it does not. `[IV.1; VII.4 · seller · declared]`

**R-9.12** When the Seller's count less the Buyer's has the same sign for ten consecutive periods, the Meter MUST report `ONE_SIDED_DIFFERENCES` to both parties. The finding changes no charge. `[VII.2; X.3 · meter · computed]`

Why: a tolerance is for error, and error falls both ways. A Seller that always overcounts by 0.09% stays inside the tolerance and still takes 0.09%.

**R-9.13** A guarantee of availability MUST be a term of the reservation fee and MUST NOT be converted to Served Tokens. `[VII.1 · seller · declared]`

**R-9.14** A reconciliation report MUST carry the Meter's certificate number and signature before it is used in settlement. `[V.4; X.2 · meter · computed]`

**R-9.15** Every quantity MUST be computed as an exact rational number and rounded once, at the end, to six decimal places, half to even. Square roots and the values derived from them use 50 significant decimal digits before that rounding. `[V.5 · meter · computed]`

**R-9.16** A Seller MUST admit an audit by any certified Meter a Buyer chooses, and MUST bear its cost when it finds a breach beyond tolerance. `[III.13 · seller · declared]`

Disputes follow Article VII, Section 5.

---

## 10. Probes and assurance levels

*Implements Articles III, IV and X.*

### 10.1 Mixing

**R-10.1** Probes MUST make up at least 1% of a Deployment's requests in each window for which a verdict is given. `[IV.1; X.1 · meter · computed]`

**R-10.2** The Meter MUST set probe times and items with a cryptographically secure random generator and keep the schedule secret until the window closes. `[IV.1; V.6 · meter · declared]`

**R-10.3** A probe MUST carry no mark. Its length, parameters and arrival pattern MUST be drawn to match live traffic, using only the counts and times in token records. `[III.6; IV.1 · meter · declared]`

**R-10.4** Before a probe set is used, a classifier trained to tell its probes from other traffic MUST be tested on at least 2,000 samples it has not seen, half of them probes. The set MUST NOT be used if the upper end of the 95% Wilson interval on the classifier's accuracy exceeds 55%. `[IV.1; V.6 · meter · computed]`

The comparison traffic is public or given with consent. The Meter does not read live prompts for this test.

**R-10.5** A Seller MUST NOT try to detect probes or treat them differently. `[IV.1 · seller · declared]`

### 10.2 The floor verdict

**R-10.6** The verdict MUST be `fail` when, on any suite, the one-sided upper confidence bound on the probe score lies below the Grade's threshold. The bound is the upper Wilson bound with z = 2.128, which gives a false-positive rate of at most about 5% across the three suites. Otherwise it is `pass`. `[III.3; X.1 · meter · computed]`

**R-10.7** With fewer than 1,000 scored items on any suite, the verdict MUST be `insufficient`. It fails no token and supports no claim above A0. `[X.1 · meter · computed]`

What this can see: at 1,000 items and a true rate near 80%, a shortfall of about 3.8 points is found with 80% power. A smaller shortfall needs more items. Section 23, problem 2, states this limit.

### 10.3 The gaming test

**R-10.8** A test for gaming MUST be registered before it runs, and MUST use this protocol. `[IV.2; V.6 · meter · computed]`

- **Arms.** Arm P is ordinary probes. Arm C is sealed items of the same kind, sent through consenting Buyers' accounts.
- **Hypothesis.** A Seller that does not recognize probes scores the same on both.
- **Statistic.** The pooled two-proportion z, `(p_P - p_C) / sqrt(p(1 - p)(1/n_P + 1/n_C))`.
- **Sample size.** At least 721 items per arm. This finds a gap of 95% against 90% with 90% power.
- **False-positive rate.** 1% per run, one-sided. The run is flagged when z exceeds 2.326.

**R-10.9** A finding of gaming MUST rest on two consecutive independent runs, both flagged. A Seller so found loses its Grade for 12 months. `[IV.2 · meter · computed]`

**R-10.10** The Meter MUST publish the protocol, the data and the final finding, after any appeal. It MUST also publish every failure of its own accuracy claims. `[IV.2; V.6; VIII.6 · meter · declared]`

### 10.4 What each level requires

| Level | Evidence that qualifies the claim |
| --- | --- |
| **A0 Declared** | A certified Meter reconciled the period's records, so counts and latency are verified. Quality is the Seller's word. |
| **A1 Probed** | A0, and a `pass` verdict (R-10.6) at the required probe rate (R-10.1) from a probe set that passed R-10.4. |
| **A2 Verified** | A1, and for open weights, verifiable computation shows that sampled outputs came from the reference weights. TOPLOC is one such method. |
| **A3 Attested** | A1, and a hardware attestation report for the enclave that served the traffic, with a published hash of the served weights that matches it. |

A3 does not require A2, so a model with closed weights can reach A3.

**R-10.11** Every claim of quality, label and print MUST state its Assurance Level. `[III.3; X.1 · seller, meter, administrator · schema]`

**R-10.12** A claim MUST NOT state a level above the one its evidence supports. `[X.1 · seller, meter · computed]`

**R-10.13** A claim of verified integrity MUST rest on A2 or A3. `[III.3 · seller, meter · computed]`

**R-10.14** A Seller that claims A3 MUST publish the weight hash and attestation report, and renew both after every Material Change. `[IV.1 · seller · declared]`

---

## 11. Cost of useful work and valid figures

*Implements Article II, Sections 8 and 10, and the Schedule.*

```
C = S / W
```

*S* is everything spent on the workload in the window. *W* is the compliant work delivered. *C* is in US dollars per million Served Tokens, or per Compliant Task.

**R-11.1** *S* MUST include every failed and every retried request, and every fee that is not tied to one request. Work that failed MUST NOT enter *W*. `[II.8 · seller, buyer, meter · computed]`

*S* has a declared basis. `billed` counts what was charged for every request. `settled` counts what the Buyer paid after refunds.

**R-11.2** When *W* is zero, *C* MUST be reported as undefined, and never as zero or as a large number. `[II.8 · meter · computed]`

**R-11.3** The scope MUST be declared before the window opens and MUST cover every request in it. Results MUST be reported for each declared group and in aggregate. Shared spend is divided among groups in proportion to attempted tokens, so that the parts add up to what was paid. `[II.10 · meter · computed]`

**R-11.4** Every figure MUST carry a 95% interval by the Wilson score method on the compliance rate *p* = *W* / *attempted*, with the number of requests as the number of trials. If the interval on *p* is [*l*, *u*], the interval on *C* is [*S* / (*attempted* × *u*), *S* / (*attempted* × *l*)]. `[II.10 · meter · computed]`

Requests are the trials because tokens in one request share its fate. Counting tokens would make the interval far too narrow. z is 1.959963984540054.

**R-11.5** Every figure MUST carry a curve of compliance rate and cost with every limit multiplied by 0.5, 0.75, 1, 1.5 and 2. `[II.10 · meter · computed]`

**R-11.6** Every figure MUST carry the latency margin at the 50th and 99th percentiles of requests, by nearest rank: `1 - measured / limit` for TTFT and aggregate TPOT, or for completion time. `[II.10 · meter · computed]`

**R-11.7** The window MUST be split at its midpoint by request arrival time. It MUST be marked transient when the costs of its halves differ by more than 10% of the cost of the whole, or when either half has no cost. `[II.10 · meter · computed]`

**R-11.8** A figure MUST state the workload; the model with its version, precision and tokenizer; the placement and offered load; the service-level objective; the quality floor and the share of output tested; the window; and everything this section requires. A figure that lacks any of these is not valid. `[II.10 · seller, buyer, meter, administrator · schema]`

---

## 12. Comparison across models

*Implements Article II, Section 9.*

**R-12.1** Two figures MAY be compared per Served Token only when model, version, precision and tokenizer are all equal. Any other comparison MUST use the price per Compliant Task, and is refused when either side lacks one. `[II.9 · meter, administrator · computed]`

**R-12.2** A request MUST count as a Compliant Task only when its output was acceptable under the task panel and every one of its output tokens was a Served Token. `[I.1; II.9 · meter · computed]`

**R-12.3** Where the two prices rank Deployments differently, the ranking by price per Compliant Task MUST govern. `[II.9 · meter, administrator · computed]`

**R-12.4** An Index print MUST show the price per Compliant Task on the Grade's task panel beside the price per Served Token. `[II.9 · administrator · schema]`

The task panel for a Grade in v1.0 is its three suites. One item is one task, and its public answer key decides whether the output was acceptable.

---

## 13. Accounting of loss

*Implements Article II, Section 11.*

| Layer | Lost quantity | Denominator |
| --- | --- | --- |
| Unallocated | Capacity leased and not allocated | Capacity leased |
| Idle | Capacity allocated and not busy | Capacity allocated |
| Configuration | Output forgone against the best configuration | Output of the same silicon at its best measured configuration |
| Placement | Output per dollar forgone against a better-suited class of silicon | Output per dollar of the best-suited class of silicon |

**R-13.1** A statement of loss MUST give all four layers, each as a rate over its own denominator with its own provenance label. A layer that was not measured is stated as unknown. `[II.11 · seller, meter · computed]`

**R-13.2** The layers MUST NOT be added. A single rate MAY be given only when all four are known, only beside them, and only as `1 - (1 - r1)(1 - r2)(1 - r3)(1 - r4)` with the rule stated. `[II.11 · seller, meter · computed]`

---

## 14. Provenance labels

*Implements Article II, Section 12.*

| Label | How the figure was obtained |
| --- | --- |
| Measured | Observed on the system in question by a stated method |
| Configured | Read from a setting, price list or contract |
| Specified | Taken from a maker's data sheet or a standard |
| Simulated | Produced by running a model of the system |
| Estimated | Inferred or assumed |

**R-14.1** Every published figure MUST carry exactly one label. `[II.12 · seller, meter, administrator · schema]`

**R-14.2** A derived figure MUST carry the weakest label among its inputs. The order, strongest first, is the order of the table. `[II.12 · seller, meter, administrator · computed]`

**R-14.3** A comparison MAY be labeled measured only when every side was measured. Otherwise it MUST carry the weakest label among them. `[II.12 · seller, meter, administrator · computed]`

---

## 15. Reference rating for capacity

*Implements Article II, Section 5.*

Capacity rented by time, on which the Buyer runs its own model, may be priced by time. Its offer carries a rating, so that it can be compared on output.

**R-15.1** Every offer of rented capacity MUST carry a Reference Rating: Served Tokens per unit-hour for every model on the panel at both shapes. A rating with a missing cell MUST NOT be published. `[II.5 · seller · computed]`

**R-15.2** A rating MUST name the unit it rates, which is whatever the listing rents by the hour: a device, a slice or a system. It MUST name the Meter that measured it. `[II.5; VI.5 · seller, meter · schema]`

Rating the rented unit and not "a GPU" lets one table hold a processor, a pod slice and a wafer-scale system.

**R-15.3** The Administrator MUST publish the yield of Served Tokens per unit-hour by Grade and class of silicon: Served Tokens × 3,600 / (seconds × units). `[II.5 · administrator · computed]`

**R-15.4** The panel MUST be reviewed and rotated every year under Section 22. `[II.5; VI.6 · administrator · declared]`

| Panel model, 2027 | What limits it |
| --- | --- |
| Llama 3.1 8B Instruct | Small and dense; fits one small device |
| Llama 3.1 405B Instruct | Large and dense; memory capacity and bandwidth |
| gpt-oss-120b | Mixture of experts with a small active share |
| DeepSeek-R1 | Large mixture of experts; memory capacity and interconnect |

Shapes: 8,192 tokens in and 256 out (limited mainly by arithmetic), and 256 in and 2,048 out (limited mainly by memory bandwidth). A model that a unit cannot hold scores zero, and the zero is published.

---

## 16. Conversion to goodput

*Implements Article II, Section 7.*

Serving research defines goodput as the highest request rate at which a goal share of requests meets TTFT and TPOT limits (Zhong et al., DistServe, OSDI 2024). That goodput measures output under a deadline, so a conversion exists.

**R-16.1** Given runs at several offered loads, with the same limits and the same floor, goodput *G* MUST be taken as the highest request rate whose share of fully compliant requests is at least the attainment goal. The goal is 90% where the other party states none. At that load: `[II.7 · meter, administrator · computed]`

```
Served Tokens per second = G × Served Tokens per request
```

Both factors on the right are measured at the same load. The conversion fails across different limits, floors or workloads.

**R-16.2** No conversion exists from uptime, replica availability or runtime goodput, because none of them measures output. A party MUST NOT publish one. It MAY publish an output rate measured under the same limits instead. `[II.7; III.4 · seller, meter, administrator · computed]`

---

## 17. Index inputs

*Implements Article IX.*

**R-17.1** A print MUST draw first on settled transactions. It adds executed contracts only if those fall short of the minimum, and firm quotes only if the two together still do. `[IX.3 · administrator · computed]`

**R-17.2** A print MUST be withheld when its inputs fall below the minimum: 10 inputs, 3 Sellers, 3 Buyers, and no Seller above 50% of volume. `[IX.3 · administrator · computed]`

**R-17.3** Each print MUST state its mix of inputs by volume. `[IX.3 · administrator · computed]`

**R-17.4** The price MUST be the volume-weighted median: the lowest price at which the inputs at or below it hold at least half the volume. `[IX.4 · administrator · computed]`

**R-17.5** Affiliates MUST count as one Seller or one Buyer. `[I.1; IX.3 · administrator · computed]`

**R-17.6** Until an Administrator is appointed, every print MUST carry the notice in the `index-print` schema: it is a reference print, it is not the Index, and nothing settles on it. `[IX.7 · administrator · schema]`

**R-17.7** Each print MUST link to the raw samples behind it. `[V.5; IX.4 · administrator · schema]`

---

## 18. Meter certification

*Implements Articles V and X.*

**R-18.1** A Meter MUST NOT be used in settlement before it holds a certificate number on the public register. `[V.4; X.2 · meter · computed]`

**R-18.2** A Meter MUST expose the reference harness interface: a command that takes a bundle and prints the report as canonical JSON. Apart from `meter`, `issued_at` and `signature`, its bytes MUST equal the reference implementation's. `[V.5; X.2 · meter · computed]`

```
<meter> reconcile BUNDLE --json     BUNDLE holds terms.json, keys.json,
<meter> count     BUNDLE --json     seller.jsonl, buyer.jsonl, probes.jsonl
<meter> cuw       BUNDLE --json     and, for cuw, declaration.json
```

**R-18.3** On the certifier's live reference traffic, a new Meter's count MUST agree with the reference count within the acceptance tolerance (0.1%), and a Meter in service within the maintenance tolerance (0.2%). The maintenance tolerance MUST NOT exceed twice the acceptance tolerance. Both apply equally to excess and deficiency. `[X.3 · meter · computed]`

The interface test is exact because it is arithmetic. The live test has a tolerance because the Meter captures its own evidence.

**R-18.4** Every change to a Meter's measurement parameters MUST be an entry in a hash-chained log. Each entry holds the SHA-256 of the one before it, and the Meter publishes the latest hash. `[X.4; XI.4 · meter · computed]`

**R-18.5** Every entry MUST name at least two approvers. A change made by an automated agent needs them too. `[XI.4 · meter, administrator · computed]`

**R-18.6** A Meter MUST be re-verified every 12 months by an audit chosen at random, and whenever the Oversight Committee selects it. `[X.5 · meter · declared]`

**R-18.7** Every probe result MUST name the version of its probe set and where its protocol was registered. Timing references and the reference tokenizer are versioned with this Specification. `[V.6; X.6 · meter · schema]`

**R-18.8** A Meter Operator MUST meet Article V, Sections 1 to 3: it does not sell, buy or broker the capacity it measures, takes no Seller's payment for measurement, ranking or placement, draws less than 10% of its annual net revenue from any one Seller, and keeps its graders apart from fees. `[III.15; V.1; V.2; V.3 · meter · declared]`

---

## 19. Privacy

*Implements Article III, Sections 6 and 11.*

**R-19.1** A Meter MUST NOT read, receive or store a Buyer's prompts or outputs. It sees counts, times and its own probes. `[III.6 · meter · declared]`

**R-19.2** A Meter MUST audit live content only with the Buyer's written consent, or inside a hardware-attested enclave whose code is published. `[III.6 · meter · declared]`

**R-19.3** Audit material that holds a Buyer's content MUST be deleted within 30 days, and the deletion attested to the Buyer in writing. `[III.11 · meter · declared]`

**R-19.4** Signed and countersigned records, Index inputs and audit trails MUST be kept for 5 years, then deleted, with the deletion attested for any record tied to a Buyer. `[III.11; XII.6 · seller, meter, administrator · declared]`

**R-19.5** Data a Meter Operator sells MUST be aggregated so that no Buyer or Seller can be identified, and each sale disclosed with the class of purchaser named. `[V.1 · meter · declared]`

---

## 20. Security

*Implements Article XI.*

**R-20.1** Every signing key MUST be generated and held in a hardware security module. A cloud key service backed by one qualifies. `[XI.1 · seller, buyer, meter, administrator · declared]`

**R-20.2** A key MUST be replaced at least every 366 days. `[XI.1 · seller, buyer, meter, administrator · computed]`

**R-20.3** Every key MUST be on the published key list with its owner, role and validity. A revocation MUST state when control of the key was lost (`invalid_from`), and every document issued at or after that moment MUST be rejected. `[XI.1 · seller, buyer, meter, administrator · computed]`

**R-20.4** An incident that affects record integrity, model integrity or Buyer data MUST be reported within 24 hours of discovery, and in public within 30 days. `[IV.1; XI.2 · seller, meter, administrator · computed]`

**R-20.5** A Meter Operator and the Administrator MUST run a coordinated disclosure program with safe harbor for research in good faith. `[XI.3 · meter, administrator · declared]`

---

## 21. Energy disclosure

*Implements Article IV, Section 1, item 9. Reserved for version 1.1.*

The Schedule begins energy disclosure with version 1.1. The fields are defined now so that records need no new format: `energy_j` in the token record (joules for the request at the rented unit's power input), and `energy_j_per_thousand_svt` in the price label.

**R-21.1** In version 1.0 both fields MUST be absent or null. `[IV.1 · seller · schema]`

---

## 22. Versioning and change control

*Implements Articles VI, VII, XIV and XV.*

Versions follow semantic versioning. A major version changes what counts as a Served Token. A minor version changes a parameter, Grade, weight, panel or suite, or adds a field. A patch changes no measurement.

**R-22.1** A change MUST carry a version number, a changelog entry, 60 days of public comment before adoption, and an effective date at least 30 days after adoption. `[XV.2; XV.4 · administrator · computed]`

**R-22.2** A change that the Administrator estimates would move any Grade's Index level by more than 1% MUST also have a public consultation. `[VI.6 · administrator · computed]`

**R-22.3** A contract MUST keep the version it references until it expires or both parties agree to move. Every document states its version. `[VII.7 · seller, meter · schema]`

**R-22.4** An emergency patch MUST take effect within 72 hours of adoption, expire within 90 days unless ratified, and narrow no right in Article III. `[XIV.1; XIV.2 · administrator · computed]`

**R-22.5** Every public comment MUST receive a published answer. `[III.14; XV.2 · administrator · declared]`

Until the Steering Group is seated, Reckon Research maintains this text in public, accepts every comment and publishes every answer (Article VIII, Section 10).

---

## 23. Open problems

The nine problems come from the paper. Each has its current answer and its status in this version.

| # | Problem | Answer in v1.0 | Status |
| --- | --- | --- | --- |
| 1 | Training output | None. The candidate is a trained token: one token of training data consumed in a step that reaches a durable checkpoint within a declared step time, with loss parity as the floor | **Open** |
| 2 | Cost of checking the floor | Sampled probes with a stated error rate (Section 10). At 1,000 items per suite they miss shortfalls under about 3.8 points. The hash tree of Section 4 proves a count and not usefulness | **Partial** |
| 3 | Input and prefill | Published weights in two context bands (Section 5), set from list prices until a prefill study measures cost | **Addressed**, values provisional |
| 4 | Tokenizer inflation | A byte-based reference tokenizer with measured language bands (Section 7). Code and mixed-language text have no band of their own | **Addressed**, values provisional |
| 5 | Fungibility across models | Three Grades on three public suites, with the price per Compliant Task governing across models (Sections 6 and 12). Whether three suites capture what Buyers value is untested | **Partial** |
| 6 | Non-text workloads | None. R-1.6 bars settling them in Served Tokens | **Open** |
| 7 | Raw capacity rentals | A Reference Rating on four models at two shapes, in full (Section 15) | **Addressed**, panel provisional |
| 8 | Metering without reading content | Two signed logs, reconciliation and unmarked probes (Sections 8 to 10). Not yet run in the field | **Partial** |
| 9 | Reservation and readiness | A reservation fee beside the token price, with availability as a term of the fee (Section 9) | **Addressed** |

---

## 24. What would falsify this specification

The paper registered four studies. All report by March 6, 2027, whatever they find. This table states what each outcome would change.

| Study | Result that counts against SVT | What changes in v1.x |
| --- | --- | --- |
| Rented-capacity run: MI355X and B200, same limits, open harness | Cost per Served Token within 1.2x across the two | List prices already track output. The Reference Rating (R-15.1) drops to a recommendation, and the case for an output unit across silicon is withdrawn from this text |
| Buyer interviews: ten teams spending $50,000 or more a month | Six or more of ten prefer hours of a named chip once shown the terms | Settlement in Served Tokens becomes optional beside hours with a rating. Sections 9 and 15 trade places as the default |
| Grade and probe pilot: one model, three providers, 30 days, 1% probes | Probes miss a seeded 4-bit quantization, or flag more than 5% of unchanged days | A miss raises the sample size, or moves the floor to A2 evidence. Excess flags raise the critical value. A1 is suspended as a level until one of these passes |
| Steering group invitations | No buyer, no seller, or fewer than two outside members accept | The text stays labeled a Reckon Research proposal, and no 2.0 is issued |

Three results outside those studies would also count against this text:

1. Two independent implementations read the same bundle and print different reports. Then the text is ambiguous, and the fix is a patch to the text.
2. A parameter change that favors one class of silicon at equal output, deadline and quality. Then it violates Article VI, Section 5 and is withdrawn. See [docs/SILICON-NEUTRALITY.md](docs/SILICON-NEUTRALITY.md).
3. A Seller that raises its count of Served Tokens while Buyers' accepted tasks fall. Then the floor does not measure what matters.

---

## Appendix A. Parameters

<!-- BEGIN GENERATED: appendix-a (python scripts/build_docs.py) -->
### A.1 Values the Constitution fixes

Used exactly as the Schedule of Parameters fixes them. This Specification cannot change them.

| Article | Parameter | Value | Used in |
| --- | --- | --- | --- |
| II.10 | Confidence of the interval on the cost of useful work, by the Wilson score method on the compliance rate | 95% | Section 11 |
| II.10 | Range of the curve of compliance and cost: at least five objectives, from half to twice the declared limit | 0.5, 0.75, 1, 1.5, 2 times the limit | Section 11 |
| II.10 | Largest difference between the two halves of a window, as a share of the cost of useful work | 100,000 ppm (10%) | Section 11 |
| III.8 | Longest notice period a Buyer may be bound to | two months | Section 8 |
| III.8 | Transition support after notice | 30 days | Section 8 |
| III.8 | Data held for retrieval after transition | 30 days | Section 8 |
| III.9 | Notice before withdrawing a model or Grade | 90 days | Section 6 |
| IV.1 | Performance bond, as a share of the trailing 90 days' billings; the bond is the greater of this and a published floor | 100,000 ppm (10%) | Section 9 |
| IV.1 | Restoration of a drawn bond | 30 days | Section 9 |
| XI.2 | Report of an incident, from discovery | 24 hours | Section 20 |
| XI.2 | Public report of an incident | 30 days | Section 20 |
| IV.1 | Specification version from which energy disclosure begins | 1.1 | Section 21 |
| IV.2 | Loss of Grade for gaming probes | 12 months | Section 10 |
| VI.2 | Longest interval between renewals of Grade floors | 12 months | Section 6 |
| VI.6 | Index movement requiring public consultation, as a share of a Grade's Index level | 10,000 ppm (1%) | Section 22 |
| X.5 | Re-verification of each Meter | 12 months | Section 18 |
| XII.6 | Retention of signed and countersigned records, Index inputs and audit trails | 5 years | Section 19 |
| XIV.1 | Effect of an emergency patch | 72 hours | Section 22 |
| XIV.2 | Expiry of an unratified emergency patch | 90 days | Section 22 |
| XV.2 | Public comment on a proposal | 60 days | Section 22 |
| XV.4 | Earliest effective date after adoption | 30 days | Section 22 |

### A.2 Values this Specification proposes

**Every value below is provisional, open for comment until March 6, 2027.** "My pick" means that no outside source fixes the value and the author chose it for the reason given.

| Article | Parameter | Value | Rationale | Source | Tier |
| --- | --- | --- | --- | --- | --- |
| II.2 | Interactive class: time to first token, base ceiling | 2,000 ms | The Server limit of MLPerf Llama 2 70B, the benchmark behind the paper's evidence. Later MLPerf models use 2 s to 6 s. | MLCommons inference rules | 1 |
| II.2; VII.3 | Interactive class: time to first token, added per declared input token | 425,000 ns per input token (0.425 ms) | The line through two MLPerf Server limits: 2 s for short prompts and 6 s at the 9,400-token mean input of Llama 3.1 405B. (6.0 - 2.0) s / 9,400 = 0.4255 ms, rounded to 0.425 ms. The two limits belong to models of different size, so the slope also carries model size. My pick. | MLCommons inference rules; MLCommons, LLM benchmarks in Inference v5.0 | 1 |
| II.2 | Interactive class: time per output token, ceiling | 200 ms per output token | The Server limit of MLPerf Llama 2 70B. It is loose: newer MLPerf Server limits are 80 ms to 175 ms. A label may declare any tighter limit. | MLCommons inference rules | 1 |
| II.2 | Batch class: completion window, ceiling | 86,400 s (24 h) | The completion window commercial batch APIs state. | Microsoft, Azure OpenAI Service pricing (Batch API) | 1 |
| II.2 | Asynchronous class: completion window, ceiling | 7,200 s (2 h) | Sits between interactive and batch. One large seller prices background work at a 2-hour completion window. | OpenAI, API pricing (background completion windows) | 1 |
| VII.3 | Largest declared clock uncertainty a record may carry | 10,000,000 ns (10 ms) | 0.5% of the 2 s base limit, and reachable with ordinary network time synchronization inside a data center. My pick. | my pick | 3 |
| VII.2 | Time allowed between the Seller's edge and the Buyer's client before the gap counts as evidence against the Seller's timestamp | 1,000,000,000 ns (1 s) | Several times a long intercontinental round trip, so an honest Seller is not charged for the Buyer's network, while backdating by more than 1 s is caught. My pick. | my pick | 3 |
| VII.2; X.3 | Acceptance tolerance | 1,000 ppm (0.1%) | Ten times tighter than the 1.0% acceptance tolerance for vehicle chargers, because token counts are discrete and both parties hold the same stream. My pick. | NIST Handbook 44, Section 3.40, T.2.1 (structure only) | 1 |
| X.3 | Maintenance tolerance for Meters in service | 2,000 ppm (0.2%) | Twice acceptance, the most the Constitution allows, and the same 1:2 ratio Handbook 44 uses for vehicle chargers. | NIST Handbook 44, Section 3.40, T.2.1 | 1 |
| VII.2; X.3 | Run of same-sign differences that must be reported as one-sided | 10 consecutive periods | If errors fell either way with equal chance, ten in a row on one side would occur about once in 512 runs. Handbook 44 likewise treats errors predominantly in the device user's favor as improper maintenance. My pick. | NIST Handbook 44, G-UR.4.1, as applied in 8 Ill. Adm. Code 600.770 | 1 |
| II.4; VI.3 | Input and Cached Input weights by context band: C1 up to 200,000 input tokens, 0.17 and 0.017; C2 above, 0.34 and 0.034 | stated at left | 0.17 is the median of three sellers' published input-to-output price ratios: 0.125 (Google, Gemini 2.5 Pro), 0.167 (OpenAI, GPT-5.5) and 0.20 (Anthropic). Cached input at one tenth of input is the usual list discount. The break at 200,000 tokens and the doubling above it follow Google's published list. Touchmark's 0.20 and 0.02 is a precedent, not the basis. List prices carry margin as well as cost, so a measured prefill study should replace this. | Google, OpenAI and Anthropic published API price lists, read December 31, 2026 | 1 |
| VI.1 | Grade thresholds, floor version 2027.1: MMLU-Pro / GPQA Diamond / IFEval. G1 45% / 30% / 78%; G2 65% / 45% / 85%; G3 80% / 75% / 85% | stated at left | Set a few points below public anchors, so that a faithful deployment of the anchor model clears its Grade: Llama 3.1 8B (48.3 / 31.8 / 80.4) for G1, Llama 3.1 70B (66.4 / 48.0 / 87.5) for G2, and 2025 reasoning models at 82 to 90 on MMLU-Pro for G3. My pick. | Meta, Llama 3.3 model card; DeepSeek-V3.2 report, Table 2 | 1 |
| IV.1; VI.1 | Smallest share of the reference run's score a Deployment must keep on every suite | 990,000 ppm (99%) | MLPerf's accuracy gate. A Grade threshold alone would let a strong model be degraded down to the threshold unseen. | MLCommons inference rules | 1 |
| I.1 | Material Change: smallest relative movement in any suite score | 10,000 ppm (1%) relative | The complement of the 99% fidelity gate. | MLCommons inference rules | 1 |
| I.1 | Material Change: smallest relative movement in the 99th percentile of time to first token or time per output token | 50,000 ppm (5%) relative | Large enough to sit above ordinary daily variation, small enough to catch a change of hardware or batching. My pick, to be replaced by measured session drift. | my pick | 3 |
| VI.4 | Reference tokenizer SVT-RT1: size of one reference token in English | 4 UTF-8 bytes of English | A convention that keeps one reference token close to one token of common English tokenizers. Its size cancels in any comparison, so it favors no model. My pick. | my pick | 3 |
| VI.4 | Language bands and their divisors | Table A.3 | Measured, not chosen: the median byte length of the same text in each band's languages, relative to English, times 4. | Universal Declaration of Human Rights, npm udhr 6.0.0; data/udhr_bytes.json | 1 |
| IV.1; X.1 | Smallest share of a Deployment's requests that are probes | 10,000 ppm (1%) of requests | The rate pre-registered for the grade and probe pilot. | Goodput Is Not a Unit of Account, pre-registered studies | 3 |
| X.1 | Smallest sample on which a floor verdict may be given | 1,000 items per suite per window | At 1,000 items and a true rate near 80%, a shortfall of about 3.8 points is found with 80% power. Smaller shortfalls need more items. My pick. | my pick; power from the normal approximation | 3 |
| X.1 | Quantile for the floor verdict: one-sided, 5% across three suites | 2.128045234184984 standard normal quantile | 5% is the largest share of unchanged days the pilot allows to be flagged. Divided by three suites, each gets 1.67%. | Goodput Is Not a Unit of Account, pre-registered studies | 3 |
| IV.1 | Indistinguishability test: sample size | 2,000 samples, half of them probes | A classifier guessing at chance then has a 95% upper bound of 52.2%, clear of the 55% limit. My pick. | my pick | 3 |
| IV.1 | Indistinguishability test: largest upper bound on a classifier's accuracy at telling probes from traffic | 550,000 ppm (55%) | 50% is a coin toss. At 55% a Seller that favors what it takes for probes gains little. My pick. | my pick | 3 |
| IV.2 | Gaming test: smallest sample per arm | 721 items per arm | Finds a 5-point gap, 95% against 90%, with 90% power at a 1% false-positive rate, by the two-proportion formula. | my pick; derivation in Section 10 | 3 |
| IV.2 | Gaming test: critical value, a one-sided 1% false-positive rate per run | 2.3263478740408408 standard normal quantile | The penalty is 12 months without a Grade, so the test is strict, and a finding needs two independent runs: 1 in 10,000 if the runs are independent. My pick. | my pick | 3 |
| IV.1 | Published floor of the performance bond | 10000.000000 USD | Keeps refunds funded for a new Seller whose trailing billings are near zero, at a level a small Seller can post. My pick. | my pick | 3 |
| IX.3 | Minimum inputs to an Index print: 10 inputs, 3 unaffiliated Sellers, 3 unaffiliated Buyers, no Seller above 50% of volume | stated at left | Three is the fewest Sellers with which no one of them can see the others' prices by subtraction from a published aggregate. My pick. | my pick | 3 |
| II.5 | Reference Rating panel, 2027: Llama 3.1 8B, Llama 3.1 405B, gpt-oss-120b, DeepSeek-R1 | stated at left | Open weights from three makers, all with MLPerf reference implementations, spanning 8 billion to 671 billion parameters, dense and mixture-of-experts. My pick. | MLCommons inference rules | 1 |
| II.5 | Reference Rating shapes: 8,192 in and 256 out (compute-bound); 256 in and 2,048 out (memory-bound) | stated at left | Prefill is limited mainly by arithmetic and decode mainly by memory bandwidth, so the pair spans both limits on every panel model. My pick. | my pick | 3 |
| II.7 | Attainment goal used when converting to DistServe-style goodput, where the other party states none | 900,000 ppm (90%) | The example goal in the DistServe paper. | Zhong et al., DistServe, OSDI 2024 | 2 |
| XI.1 | Longest validity of a signing key | 366 days | The short end of the one to three years NIST suggests for private signature keys, with one day of slack for leap years. | NIST SP 800-57 Part 1 Rev. 5, Table 1 | 1 |
| III.11 | Retention period for audit material that holds Buyer content | 30 days | Long enough for one monthly settlement and a dispute over it. Signed records hold no content and follow the five-year rule. My pick. | my pick | 3 |

### A.3 Language bands

Provisional. The divisor is 4 × the band's median byte length / the English byte length, on the Universal Declaration of Human Rights. The last column shows how far a language's own length lies from its band's median. That residue is the error the band leaves, and it is the case for narrower bands.

| Band | Languages measured | Divisor (bytes per reference token) | Spread inside the band |
| --- | --- | --- | --- |
| english | eng | 4.00 | +0% to +0% |
| latin | fra, deu, spa, por, ita, nld, pol, vie, ind, tur, swh | 4.53 | -17% to +24% |
| cyrillic-greek | rus, ukr, bul, ell | 7.94 | -8% to +7% |
| arabic-hebrew | arb, heb, pes | 5.13 | -5% to +19% |
| chinese | cmn_hans, cmn_hant | 3.05 | -0% to +0% |
| japanese-korean | jpn, kor | 4.44 | -3% to +3% |
| indic-sea | hin, ben, tam, tel, mar, tha, mya, khm | 11.48 | -14% to +40% |

English has its own band because it is the baseline and would otherwise be undercounted beside longer Latin-script languages. Languages are ISO 639-3 codes.
<!-- END GENERATED: appendix-a -->

---

## Appendix B. Sources

Tier 1 is primary material from the party that sets the rule or makes the claim. Tier 2 is peer-reviewed or independent research. Tier 3 is Reckon Research's own work or judgment.

| Tier | Source | Used for |
| --- | --- | --- |
| 1 | [The Compute Constitution v0.1](https://github.com/reckonresearch/compute-constitution/blob/main/CONSTITUTION.md) | Every rule; Table A.1 |
| 3 | [Goodput Is Not a Unit of Account v1.0](https://github.com/reckonresearch/compute-constitution/blob/main/papers/goodput-is-not-a-unit-of-account.md) | Probe rate, error rate, open problems, studies |
| 1 | RFC 2119, RFC 8174, RFC 3339, RFC 8785, RFC 8032 | Key words, timestamps, canonical JSON, Ed25519 |
| 1 | [MLCommons inference rules](https://github.com/mlcommons/inference_policies/blob/master/inference_rules.adoc), commit d3eba2f | Latency limits, 99% accuracy gate, panel models, GPQA Diamond in a serving benchmark |
| 1 | [MLCommons, LLM benchmarks in Inference v5.0](https://mlcommons.org/?p=2670) | 9,400-token mean input of Llama 3.1 405B |
| 1 | [NIST Handbook 44, Section 3.40](https://www.nist.gov/document/2026-nist-handbook-44-section-340) | Acceptance 1.0% and maintenance 2.0% for vehicle chargers |
| 1 | [8 Ill. Adm. Code 600.770](https://d1tvxue8o4w0fl.cloudfront.net/regulation/illinois-administrative-code/title-8-agriculture-and-animals/part-600-weights-and-measures-act/subpart-f-liquid-petroleum-measuring-devices/section-600770-maintenance-of-equipment) | How Handbook 44 G-UR.4.1 treats one-sided error |
| 1 | [NIST SP 800-57 Part 1 Rev. 5](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-57pt1r5.pdf) | Key lifetime |
| 1 | Published API price lists: [Google](https://ai.google.dev/gemini-api/docs/pricing), [OpenAI](https://openai.com/api/pricing/), [Anthropic](https://platform.claude.com/docs/en/about-claude/pricing), read December 31, 2026 | Input and cached input weights |
| 1 | [Azure OpenAI pricing](https://azure.microsoft.com/en-gb/pricing/details/azure-openai/); [OpenAI API pricing](https://developers.openai.com/api/docs/pricing) | 24-hour batch window; 2-hour background window |
| 1 | [Meta, Llama 3.3 model card](https://build.nvidia.com/meta/llama-3_3-70b-instruct.md); [DeepSeek-V3.2 report](https://arxiv.org/pdf/2512.02556) | Grade anchors |
| 1 | Universal Declaration of Human Rights, npm `udhr` 6.0.0 | Language bands |
| 2 | [CoIn, Sun et al.](https://arxiv.org/pdf/2505.13778) | Reasoning Token commitment |
| 2 | [TOPLOC, ICML 2025](https://proceedings.mlr.press/v267/ong25a.html) | Evidence for A2 |
| 2 | [DistServe, OSDI 2024](https://arxiv.org/pdf/2401.09670) | Goodput definition and 90% goal |
| 1 | E. B. Wilson, Journal of the American Statistical Association 22 (1927) | Wilson interval |
