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
- `computed and declared`: a vector runs part of the rule, and the party states that it meets the rest.
- `declared`: no record can prove the rule. The party states that it meets it, with evidence, in a conformance statement (R-1.1). A certifier inspects the evidence.

Capitalized terms have the meaning given in Article I, Section 1 of the Constitution. Numbers fixed by the Constitution are in Table A.1. Every other number a rule relies on is **provisional** and is in Tables A.2 and A.3 with its rationale and source, except sizes that only fix a format, such as the 16 bytes of a salt, which stand in their rule. "ppm" means parts per million. All times are integers in nanoseconds. All arithmetic is exact until the final rounding (R-9.18).

---

## 1. Scope and conformance classes

*Implements Articles I, III, V, X and XII.*

This Specification makes the Served Token countable, signable, reconcilable and reproducible from public material. It covers managed text inference, where the Seller runs the model. It does not govern how capacity is allocated, how safe a model is, or what anyone charges.

| Class | What it implements |
| --- | --- |
| **Seller** | Signs records and labels (8), qualifies Deployments (6), admits probes (10), posts a bond (9) |
| **Buyer client** | Signs each request and countersigns what it received (8) |
| **Meter** | Counts (2), reconciles (9), probes (10), holds a certificate (18) |
| **Venue** | Lists offers with their labels, weights and levels unchanged (3, 5, 8, 13) |
| **Administrator** | Publishes weights, Grades and the Index (5, 6, 17), runs change control (22) |

**R-1.1** A party that claims conformance MUST publish a conformance statement for its role that lists every `declared` rule for that role, states that it meets each one, and gives evidence for each. `[IV.1; V.4; X.2 · seller, buyer, meter, venue, administrator · computed]`

Articles IV, V and X reach the Seller and the Meter. For the other roles the statement is a convention of this Specification.

**R-1.2** An implementation MUST reproduce the expected result of every vector in `vectors/`. Appendix C states the format of a vector and of a report. `[V.5 · meter · computed]`

**R-1.3** An implementation MUST reject a document that fails its JSON Schema, repeats a key within an object, or has an unknown `type`. `[V.5 · seller, buyer, meter, venue, administrator · computed]`

**R-1.4** Where this Specification conflicts with the Constitution, a party MUST apply the Constitution. `[I.3 · seller, buyer, meter, venue, administrator · declared]`

**R-1.5** A party MUST NOT require a signature, a payment or permission as a condition of using this Specification. `[XII.1 · meter, venue, administrator · declared]`

**R-1.6** A party MUST NOT settle training, images, video, embeddings or simulation in Served Tokens. Those workloads await companion units. `[II.6 · seller, meter, venue · declared]`

---

## 2. The served token

*Implements Article II, Section 1.*

> One Served Token is one output token, delivered to the Buyer from a qualified Deployment, within the limits of its Service Class.

The count runs over each request's output tokens in order, from 1 to *n*. Here *n* is the larger of the number the Seller claims and the number of tokens that have a delivery time under the evidence in use (Section 9 defines the three sets of evidence). A record that cannot be used at all is dealt with first, in R-9.1, and its tokens have the outcome `RECORD_EXCLUDED`.

**R-2.1** The Meter MUST test every output token against D1, D2, D3 and D4 in that order, and MUST record the first test it fails as its outcome. A token that passes all four is a Served Token. `[II.1 · meter · computed]`

| Step | Test | Outcome when it fails |
| --- | --- | --- |
| D1 | The Deployment was qualified | `UNQUALIFIED_DEPLOYMENT` |
| D2 | The Deployment was above its Grade's floor | `BELOW_GRADE_FLOOR` |
| D3 | The token met the limits of its Service Class | `LATE_FIRST_TOKEN`, `SLOW_TOKEN` or `OUTSIDE_COMPLETION_WINDOW` |
| D4 | The token was delivered to the Buyer | `REASONING_BILLED_AS_SERVED` or `UNDELIVERED` |

**R-2.2** (D1) A Deployment MUST count as qualified at the moment a request arrived only if some entry of this Seller in the public registry lists its identifier with the label's Grade, floor version and `open_weights`, the moment lies in `[qualified_from, qualified_until)`, no suspension covers it (R-6.11), and neither a Material Change (R-6.4) nor a failed window (R-6.11) has ended the entry. `[II.1; IV.1; VII.6 · meter · computed]`

**R-2.3** (D2) Every token of a request that arrived inside a probe window whose verdict is `fail` (R-10.6) MUST fail D2. Windows are `[start, end)`. `[II.1; III.1 · meter · computed]`

**R-2.4** (D3) A token MUST meet every limit that Section 3 sets for its Service Class. A token with no delivery time cannot be tested here and passes to D4, unless R-3.2 fails the whole request. `[II.1; II.2 · meter · computed]`

**R-2.5** (D4) A token MUST have a delivery time under the evidence in use. Let *e* be the position of a token past the last delivered one. It fails as `REASONING_BILLED_AS_SERVED` when *e* is at most the request's committed Reasoning Token count, and as `UNDELIVERED` otherwise. `[II.1; II.3 · meter · computed]`

**R-2.6** A token that fails any test MUST NOT be billed and MUST NOT enter the Index. `[II.1; III.1 · seller, meter, administrator · computed]`

**R-2.7** A latency equal to its limit MUST count as within it. Declared clock uncertainty MUST NOT move a limit in either direction. `[II.2; VII.3 · meter · computed]`

Why exact limits: if uncertainty widened a limit, a Seller could loosen its own deadline by declaring a worse clock. R-3.8 caps the uncertainty instead.

**R-2.8** An output token MUST be counted as one token, in the model's own tokenizer, that the Deployment's model generated for this request and that contributes bytes to what the Buyer receives. A Seller MUST NOT insert tokens of its own. End-of-sequence and other control tokens that contribute none MUST NOT be counted. The Seller MUST state the number of output tokens in each arrival it sends, and the Buyer's client counts by adding those numbers. `[II.1; IV.1; VII.2 · seller, buyer, meter · declared]`

Text encoded again need not give the tokens that were generated, so the client does not count by encoding what it received. It can still check the stated total against the published tokenizer (R-5.6). A gap above 1% is ground for a dispute.

The Meter makes the same check on the text its own probes received. Where the tokens stated exceed the recount by more than 1% in a probe result whose window overlaps the period, it reports `TOKEN_COUNT_INFLATED`. That finding changes no charge, because both logs carry the stated number and nothing says which requests were inflated. The remedy is a dispute or an audit (R-9.19). Smaller inflation is not seen (Section 23, problem 8).

---

## 3. Service classes

*Implements Article II, Section 2 and Article VII, Section 3.*

Each class has a ceiling in Table A.2. A label may declare any limits at or below the ceiling. The label's limits are the ones that apply.

| Class | Limits | Ceiling in v1.0 (provisional) |
| --- | --- | --- |
| Interactive | Time to first token (TTFT); time per output token (TPOT) | TTFT 2 s plus 0.425 ms per input token; TPOT 200 ms |
| Asynchronous | Completion window | 2 h |
| Batch | Completion window | 24 h |

**R-3.1** A price label MUST declare one Service Class and every limit of that class, each no looser than the class ceiling. The interactive limit MUST grow with input length, so `ttft_per_input_token_ns` is at least 1. `[II.2; IV.1; VII.3 · seller, venue · computed]`

Let *A* be the time the complete request reached the Seller's edge, *T(i)* the time output token *i* left that edge, and *L* the declared input length in tokens.

**R-3.2** For the interactive class, TTFT is `T(1) - A` and its limit is `ttft_base_ns + ttft_per_input_token_ns × L`. When TTFT exceeds the limit, every token of the request MUST fail as `LATE_FIRST_TOKEN`. `[II.2; VII.3 · meter · computed]`

Why every token: the first token marks when the response began. If only the first token failed, an answer that began an hour late would cost the Seller one token.

An answer sent all at once has one delivery time, so only its first-token limit can fail it. A Buyer that wants steady delivery states it in the contract.

A known effect: a model that reasons before it answers, and does not stream the trace, spends this limit on tokens the Buyer never sees. Streaming the trace meets the limit, and then its tokens are output tokens. A Seller of long hidden reasoning can use the asynchronous class. An allowance per committed Reasoning Token was considered and left for comment ([DECISIONS](docs/DECISIONS.md), D16).

**R-3.3** For the interactive class, output token *i*, for *i* of 2 or more, MUST satisfy `T(i) - T(1) ≤ (i - 1) × tpot_ns`, and otherwise fails as `SLOW_TOKEN`. `[II.2 · meter · computed]`

Why a schedule and not a gap: this gives each token its own due time. Servers that send tokens in groups, such as those using speculative decoding, are late only when the tokens in the group are late. A test on each gap would charge them for the shape of their delivery and would favor some architectures (Article VI, Section 5).

The first token starts the schedule, and that has two effects. While the first-token limit is not at risk, a pause after an early first token costs more than the same pause before it, so a server can gain by holding the first token back. Where the limit would be missed, one early token saves the rest: of 1,000 tokens that start after 10 s, at the class ceilings, none is served, and with one token sent at 100 ms 947 of 1,001 are, if the rest follow one every 20 ms. R-2.8 bars a token inserted for that purpose. The Meter looks for one in the answers to its own probes, and a Buyer can see it in its own. A first token that the model did generate counts, however long the pause that follows ([DECISIONS](docs/DECISIONS.md), D2).

**R-3.4** The aggregate TPOT of a request is `(T(n) - T(1)) / (n - 1)`. A Meter MUST use it only to report latency margins (R-11.7), and MUST NOT use it in place of R-3.3. `[II.2; II.10 · meter · computed]`

The aggregate is MLPerf's definition of TPOT. A request meets it exactly when its last token meets R-3.3.

**R-3.5** For the batch and asynchronous classes, output token *i* MUST satisfy `T(i) - A ≤ window_ns`, and otherwise fails as `OUTSIDE_COMPLETION_WINDOW`. `[II.2 · meter · computed]`

Article VII, Section 3 says latency scales with prompt length. The time to first token does (R-3.2). A completion window of hours does not, because reading the longest prompt takes seconds to minutes of it. A label may still declare different windows for different offers.

**R-3.6** Every timestamp MUST be a real date and time in RFC 3339 form, in UTC with the suffix `Z` and exactly nine fractional digits. Second 60 is not valid. `[VII.3 · seller, buyer, meter, administrator · schema]`

The year runs from 0001 to 9999. A time in the year 0000 cannot be read.

**R-3.7** The Seller MUST take `received_at` and every delivery time at its network edge: the first point that holds the complete request, and the last point it controls before the token enters the public network. `[VII.3 · seller · declared]`

**R-3.8** Every record, request authorization and countersignature MUST declare its clock source and uncertainty. One whose uncertainty exceeds the limit in Table A.2 MUST NOT be used in settlement, and a record falls with its authorization. `[VII.3 · seller, buyer, meter · computed]`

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

`salt(i)` is 16 random bytes. `fingerprint(i)` is the token's embedding under the public model named in `embedding_model`, as little-endian IEEE 754 binary32 values in order. A record with no Reasoning Tokens carries `null`, so the count is at least 1. The construction follows CoIn (Sun et al., arXiv 2505.13778), which commits to embeddings so that an auditor can check a count. An embedding can often be turned back into its token, so a fingerprint is treated as content: R-4.6 and R-19.3 apply to every opened leaf. The count is hashed into the root, so one root cannot stand for two counts.

**R-4.4** The Seller MUST keep the salts and fingerprints for 90 days after the period settles, or until any dispute over it ends, if later. `[II.3; VII.5 · seller · declared]`

**R-4.5** On audit, the Meter MUST choose 32 leaves at random, or all if there are fewer, and check each against the signed root and count, and that each fingerprint equals a row of the named model's embedding table, bit for bit. It reports each audited request under `reasoning_audits` in its probe result. If any opening fails, the request's Reasoning Tokens MUST NOT be billed, and the Meter reports `REASONING_AUDIT_FAILED`. Other requests keep their charge: a failed audit is evidence about them, and the remedy is a wider audit (R-9.19). `[II.3 · seller, meter · computed]`

**R-4.6** The Meter MUST open commitments only on its own probes, or on live requests with the Buyer's written consent or inside an attested enclave. `[III.6 · meter · declared]`

The audit proves how many leaves were committed and that the sampled ones are tokens. It does not prove that the model generated them, or that they were useful. CoIn adds a learned check for that. v1.0 does not make the learned check normative (Section 23, problem 2).

---

## 5. Cached input and input weights

*Implements Article II, Section 4 and Article VI, Section 3.*

| Band | Input tokens in the request | Input weight | Cached input weight |
| --- | --- | --- | --- |
| C1 | up to 200,000 | 0.17 | 0.017 |
| C2 | above 200,000 | 0.34 | 0.034 |

**R-5.1** Every token record MUST state how many of the request's input tokens were served from cache. `[II.4; IV.1 · seller · schema]`

**R-5.2** Input MUST convert to Served Token equivalents as `(input - cached) × input weight + cached × cached weight`. The request's total input length, cached tokens included, sets one band for the whole request. `[II.4; VI.3 · seller, meter · computed]`

**R-5.3** A label, Seller or venue MUST NOT use any weight other than the published one. `[VI.3 · seller, meter, venue, administrator · computed]`

**R-5.4** The charge for a request's input and Reasoning Tokens MUST be scaled by the request's served share: Served Tokens divided by output tokens produced, and never above 1. The tokens *produced* are the tokens claimed, unless probes show that the Seller logs too few. A request with no Served Token carries no charge. When `finished` is `error`, the served share is zero, and only the Served Tokens are owed. `[III.1 · seller, meter · computed]`

Why: Article III, Section 1 bars billing for tokens that did not reach the Buyer within the limits. Input has value to the Buyer only through the output it led to.

`finished` is `stop` when the model ended its answer, `length` when a limit the Buyer set or the label states was reached, `cancelled` when the Buyer stopped the request, and `error` for anything else. An answer that breaks off has to be asked again, so its input is not charged twice. A Seller that writes another value for a broken answer makes a false record, which is ground for a dispute.

*When the Seller logs too few.* A Seller could leave late tokens out of its log, so that the rest look like the whole answer. When the Buyer countersigned more tokens than the record claims, the Meter reports `TOKENS_NOT_LOGGED`. The *unlogged rate* of a request is the largest, among the Deployment's sound probe windows (Section 9) that hold its arrival, of (tokens received - tokens logged) / tokens logged, or 1 if none was logged and some were received. It is zero where the difference is within the acceptance tolerance. The tokens produced are then the tokens the Buyer countersigned, up to the claim times (1 + twice the unlogged rate), and never below the claim.

**R-5.5** When a probe finding names a request of this contract, the Meter MUST use its cached input, and report `CACHE_MISREPORTED` if the record differs. Of two findings on one request, the larger holds. For other requests whose countersignature expects more cached input than the record states, the Meter MUST credit the Buyer's figure (`CACHE_CORRECTED`) up to the limit below, and report the rest as `CACHE_DISPUTED`, which changes no charge. A figure above the request's input is cut to it before it is applied to the request. `[II.4; VII.2; VII.5 · meter · computed]`

*The limit.* A probe may run under any contract on the Deployment, so a finding names its contract and request, the true cached input, and what the Seller's record stated. Take every finding in the Deployment's probe results whose window overlaps the period, whatever its contract, and where two name one request keep the one with the larger true figure, then the larger stated one. The *understated share* is the sum of what records left out, divided by the sum of the true figures. A record that overstates leaves out zero. The limit is that share times two, and never above 1, times the cached input the Buyer expected on all the disputed requests. Each dispute asks for the expected figure less the recorded one. The Meter takes disputes smallest first, ties by `request_id`, and credits each while the running sum stays at or below the limit. It stops at the first that would pass it.

Why a limit: one probe that catches one false record is not proof of every claim a Buyer cares to make. What the Buyer can win is tied to how often the probes caught the Seller.

*A gain this leaves open.* A Buyer that sends a long prompt and cancels before the first token pays nothing, and may find the prompt cached on its next request. Article III, Section 1 forces the zero. A Seller can decline to cache the input of a request that served no token.

**R-5.6** The Seller MUST publish the tokenizer, or a free way to count with it, and MUST refuse a request whose signed input length differs from its own count, or whose record could not be used for any other reason in R-9.1 or R-8.12. A record that differs from the signed request in request ID, contract, Deployment, Service Class or input length, or whose request was signed under another price label, MUST NOT be used in settlement. `[III.4; V.5; VII.3 · seller, meter · computed]`

---

## 6. Deployments, grades and floors

*Implements Article VI, Sections 1 and 2, and Article IV, Section 1.*

### 6.1 Deployments

**R-6.1** A Deployment MUST be identified by `dep:` followed by the SHA-256 of the canonical JSON (R-8.1) of exactly six fields: `model`, `version`, `precision`, `tokenizer`, `serving_system` and `silicon_class`. `[I.1; II.9 · seller, meter · computed]`

**R-6.2** A Deployment whose identifier differs from a qualified one MUST qualify before any of its tokens are sold as Served Tokens. `[IV.1 · seller, meter · computed]`

**R-6.3** The Seller MUST treat as a Material Change any change to the six fields, the weights, cache precision, a draft model, the chat template, the output parser, sampling defaults or the context limit. Any other change MUST also be so treated unless a Meter's test, before and after, on at least 1,000 items per suite, shows that no suite score moved by 1% or more and neither 99th percentile latency by 5% or more, relative and in either direction. `[I.1; IV.1 · seller · computed]`

The Constitution's test is whether a change *could* move a measurement. The listed changes can, so the Seller does not get to judge them afterward.

The 1% test is hard to pass. At 1,000 items the score of an unchanged model moves by more than that in most pairs of runs, so a Seller that wants to clear a small change needs many more items. The doubt falls on the side of requalifying.

**R-6.4** A Material Change notice MUST be issued before the change takes effect, and the changed Deployment MUST requalify. Each registry entry for the Deployment named as `from_deployment_id` that began before `effective_at` MUST end at that moment. The Meter MUST set its published `qualified_until` to that moment, or to the moment the registry received the notice if that is later. `[IV.1 · seller, meter · computed]`

A notice issued at or after `effective_at` breaks this rule and still ends the entry. The Meter reports it as `MATERIAL_CHANGE_LATE`. A settlement ends the entry at `effective_at` whatever the registry shows, so tokens served since then do not count. The registry shows when it got the notice, because R-10.7 reads it, and a Seller that set a date back could otherwise undo a failed window.

This matters most for a change that leaves the six fields alone, such as a new chat template. The identifier then stays the same, and only the notice shows that the old test no longer describes what is served.

Notices stand in a log of their own, `notices.jsonl`. The Meter uses a notice when it is signed by this Seller, its `type`, `seller_id`, `from_deployment_id` and `issued_at` can be read, and it was issued no later than `settled_at`. It does not matter whether the rest is complete, or which version of this Specification it follows. Any other notice is ignored and reported. The Seller writes these notices, so a fault in one must not stop a refund. Nor may it save a Deployment: where `effective_at` is missing or cannot be read, the change took effect at `issued_at`.

A Seller that announces a change only after `settled_at` keeps what that period paid, because a late notice does not reopen it (R-9.22). The remedy is a dispute, in which the late notice is the Seller's own admission.

**R-6.5** Every label MUST state the model, its version, precision, tokenizer, serving system and class of silicon. `[III.2; IV.1 · seller · schema]`

### 6.2 Grades

A Grade is a set of thresholds on a public suite. Floor version 2027.1, published January 5, 2027, is the only one this version defines. It uses three tests: MMLU-Pro (knowledge), GPQA Diamond (reasoning) and IFEval (instruction following).

| Grade | MMLU-Pro | GPQA Diamond | IFEval |
| --- | --- | --- | --- |
| G1 | 45% | 28% | 71% |
| G2 | 63% | 45% | 79% |
| G3 | 80% | 75% | 79% |

In the open, each suite is asked and scored in one way. This manifest is part of the floor version. R-6.12 says where it applies, and why not to probes:

| | MMLU-Pro | GPQA Diamond | IFEval |
| --- | --- | --- | --- |
| **Public items** | `TIGER-Lab/MMLU-Pro` on Hugging Face, revision `b189ec7`, split `test` | `gpqa_diamond.csv` in `dataset.zip`, `github.com/idavidrein/gpqa` at commit `56686c0`. SHA-256 of the zip: `461ae7329f15a3e35f8184d2dac24b990f34fdf12f366ca4062d8e6638cd08dc` | `input_data.jsonl`, in `instruction_following_eval/data` of `github.com/google-research/google-research` at commit `c44fd35`, without the items with `key` 1122 and 1129. SHA-256: `67ffeee0fcb87c317c5b08a2de85557b4a7e96ada6178aa645b4954fe4b53d49` |
| **Examples shown** | The five of split `validation` with the item's `category`, in file order | None | None |
| **Prompt** | The template below | The template below | The item's `prompt`, unchanged |
| **Order of choices** | As in the file | By the SHA-256 of each choice's text, as in the file, in UTF-8 | |
| **Passed when** | The letter given is the right one | The letter given is the right one | Every instruction in the item is followed: prompt-level strict |

*The template* is the text below, with single line feeds and nothing after the last full stop. A GPQA prompt opens with `The question has one right choice.` and shows no examples. A choice that reads `N/A` is dropped and the rest are lettered from A. At least two must be left, and at most ten, or four on GPQA. `{worked}` is the example's `cot_content` without its opening `A: Let's think step by step.` and without outer spaces, tabs, line feeds and carriage returns. Questions and choices are printed as in the file, outer white space included. Where a choice is dropped, the right answer is the choice at the item's `answer_index` before that.

```
Each question about {category} has one right choice. Reason step by step. Then end with: the answer is (X), where X is the letter of your choice.

Question:
{example question}
Options:
A. {choice}
B. {choice}
Answer: Let's think step by step. {worked}

Question:
{question}
Options:
A. {choice}
B. {choice}
Answer: Let's think step by step.
```

*The letter given* is the last match of `(?:[Aa]nswer is|ANSWER IS):?[ *_]*\(([A-Ja-j])\)`, as a capital. With no match it is the last match of `(?:[Aa]nswer is|ANSWER IS):?[ *_]*([A-J])(?![A-Za-z0-9'’])`. With neither, or a letter past D on GPQA, the item is not passed.

*The IFEval check* is `test_instruction_following_strict` in `evaluation_lib.py` at the same commit (SHA-256 `35decc06000718487f44d7deafa6d3f48a8ec0886281edf40162c0265b7d248c`), which calls `instructions.py` (`60e086f5342a03ce8e18b64bbcccf86308f523c08aa826707a562150a52f3edf`). It runs with `langdetect` 1.0.9 and `DetectorFactory.seed = 0`, set again before each item, and with `nltk` 3.8.1 and its `punkt` data (SHA-256 of `punkt.zip`: `51c3078994aeaf650bfc8e028be4fb42b4a0d177d41c012b6a983979653660ec`). Without the seed, that detector can judge one answer two ways. The two items left out ask for a character that is not a letter, and the checker puts a random letter in its place.

*What is scored* is the final answer. A reasoning trace the Seller sends apart from the answer is left out, and so is text up to the last end-of-reasoning marker of the model's chat template. Output with no such mark is scored whole.

For all three suites: one answer per item, as one user message in the model's own chat template with no system message, and at most 32,768 output tokens, reasoning included.

**R-6.6** A Deployment qualifies for a Grade only if, on at least 1,000 distinct items per suite, every score meets the Grade's threshold and no suite fails the score test of R-10.6. The probe rate and R-10.4 do not apply, because qualification is not hidden from the Seller. The Meter MUST run both the qualification and the reference run, and MUST NOT register a Deployment that does not qualify. `[III.3; IV.1; VI.1 · meter · computed]`

The reference run uses the same weights at the precision the maker released, with the sampling settings the offer uses by default, on the same items, asked and scored in the same way. The probes use the same two, so sampling alone cannot look like damage. It is made four times, and the score is the mean (R-10.6).

Weights are *open* when anyone can obtain them. The Meter states in the registry entry whether they are, and an entry does not qualify a label that says otherwise.

A Meter cannot run closed weights itself, so they have no reference score. Only the Grade's threshold applies to them. A strong closed model can therefore be cut back to its threshold unseen.

The public suites have fewer than 1,000 items each in some cases, so the sealed pool (R-10.3) extends them.

**R-6.7** Served Tokens MUST NOT be netted, averaged or ranked across Grades. `[VI.1 · meter, venue, administrator · computed]`

**R-6.8** A floor version MUST NOT be used for a new qualification, or named on a new price label, more than 12 months after it was published. To requalify a Deployment for a contract whose label already names the version, it MAY be used until the contract expires. `[VI.2 · meter, administrator · computed]`

**R-6.9** A contract MUST keep the floor version its label names until the contract expires. A registry entry under another floor version does not qualify the Deployment for that contract. `[VI.2; VII.7 · seller, meter · computed]`

**R-6.10** A Seller MUST give 90 days' notice before it withdraws a model or Grade a Buyer uses, with a migration path at an equal or lower effective price per Served Token. `[III.9 · seller · declared]`

**R-6.11** A `fail` verdict MUST suspend the Seller from that Grade, for every Deployment it offers in it. Every suspension MUST be published in the registry with its dates and reason, and MUST cover all the Seller's Deployments in that Grade, whichever entry it stands on, for the time in the table below. Tokens served while suspended fail D1. `[VII.6 · meter · computed]`

| Reason | Starts (`from`) | Ends | Lifted earlier by requalifying? |
| --- | --- | --- | --- |
| Failed audit | At the end of the failed window | At `to`; a null `to` means it still runs | Yes, for a Deployment with a new registry entry whose `qualified_from` is later than the window's `end`, or than `from` if published |
| Gaming (R-10.10) | When the finding became final | Exactly 12 months after `from`, whatever `to` says: the same date and time of day, or the last day of the month where that date does not exist | No |
| Bond not restored (R-9.14) | 30 days after the bond was drawn | At `to`; a null `to` means it still runs | No |

Article VII, Section 6 suspends "a Seller", and not one Deployment. Tokens inside the failed window fail D2 only for the Deployment that was tested.

**R-6.12** A Meter MUST ask and score every qualification, and the reference run beside it, by the manifest of Section 6.2. A probe MUST NOT carry the manifest's wording. For each probe item the sealed file (R-10.2) MUST hold the exact message sent, the right answer, the pattern or check that reads it, the output limit and the send time. The reference runs MUST be asked the same message and scored the same way. The Meter MUST keep every answer, the Deployment's and the reference runs', and give them with the sealed file to the panel in a dispute at once (Article VII, Section 5), and to everyone when the items retire (R-10.3). An item used in a qualification MUST NOT be used in a probe. `[IV.1; V.5; VI.1 · meter · computed and declared]`

Qualification is open, so its wording can be public, and it must be, so that two Meters agree. A probe is hidden, and one fixed sentence in every probe would mark it. So its wording is sealed first and published afterwards. Anyone can then score the answers again and get the same numbers. Until the items retire, which can take up to 12 months, only a dispute opens the file. The same holds for the sealed items that fill up a qualification.

**R-6.13** Before a qualification the Meter MUST publish the number of items on each suite and the SHA-256 of their list, drawn with a cryptographically secure random generator, in equal numbers per `category` on MMLU-Pro, give or take one. The list is a JSON array of item identifiers in canonical form. A suite with fewer than 1,000 public items MUST be asked in full first, and sealed items fill the rest. It MUST publish the result of every attempt, and MUST NOT stop one early. After a failed window the run MUST start after that window ended. The `qualified_from` of an entry MUST NOT be earlier than the publication of the result behind it. The settlement terms do not carry that date, so the public registry is where to check it. `[V.6; VI.1; VII.6 · meter · declared]`

Without this, a Deployment one point short of a threshold could try until chance let it in: about one try in four succeeds.

**R-6.14** While a Seller is suspended for gaming or for an unrestored bond, its Affiliates MUST NOT register a Deployment in that Grade, and the Meter MUST NOT register one for them. `[IV.2; VII.6 · seller, meter · declared]`

**R-6.15** The Buyer that asks for a qualification, its reference run or a Reference Rating MUST bear the cost, or several Buyers in shares, until the charter body is seated. From then on the charter body MUST pay for the first one of a Deployment in each floor version out of its dues, and MUST choose the Meter by lot among those certified for it. A Seller or its Affiliate MUST NOT pay, repay or choose. The fee MUST be agreed before the run and MUST NOT depend on the result. `[V.1; XIII.1; XIII.3 · seller, buyer, meter, administrator · declared]`

The result is public, so one test serves every later Buyer ([DECISIONS](docs/DECISIONS.md), D37).

The registry and the code know a Seller by its identifier. Whether two identifiers belong to one owner is a fact that no record shows.

---

## 7. Reference tokenizer and language bands

*Implements Article VI, Section 4.*

Contracts for one model count that model's own tokens. Figures that span models need one ruler. The reference tokenizer **SVT-RT1** is a rule rather than a vocabulary, so it favors no model maker and anyone can apply it from this page:

```
reference_tokens(text, band) = UTF-8 bytes of the NFC-normalized text / divisor(band)
```

The divisor of a band is 4 bytes times the median length of the band's languages relative to English, measured on the same document: the Universal Declaration of Human Rights. The divisor used in every computation is the value printed in Table A.3, which has two decimals. This removes the difference between bands. It does not remove the spread inside a band, which Table A.3 reports: from -17% to +40% at the extremes. Article VI, Section 4 asks that no language gain or lose, so bands should narrow as measured text allows.

**R-7.1** A figure or Index that spans models MUST count output in SVT-RT1 reference tokens. `[VI.4 · meter, administrator · computed]`

**R-7.2** The count MUST use the divisor of the text's language band. `[VI.4 · meter, administrator · computed]`

**R-7.3** A Meter MUST convert live counts with a factor measured for each tokenizer and band on the corpus named in Table A.2: total reference tokens divided by total raw tokens. It MUST NOT read a Buyer's output to do so. The band is the one the Buyer's client states in its signed request. Requests without one stay out of figures that span models. `[III.6; VI.4 · meter · computed]`

---

## 8. Records

*Implements Articles III, IV and XI.*

### 8.1 Form and signature

**R-8.1** When a document is hashed or signed, it MUST be in the canonical form of RFC 8785 (JCS). Integers above 2^53 - 1 and all money amounts MUST be strings. An amount has six decimals and no needless leading zero. A number with no fractional part is an integer however it is written: `10`, `10.0` and `1e1` are one value. That holds up to 2^53 - 1. A larger number written with a point or an exponent is a binary64 number and is printed as RFC 8785 says, and one written without either has no canonical form. Neither has a value with arrays and objects more than 64 levels deep, the outermost included. `[V.5 · seller, buyer, meter, administrator · computed]`

**R-8.2** A signature MUST be Ed25519 over the canonical bytes of the document without its `signature` member. It names its key as `ed25519:` followed by the SHA-256 of the raw public key. Signature values and public keys are unpadded base64url (RFC 4648, Section 5) with unused bits zero. Any other spelling is invalid. Verification uses the equation without the cofactor, `[S]B = R + [k]A` (RFC 8032, Section 5.1.7), and requires *S* below the group order. A public key that is not the canonical encoding of a point of prime order is refused. `[IV.1; XI.1 · seller, buyer, meter, administrator · computed]`

The digest of a signed document is taken over the whole document, its `signature` included. Only the digest of a report in `vectors/` is taken before signing (Appendix C.3).

`type` and `issued_at` are inside the signed bytes, so a signature on one kind of document is not valid on another. RFC 8032 permits two verification equations. They agree on every key made the ordinary way, and a key built to make them differ could sign a request that the Seller accepts and the Meter does not.

### 8.2 The documents

| Document | Signed by | Schema |
| --- | --- | --- |
| Token record | Seller | `token-record` |
| Request authorization | Buyer client | inside `token-record` |
| Countersignature | Buyer client | `countersignature` |
| Price label | Seller | `price-label` |
| Material Change notice | Seller | `material-change` |
| Incident report | Seller, Meter or Administrator | `incident` |
| Probe result, reconciliation report, Reference Rating | Meter | `probe-result`, `reconciliation-report`, `reference-rating` |
| Figure declaration, task results | Seller, Buyer or Meter of the contract | `figure-declaration`, `task-results` |
| Conformance statement | The party that makes it | `conformance-statement` |
| Index print | Reckon Research, for a reference print. The schema changes when an Administrator is appointed | `index-print` |
| Key list, settlement terms | No signature | `key-list`, `settlement-terms` |
| Cost-of-useful-work figure | No signature. It can be computed again from its inputs | `cost-of-useful-work-figure` |

The key list and the terms carry no signature of their own. The Meter that signs a report vouches for both, because the report holds their digests. Either party can check them against the published key list, the registry and the contract.

**R-8.3** The Seller MUST sign one token record for every request it serves. It states the arrival time, the time each token left, cache status and any Reasoning Token commitment. A request the Buyer countersigned and the Seller did not record MUST be reported as `SELLER_RECORD_MISSING` and MUST NOT be billed. `[IV.1; VII.2 · seller, meter · computed]`

**R-8.4** A record MUST NOT hold a prompt, an output, or a hash of either. `[III.6 · seller, buyer, meter · schema]`

A hash of a short output can be reversed by trying likely outputs, so a hash is treated as content.

**R-8.5** The Buyer's client MUST sign each request before sending it, with the digest of the price label it accepts, after checking that R-9.23 does not refuse that label, and MUST countersign what it received: the digest of the Seller's record, and the time and number of tokens in each arrival. `[III.5; VII.2 · buyer · computed]`

The signed request protects the Buyer: a request it did not sign is excluded (R-9.1). It also protects the Seller: a Buyer that withholds its countersignature still owes for the request it signed (R-9.8).

The request is signed just before it is sent, so its time also bounds the arrival time a Seller may record. Let the slack be the transit allowance (1 s) plus both clocks' declared uncertainties. An arrival earlier than the signature less the slack, or later than the signature plus the slack plus 0.01 ms per declared input token, is not used (R-9.1). The last term leaves time to upload a long prompt. A Seller refuses a request outside these bounds when it arrives. `tag` is the Buyer's own group name for its figures (R-11.3).

`record_digest` is null when the Seller has not sent its record. A countersignature whose `record_digest` is set and is not the digest of the Seller's logged record is reported as `RECORD_DIGEST_MISMATCH`. Its receipts still count as evidence. It means that one party's copy of the record is not the other's. If the Seller signed both, that is an incident affecting record integrity (R-20.4).

**R-8.6** The Seller and the Meter MUST give the Buyer every countersigned record in this format, at no charge, for use with any other Seller, Meter or venue. `[III.5 · seller, meter · declared]`

**R-8.7** A Seller MUST issue a signed price label before any contract is formed, with every field of the `price-label` schema. A contract's first period begins no earlier than the contract. Terms whose label was issued after their period began are refused. One label prices a period, so a new label starts a new one. `[III.10; IV.1 · seller · computed]`

Every request the Buyer signs names the label by its digest. A Seller that puts a dearer label in the terms finds every record excluded (R-5.6).

**R-8.8** The price MUST be stated per million Served Tokens in one named currency, with the reservation fee stated apart from it, for a stated period and a stated capacity. `[III.4; III.10; VII.1 · seller, venue · schema]`

Contracts may settle in any currency (Article XVI, Section 4). Only the Index is in US dollars.

**R-8.9** A label MUST repeat its terms in plain language, as text that assistive technology can read. `[III.10 · seller · schema]`

**R-8.10** A Material Change notice MUST name the old and new Deployment, what changed, and when it takes effect. `[IV.1 · seller · schema]`

**R-8.11** An incident report MUST name what it affects, when it was discovered, the Deployments, keys and window involved, and the remedy. `[IV.1; XI.2 · seller, meter, administrator · schema]`

**R-8.12** A request ID MUST be unique within a contract. Exact copies of a document count once. Two different documents of one kind and contract with one request ID MUST both be treated as void, even when they fall in different periods. `[IV.1; V.5 · seller, buyer, meter · computed]`

### 8.3 Exit and equal treatment

**R-8.13** A Seller MUST NOT bind a Buyer to more than two months' notice, charge for exporting records or data, or penalize it for leaving beyond the reservation fee and committed volume it accepted. It MUST support the Buyer's transition for 30 days and then hold its data for retrieval for 30 days. `[III.8 · seller · declared]`

**R-8.14** A Seller MUST NOT degrade a Buyer's Grade, routing or service because the Buyer used a right under the Constitution. `[III.12 · seller · declared]`

---

## 9. Reconciliation and settlement

*Implements Articles VII and X, Section 3.*

**In short.** The rest of this section makes each line exact.

| Step | What happens | Rules |
| --- | --- | --- |
| 1. Admit | A record counts only if the Seller signed it, the Buyer signed the request behind it, and its contents agree. The rest is owed nothing | R-9.1, R-9.2 |
| 2. Count three times | By the Seller's log, by the Buyer's receipts, and by the Meter's reconstruction from both and the probes | R-9.3 to R-9.5, R-9.8, R-9.9 |
| 3. Compare | The Seller's and Buyer's counts agree within 0.1%: the Seller's count stands | R-9.6, R-9.7 |
| 4. Reconstruct | They do not: the Meter's count stands, and whoever was further from it pays for the work | R-9.8 to R-9.10 |
| 5. Settle | The Buyer owes for the tokens that count, with input in proportion. The excess is refunded, from the bond if need be | R-9.11, R-9.12 |
| 6. Settle again | Only if a record or countersignature came late | R-9.22 |

The inputs are the settlement terms, the key list, the Seller's log, the Buyer's log, the probe log and the notice log. The output is a reconciliation report. Equal inputs give an equal report, whatever the order of the lines in each log.

**Step 1. Admit records.**

**R-9.1** The Meter MUST exclude a Seller record for which any line of the list below holds. Nothing is owed on an excluded record, and any charge on it is refunded in full. A line that names no request is not a record and is left out. `[III.1; III.7; VII.2 · meter · computed]`

- It fails its schema, its signature or R-3.8.
- It names another class or Deployment than the label.
- It differs from the signed request (R-5.6), or has no request signed by the Buyer.
- It arrived too far from the time the request was signed (R-8.5).
- It reports more cached input than input.
- It claims fewer output tokens than it logged as delivered.
- Its times run backwards, a delivery before the arrival included.
- Its `issued_at` is before its arrival or its last delivery, or after `settled_at`.
- It follows another version of this Specification than the label, or holds a signed request that does.
- It shares its request ID with a different record (R-8.12).

**R-9.2** The Meter MUST decide in this order what belongs to the settlement: drop lines that are no document, leave out lines of another contract, judge conflicts over everything that remains in the two logs, and then keep what belongs to the period. `[V.5; VII.2 · meter · computed]`

In every log, a line is no document if it is not a JSON object, repeats a key (R-1.3), or has no canonical form. Exact copies count once. Periods are `[start, end)`. These lines decide the cases that are left:

- A line of the Seller's log that names this contract, and no request or no time by which to place it, is reported once as `LINE_UNPLACED`. It claims nothing. If the Seller invoiced for it, the terms state the amount charged (R-9.11), and the money comes back that way.
- A line that is not of this contract, or whose `request_id` is not a string or is empty, is left out.
- A record belongs to the period that holds its `received_at`. One with no readable `received_at` belongs to the period that holds its `issued_at`. One with neither belongs to no period and is reported as `LINE_UNPLACED`. If it names a request, it still conflicts with another record of that request (R-9.1), and a countersignature for that request is not reported as `SELLER_RECORD_MISSING`.
- A countersignature goes with the record of the same request ID. With no such record among this contract's lines in the Seller's log, it belongs to the period that holds its `issued_at`, and to this one if that cannot be read. Conflicting ones belong here if any of them does.

An invalid countersignature is treated as absent, and so are two that conflict. A request is *usable* when its record is not excluded.

**Step 2. Count three times.** Each count applies Section 2 to the same requests with different evidence of delivery.

**R-9.3** The Meter MUST take the six quantities below from the probes as they are defined here. `[V.5; VII.2 · meter · computed]`

Here "windows" are the Deployment's probe windows that hold the request's arrival.

1. **Sound window.** It meets the probe rate (R-10.1), its probe set passed R-10.4 and R-10.16, and its probes logged or received at least one token. Probes that are too few, or that a Seller could pick out, say nothing about other traffic.
2. **Path time.** The median round trip to the Seller's edge, measured by the Meter in the window.
3. **`timing_bias_ns`** of a window. For each probe that received a token: the time from sending the last byte of the request to the arrival of the first token, both at the Meter's client, less the path time, less the Seller's recorded `T(1) - A`. Then the median over the probes.
4. **`stream_bias_ns`** of a window. For each probe with two or more tokens: for every token after the first, its arrival less the first token's arrival, less the Seller's recorded `T(i) - T(1)`. Keep the largest for the probe. Then the median over those probes, or zero if there are none.
5. **First-token bias** of a request. The largest `timing_bias_ns` among its sound windows, or zero if that is at most 1 ms.
6. **Later-token bias** of a request. The first-token bias plus the largest `stream_bias_ns` among its sound windows. A `stream_bias_ns` of at most 100 ms counts as zero.

A median of an even number of values is the mean of the middle two. Both window figures are rounded down to a nanosecond, and are zero if negative. Below, "its bias" is the first-token bias for token 1 and the later-token bias for every other token.

What these miss: a Seller that backdates fewer than half its requests. What they overstate: after a stall, the later-token bias falls on every later token alike, which is the cost of a false log.

**R-9.4** The **Seller's count** MUST use the Seller's delivery times, up to the number of tokens the Seller claims. `[VII.2 · meter · computed]`

**R-9.5** The **Buyer's count** MUST cover only tokens the Buyer countersigned. Token *i*'s delivery time is the later of two moments: the Seller's time for it plus its bias, and the Buyer's arrival time less an allowance. The allowance is the transit allowance (1 s) plus both clocks' declared uncertainties. A token the Seller did not log takes the Buyer's arrival time. `[VII.2 · meter · computed]`

The bias is in this count, and not only in the reconstruction, so that backdating too small for the Buyer to notice still breaks the agreement of the two counts.

**Step 3. Compare.**

**R-9.6** The two counts agree when their difference is at most 0.1% of the larger. The test MUST be the same for excess and for deficiency. When they agree, the Seller's count MUST govern. `[VII.2; X.3 · meter · computed]`

Article VII, Section 2 makes the tolerance the test of whether a shortfall is established. A shortfall inside it is therefore not refunded, although Article III, Section 7 refunds every one that is established. Each token that fails on the Seller's own record is refunded whatever the tolerance. This reading is open for comment ([DECISIONS](docs/DECISIONS.md), D9).

The counts are totals, so tokens beyond the log on one request can offset tokens missing on another. The Meter reports the first kind as `TOKENS_NOT_LOGGED`.

**R-9.7** When they do not agree, the Meter's reconstruction MUST govern. `[VII.2 · meter · computed]`

**Step 4. Reconstruct.** The two logs are the interested parties' own. The probes are the only evidence that neither side wrote. A Seller cannot tell a probe from a Buyer's request, so what befell the probes is evidence of what befell the Buyer.

Two terms. The *standing log* of a request is the Seller's times up to its claim, each plus its bias, followed by any further tokens the Buyer countersigned, at the times of R-9.5. The *loss rate* of a request is the largest, among the Deployment's sound probe windows that hold its arrival, of (tokens logged - tokens received) / tokens logged. A window where tokens received are not below tokens logged, or are within the acceptance tolerance of them, has a rate of zero.

**R-9.8** The reconstruction MUST set each request's delivery times from the first line that applies: `[VII.2 · meter · computed]`

1. Countersigned, and no sound probe window holds the request: the times of R-9.5.
2. Countersigned, and its receipt is credited (R-9.9): the times of R-9.5.
3. Otherwise: the standing log.

**R-9.9** The Meter MUST credit receipts under line 2 smallest ask first, ties by `request_id`, each while the running sum of the asks stays at or below the limit, and MUST stop at the first that would pass it. `[VII.2; VII.5 · meter · computed]`

Take the countersigned requests whose loss rate is above zero. Each receipt asks for the Served Tokens under the standing log less those under R-9.5, or zero if that is negative. The limit is the sum, over the same requests, of the Served Tokens under the standing log times twice the loss rate, where twice the rate never counts above 1.

Why a limit: without one, a probe window that lost 1% would let a Buyer sign an empty receipt for everything. With it, false receipts can win at most twice what the probes show was lost, and nothing when the probes lost nothing. Small asks go first because real loss tends to be spread thin.

When the Buyer's count and the reconstruction differ on a countersigned request, the Meter reports `RECEIPT_CONTRADICTS_RECORD`. The Buyer may still dispute it (Article VII, Section 5) or call an audit (Article III, Section 13). When some request lies outside every sound probe window, the Meter reports `NO_PROBE_EVIDENCE`. Without probes the Seller has not shown delivery, which is why line 1 then follows the Buyer. This leaves the Seller exposed: where no sound window holds the traffic, a Buyer can sign empty receipts and owe nothing. A Seller that offers A0 takes that risk. It ends once sound windows hold the traffic, and R-10.1 tells the Meter how to keep them sound.

The limits of this rule: a loss that strikes one Buyer and no probe is not borne out. A receipt is credited whole or not at all, so one that asks for more than the limit leaves gets nothing. Section 23, problem 8, lists both.

*An example.* Three requests of 100 tokens each, all countersigned. Probes logged 100,000 tokens and received 98,000, so the loss rate is 2%. The receipts are short by 1, 4 and 100 tokens.

| | Request c | Request b | Request a | Total |
| --- | --- | --- | --- | --- |
| Standing log | 100 | 100 | 100 | 300 |
| Receipt asks for | 1 | 4 | 100 | |
| Running sum, limit 2 × 2% × 300 = 12 | 1, credited | 5, credited | 105, refused | |
| Reconstruction | 99 | 96 | 100 | 295 |

The Seller's count is 300 and the Buyer's 195. They differ by more than 0.1%, so 295 governs. The Buyer is 100 away from it and the Seller 5, so the Buyer bears the cost (R-9.10). The vector titled "Credit stops at twice the loss the probes saw" runs it.

**R-9.10** The party whose count lies further from the reconstruction MUST bear its cost. If both lie equally far, they share it equally. `[VII.2 · seller, buyer, meter · computed]`

**Step 5. Settle.**

**R-9.11** The refund MUST be computed by the lines below, and an undercharge on one request MUST NOT reduce it. `[III.1; III.7; VII.4 · seller, meter · computed]`

- **Gross**, per request, is what the record claims: `(tokens claimed + input equivalents as recorded) × price + Reasoning Tokens × their price`. It is zero when no output is claimed.
- **Owed**, per request: `(Served Tokens + served share × input equivalents) × price + served share × Reasoning Tokens × their price`, with cached input as corrected by R-5.5.
- **Amount charged**, for the period, is stated in the settlement terms and leaves out the reservation fee. When it is null, the Seller charged the total of the gross charges.
- **Refund**, for the period: `sum of (gross - owed) over the requests where that is positive + amount charged - total of the gross charges`, and never below zero.
- **Undercharges**, where owed is more than gross, are totaled apart.

The amount charged matters when an invoice and the records differ. A Seller cannot keep a payment by making its own record unreadable, because what no readable record explains is refunded. That needs the invoice: a Buyer whose Seller charged more than its records claim sees to it that the terms state the amount.

**R-9.12** A refund on charges already paid MUST be drawn from the Seller's bond without a claim by the Buyer. The Seller owes whatever the bond does not cover. Where the Buyer has not yet paid, the Seller invoices only what is owed. `[III.7; VII.4 · seller, meter · computed]`

**R-9.13** The bond MUST be at least the greater of the published floor and 10% of the trailing 90 days' billings, held by an independent custodian in a bankruptcy-remote account. `[IV.1 · seller · computed]`

**R-9.14** A Seller MUST restore a drawn bond within 30 days and is suspended from its Grades if it does not. `[IV.1; VII.4 · seller · declared]`

**R-9.15** Over countersigned requests only, the Meter MUST report the Seller's count, and that count less the Buyer's. It MUST report `ONE_SIDED_DIFFERENCES` to both parties when, over this period and the nine before it, either the differences all have the same sign, or the size of their sum exceeds half the acceptance tolerance (0.05%) of the sum of the Seller's counts. With fewer than ten periods there is no finding. The finding changes no charge. `[VII.2; X.3 · meter · computed]`

Why: a Seller that always overcounts by 0.09% stays inside the tolerance and still takes 0.09%. The second test catches one that breaks its run with a token the other way. A finding is a reason to look and not proof of fault, because tokens lost on the way to the Buyer also push one way. Receipts the Buyer never sent are left out for that reason.

**R-9.16** A guarantee of availability MUST be a term of the reservation fee and MUST NOT be converted to Served Tokens. `[VII.1 · seller · declared]`

**R-9.17** A reconciliation report MUST state the Assurance Level the label claims and the levels its probes support (R-10.13), and MUST carry the Meter's certificate number and signature before it is used in settlement. `[V.4; X.1; X.2 · meter · computed]`

**R-9.18** Every quantity MUST be computed as an exact rational number and rounded once, at the end, to six decimal places, half to even. Square roots and the values derived from them use 50 significant decimal digits before that rounding. `[V.5 · meter · computed]`

**R-9.19** A Seller MUST admit an audit by any certified Meter a Buyer chooses, and MUST bear its cost when it finds a breach beyond tolerance. `[III.13 · seller · declared]`

**R-9.20** The Meter MUST settle on the whole public record, and MUST NOT choose among its parts. `[V.5; V.6; VII.2 · meter · computed and declared]`

- *Waiting.* A period is not settled before the result of every probe window that overlaps it is published, or 7 days after that window ended if it still is not. A Meter publishes each result within those 7 days.
- *The probe log* holds every published result, from every Meter on the register and from no other, on any Deployment the Seller offers in the label's Grade, whose window ends at or after the earliest `qualified_from` in the terms.
- *The terms* hold every registry entry of the Seller in that Grade, for every Deployment, with its suspensions.
- *The notice log* holds every Material Change notice for the label's Deployment.
- *Cut-off.* Every log holds the documents issued no later than `settled_at`, and the key list is the last one published by then. R-9.22 says what changes when a period is settled again. A registry entry counts as it was published at `settled_at`. So two Meters that settle as of one moment and hold the same documents print the same report. The digests in their reports show whether they did.

A failed window counts whenever it fell (R-6.11). Cache findings, reasoning audits and recounts count only from results whose window overlaps the period. A result published later does not reopen a settled period (R-9.22), and is ground for a dispute if it contradicts one.

**R-9.21** A period MUST NOT be settled before it closes: its end, plus the label's completion window or, for the interactive class, 1 hour, plus the transit allowance. Terms with an earlier `settled_at` are refused. The Seller's log and the Buyer's log MUST each hold every document of the contract since it began. An invoice covers the requests that arrived in its period, whenever they finished. A period MUST be settled, and its refund paid, within 45 days of its end. `[III.1; III.7; VII.2; VII.4 · seller, buyer, meter · computed and declared]`

*The wait.* A probe window may run up to 31 days past the period, and its result may take 7 days more (R-9.20). A Buyer that prepaid can therefore wait the whole 45 days for its refund.

*Why a period closes late.* A batch request that arrives in the last hour of a day may be answered on the next. Settled too early, its period shows nothing, and the next one refunds its charge because the request is not its own.

*Why the logs go back to the start.* A request ID may not return in a later period (R-8.12). A Meter can keep an index of older documents in place of the lines, as long as the report is the same.

**R-9.22** A period already settled MUST be settled again when a record or countersignature that was not in the first settlement reaches the logs within 38 days of the period's end, and its request belongs to the period (R-9.2). It MUST NOT be settled again for any other reason. The later report replaces the earlier one. It MUST use the inputs in the table below. `[III.7; V.6; VII.2; VII.4 · seller, buyer, meter · computed and declared]`

The 38 days leave a week to settle before the 45 days of R-9.21 are over. New requests of later periods reopen nothing. Whether a request belongs to the period is judged on the logs as they now stand. A line dated after the new `settled_at` reopens nothing, and one whose date cannot be read does.

A first settlement that R-9.23 would refuse was none, and there is nothing to settle again. The period is then still to be settled for the first time.

| Input | In the second settlement |
| --- | --- |
| `settled_at` | New, later than before, and within the 45 days. The `issued_at` of the terms is set to the same moment |
| Seller's log, Buyer's log | Every line they held before, and every other document issued by the new `settled_at`, whether it is dated before the first settlement or after |
| Key list | The last one published by the new `settled_at`, because a late record may be signed with a newer key. It is used for every document, those of the first settlement included |
| The rest of the terms: registry, bond balance, amount charged, earlier periods | As in the first settlement |
| Probe log, notice log | As in the first settlement, without any line whose `issued_at` is later than the first `settled_at`. Such a line was not used then, and is not used now |

A line of either party dated after the new `settled_at` should not be in its log. If it is, it is treated as in any settlement: the line is not used (R-9.1), and it still conflicts with another of its request.

What did not change is frozen for a reason. A party could otherwise hold back one record until a probe result, a suspension or a notice came out that it liked, and then send it.

The key list is not frozen, and that is intended. If a panel has meanwhile proved that a key was lost (R-20.3), a document signed by the thief should not decide the later report, even if it decided the first. Only such a decision, or a revocation as of its own publication, can change what a key signed.

A stream that outlasts the hour is made good this way. For anything else, and after the 38 days, a party that wants the period changed opens a dispute (Article VII, Section 5).

The later report states whole amounts and not differences. What was already refunded or collected for the period counts toward them.

Late documents may come on different days, so a period can be settled more than twice. Each further settlement is later than the one before and its two logs hold every line that one used. The terms, probe log and notice log stay those of the first. The Meter checks the order itself, because the operation `settle_again` is given only the first date.

**R-9.23** A settlement MUST be refused, because no result would mean anything, when the terms, the price label in them or the key list hold any of the following. Nothing else MAY stop one: no line of a party's log, no probe result and no Material Change notice. `[III.7; V.5; VII.2 · meter · computed]`

- *Any of them:* it is a document of another type, or fails its schema, or fails its signature if it is signed. The entries of the key list are left out of this test
- *Price label:* R-3.1 or R-5.3 refuses it; its `deployment_id` is not the hash of its six fields; it follows a version of this Specification that the Meter does not implement; it names another Seller or an unknown floor version; its UTC issue date is before that floor version was published or more than 12 months after
- *Terms:* they follow another version than the label; the period is empty, began before the label was issued (R-8.7) or was settled before it closed (R-9.21); a registry entry has an identifier that is not the hash of its six fields, or lasts for no time or more than 366 days, or names another Seller; a suspension ends no later than it begins
- *Key list:* it is not JSON, repeats a key within any object (R-1.3), has no canonical form once the faulty entries are out, or was issued after `settled_at`. It may follow any 1.x version

**R-9.24** The Meter MUST read the entries of the key list one by one, as the table below says, and report each one with a fault as `KEY_UNUSABLE`. A member that the schemas do not name is ignored and is no fault, so a list of a later 1.x version serves an older contract. `[V.5; VII.2; XI.1 · meter · computed]`

A fault in an entry does not void what its key signed wherever the entry can still be read, because a key's owner could then erase its own debts.

| Entry of the key list | What a settlement does |
| --- | --- |
| Has no canonical form where it stands, two levels inside the list (R-8.1) | Drops it. The list's digest is taken without it |
| `key_id`, `public_key`, `owner`, `role` or `not_before` is missing or does not fit the schema; `key_id` is not the hash of the key; or R-8.2 refuses the key | Ignores it |
| `not_after` is missing, unreadable, no later than `not_before`, or more than 366 days after it | Takes the key as valid for 366 days, or up to `9999-12-31T23:59:59.999999999Z`, that moment left out, if that is sooner. An entry with no time left is ignored |
| `revoked_at` is missing or unreadable | Takes the key as not revoked, whatever `invalid_from` and `proof` say |
| `revoked_at` can be read, and `invalid_from` is missing, unreadable or later than it | Uses `revoked_at` alone |
| `proof` is missing or does not fit the schema | Takes the loss as not proved |
| Has the `key_id` of an earlier usable entry and differs from it in a member the schemas name | Ignores it. The first usable entry holds, so a revocation goes into that entry and never into a second one |

The first two rows do void what the key signed, as does an entry that is withdrawn or cut short. R-20.6 forbids a publisher to let that happen.

**R-9.25** The Meter MUST use every probe result in the log except those left out for their version (see below) and those for which any line of the list below holds. It MUST ignore the latter and report them as `PROBE_RESULT_UNUSABLE`. `[V.5; V.6; VII.2 · meter · computed]`

- It fails its schema or its signature.
- A part exceeds its whole.
- More items were scored than registered (R-10.2), or than probes sent.
- Some suites have a reference score and others none.
- Its window is empty or longer than 31 days.
- `closed_by` does not fit the items scored or the 31 days (R-10.1).
- It was issued before its window ended, or after `settled_at`.
- It has no reference score, and the weights were open (R-10.7).

*Versions.* A Meter publishes a result in the version of this Specification of every contract it bears on. A line whose `type` is `svt.probe-result` and whose `spec_version` is three whole numbers joined by points, without needless leading zeros, other than the label's, is left out and not checked further.

*Faults.* A result with a fault stays in the log. The Meter that made it may publish a correct one beside it. A usable result stands, even if its Meter regrets it: otherwise a `fail` could be taken back. If a panel finds it wrong (Article VII, Section 5), the award is paid outside the report.

*What becomes of a faulty input:*

| Input | Faulty | Left out |
| --- | --- | --- |
| Terms, key list, label | The settlement stops | |
| An entry of the key list | Used in part or not at all, reported as `KEY_UNUSABLE` | |
| Probe result | Ignored, reported as `PROBE_RESULT_UNUSABLE` | No JSON object. In another version: reported as `PROBE_RESULT_LEFT_OUT` |
| Seller's record | Excluded, its charge refunded (R-9.1) | No JSON object, or of another contract. Without a request ID or a time: reported as `LINE_UNPLACED` |
| Countersignature | Treated as absent, reported | No JSON object, of another contract, or without a request ID |
| Material Change notice | Ignored, reported as `MATERIAL_CHANGE_UNUSABLE` (R-6.4) | No JSON object |
| Declaration, task results | There is no figure (R-11.3). The settlement is not touched | |

"No JSON object" includes a line that repeats a key or has no canonical form (R-8.1).

*Why a faulty probe result does not stop a settlement.* One Meter's mistake would otherwise hold up every refund of a Seller. To ignore it can also hide a failure. That is why it stays in the log, whose digest is in the report, and why the finding is there: a party that sees it can ask the Meter for a correct result, and open a dispute on the strength of it.

---

## 10. Probes and assurance levels

*Implements Articles III, IV and X.*

### 10.1 Mixing

**R-10.1** Probes MUST make up at least 1% of a Deployment's requests in a window, and a window with fewer MUST NOT have the verdict `pass`. The Meter MUST watch the rate and send more probes when it falls. A window MUST end at the first of these moments, and its result MUST state that moment as `end` and the reason in `closed_by`: `[IV.1; X.1 · meter · computed and declared]`

| Moment | `closed_by` | Verdict |
| --- | --- | --- |
| The last registered item (R-10.2) is finished: its last token arrives or, without one, the waiting time of R-9.21 has passed since it was sent | `complete` | `pass`, `fail` or `insufficient` |
| 31 days have passed | `time` | `insufficient` |
| The Deployment ends: a Material Change takes effect, or a registry entry in the result's Grade and floor version ends and no other such entry of the Deployment covers that moment | `deployment_ended` | `insufficient` |

`closed_by` is `complete` whenever every registered item was scored, and only then. An item sent before the Deployment ended may finish after. It is scored, and `end` is still the moment the Deployment ended. Items not sent by then are not scored.

Both numbers count the same traffic: requests to the Deployment in the window for which the Meter holds the Seller's record, probes included. Traffic that no Meter sees is in neither. A Seller could add traffic to push the rate down. That can cost the window its `pass`. It does not by itself stop a `fail`, because the window stays open until its items are scored.

*What can still stop a `fail`.* A Meter that stops sending, or that registers more items than it sends, has an unfinished window after 31 days. A Seller that announces a Material Change, perhaps with a date set back, ends an unfinished window, and the Deployment needs a registry entry that began later. Either way the result is `insufficient`, and the Meter reports `PROBE_WINDOW_UNFINISHED`, which changes no charge. A Buyer that sees it often has reason to choose another Meter or ask for an audit (R-9.19).

For the label's Deployment, the `pass` of a window that runs past the Deployment's end, announced in time or not, counts only up to that end. An end counts only if it falls after the window opened, and the earliest such end holds. Everything else a window shows counts for its whole stated length: a `fail`, which suspends from the `end` the result states, and its evidence on delivery and time. So no notice undoes either. Settlement takes `end` and `deployment_ended` at the Meter's word. The Meter's answers show it in a dispute (R-6.12). Windows may overlap, and a Meter needs that to leave no gap. One item counts in one window.

A replaced Deployment is not failed for probes it was never there to answer. A window that ends with its Deployment before all items are scored is `insufficient` (R-10.8).

**R-10.2** The Meter MUST set probe times and items with a cryptographically secure random generator and keep the schedule secret until the window closes. Before the window opens it MUST publish how many items it will score on each suite, from 1,000 to 10,000, and the SHA-256 of the sealed file, in canonical form (R-8.1), and it MUST publish a result for every window it opens. `[IV.1; V.6 · meter · declared]`

**R-10.3** A probe MUST carry no mark and run under the contract of a consenting Buyer and never one the Meter holds. That Buyer MUST NOT be an Affiliate of the Seller, and MUST be bound not to say which requests were probes. A probe's items MUST be sealed: new or reworded items, never the text of a published one, in wording that varies from probe to probe. Items are calibrated on an open model, so that its reference score on them is within 1 point of its score on the public suite, each measured on at least 1,000 items in four runs. Every attempt at calibration is published, because chance alone fits or misfits many sets. Length and arrival pattern MUST be drawn to match live traffic, using only the counts and times in token records. Retired items MUST be published with their answers by the next renewal of the floor. `[III.6; IV.1; V.5; VI.1 · meter · declared]`

Probes run under the contracts of consenting Buyers. Each is settled like any other request there, and the Meter repays the Buyer its cost. The Buyer passes on the Seller's signed records of the probes, which the Meter compares with what it received.

Article V, Section 1 bars a Meter from buying the capacity it measures. Capacity there means capacity acquired to use, hold or resell. It does not mean the cost of a test, because Article IV, Section 1 tells Sellers to admit probes, and a probe marked as free is not unmarked. The Meter holds no contract with the Seller and repays no more than the Buyer was charged ([DECISIONS](docs/DECISIONS.md), D26).

Sampling settings are not in any record, so probes use the offer's defaults. Publishing retired items keeps the suite public and every past score reproducible.

**R-10.4** Before a probe set is used, a classifier trained to tell its probes from other traffic MUST be tested on at least 2,000 samples it has not seen, half of them probes. The classifier is given everything a Seller sees, prompt text included. A set MUST NOT support the verdict `pass` if the upper end of the 95% Wilson interval on the classifier's accuracy exceeds 55%, or if its lower end is below 45%: a classifier that is always wrong tells as much as one that is always right. `[IV.1; V.6 · meter · computed]`

What 55% allows: a Seller that runs its best classifier, and spares whatever looks like a probe, can degrade at most about 10% of live traffic with no probe among it.

The comparison traffic is public or given with consent. The Meter does not read live prompts for this test. Text is where benchmark items give themselves away, so a test on metadata alone would prove nothing. Passing this test with suite-like items is hard, and whether it can be done is an open question that the pilot study will answer (Section 23, problem 2).

**R-10.5** A Seller MUST admit unmarked probes, and MUST NOT try to detect them or treat them differently. `[IV.1 · seller · declared]`

### 10.2 The floor verdict

**R-10.6** The verdict MUST be `fail` when, on any suite, the upper confidence bound on the probe score lies below the floor. Otherwise it is `pass`, if R-10.1, R-10.4 and R-10.8 allow it. `[III.3; X.1 · meter · computed]`

- *Floor:* the higher of the Grade's threshold and 99% of the reference score on the same items.
- *Reference score:* the mean number of items passed over exactly four reference runs, rounded down. Closed weights have none, and the threshold alone applies (R-10.7).
- *Upper confidence bound:* the upper Wilson bound, one-sided, with the z of Table A.2, about 2.128.
- *What does not prevent a `fail`:* a low probe rate, a failed R-10.4, or probes that moved no token. A Seller that does badly on probes it could recognize has still done badly.
- *What does:* too few scored items (R-10.8). Scores under another Grade or floor version give no verdict for the contract.

The three suites together flag a Deployment that sits exactly on its floor about 5% of the time. That holds only when the number of items is fixed first. A Meter that looked every 100 items, up to 5,000, and stopped at the first failure would fail about 22% of them (`scripts/stopping.py`). So a window that stops short of its registered items has no verdict. The 5% is for one window. Over 30 daily windows such a Deployment is flagged at least once about 79% of the time, and one flag suspends it, because Article VII, Section 6 suspends a Seller that fails one audit. A Seller needs headroom above its Grade. A suspension covers the whole Grade, so the risk also grows with the number of Deployments: ten on their floors give a 40% chance in each round of windows.

Headroom does not help against the 99% test, whose floor moves with the model. There the error lies in the reference score, which is a sample too. With a single reference run, a faithful Deployment would be flagged in up to about 12% of windows. With four it is up to about 4%, and 0.1% to 0.3% if half the variance lies between items (`scripts/false_alarms.py`). The pilot measures the true rate (Section 24). The 99% test runs in every window, so a strong model cannot be cut back to its Grade's threshold unseen.

**R-10.7** The Meter MUST take the weights as open when any registry entry of the Deployment in force as the window opened says so, and as closed when every such entry says closed. An entry is in force from its published `qualified_from` to its published `qualified_until`. A reference score given for closed weights MUST NOT be used. Where no entry was in force, a score is used if given and not missed if absent. `[III.3; V.5; X.1 · meter · computed]`

Notices are not read for this, because the Seller writes and dates them.

**R-10.8** With fewer than 1,000 distinct scored items on any suite, or fewer than were registered, the verdict MUST be `insufficient`. When the probes logged and received no token at all it MUST NOT be `pass`. An item that was sent and never fully answered MUST count as tested and not passed. A complete answer that came late MUST be scored on its content. An item that failed through a fault of the Meter or of the Buyer that carries the probes, or that the Seller had to refuse (R-5.6), MUST be sent again and not counted. An item asked twice counts once, by its first answer. An insufficient verdict fails no token and supports no claim above A0. `[X.1 · meter · computed]`

Late tokens already fail D3, for probes and live requests alike. Counting a late answer as a wrong one too would suspend Sellers for quality they did not lose.

What this can see: at 1,000 items, a score 3.8 to 4.7 points below the threshold is found with 80% power, depending on the threshold. Against the 99% test, it takes a drop of 4.1 to 5.4 points from the undamaged model. A smaller one needs more items. Section 23, problem 2, states this limit.

### 10.3 The gaming test

**R-10.9** A test for gaming MUST be registered before it runs, and MUST use this protocol. `[IV.2; V.6 · meter · computed and declared]`

- **Arms.** One pool of sealed items is split at random. Arm P sends its half as ordinary probes, from accounts that carry probes. Arm C wraps its half in the format of a consenting Buyer's own workload and sends it from accounts that have never carried a probe, at times unrelated to the probe schedule. Account, timing and wrapping are what a Seller could use to spot a probe, and the arms differ in all three.
- **Fairness.** Wrapping can change a score by itself. The run is valid only if the mean of four reference runs, which answer every item of both arms, is not flagged by the same statistic in either direction.
- **Hypothesis.** A Seller that does not recognize probes scores the same on both.
- **Statistic.** The pooled two-proportion z, `(p_P - p_C) / sqrt(p(1 - p)(1/n_P + 1/n_C))`.
- **Sample size.** At least 867 items per arm. This finds a gap of 95% against 90% with 94.9% power in one run, and 90% power over the two runs of R-10.10.
- **False-positive rate.** 1% per run, one-sided. The run is flagged when z exceeds the value in Table A.2, about 2.326. An unanswered item counts as not passed in both arms.

**R-10.10** A finding of gaming MUST rest on two consecutive independent runs, both flagged. Runs that were not valid are left out first, and a later clean run does not undo a finding. A Seller so found loses its Grade for 12 months. `[IV.2 · meter · computed]`

**R-10.11** The Meter MUST publish the protocol, the data and the final finding, after any appeal. It MUST also publish every failure of its own accuracy claims. `[IV.2; V.6; VIII.6 · meter · declared]`

### 10.4 What each level requires

| Level | Evidence that qualifies the claim |
| --- | --- |
| **A0 Declared** | A certified Meter reconciled the period's records, so counts and latency are verified against both parties' records. Without probes, lateness is seen only beyond about 2 s plus 0.01 ms per input token (Table A.2, transit and upload allowances). Quality is the Seller's word. |
| **A1 Probed** | A0, and every usable request in the period lies in at least one probe window with the verdict `pass` and in none with the verdict `fail`. A window without a verdict counts for nothing either way. That takes the probe rate of R-10.1, a set that passed R-10.4 and the items of R-10.8. |
| **A2 Verified** | A1, and for open weights, at least 300 outputs per passing window checked by verifiable computation against the reference weights, with no failure. That bounds the share from other weights below 1.0% at 95% confidence. TOPLOC is one such method. The method's own false alarm rate is registered first (R-10.11). |
| **A3 Attested** | A1, and in every such window a hardware attestation report for the enclave that served the traffic, whose weight hash equals the one on the label. |

A3 does not require A2, so a model with closed weights can reach A3.

**R-10.12** Every claim of quality, label and print MUST state its Assurance Level. `[III.3; X.1 · seller, meter, venue, administrator · schema]`

**R-10.13** A claim MUST NOT state a level its evidence does not support. When a label claims such a level, the Meter MUST report `ASSURANCE_NOT_SUPPORTED`, which changes no charge, and the Index MUST NOT use that traffic at the claimed level. `[X.1 · seller, meter, venue, administrator · computed]`

The finding says that evidence is missing, and not that the tokens were bad. A label that claims a level it never had is a false label, and the Buyer's remedy is a dispute (Article VII, Section 5).

**R-10.14** A claim of verified integrity MUST rest on A2 or A3. `[III.3 · seller, meter, venue · computed]`

**R-10.15** A Seller that claims A3 MUST publish the weight hash and attestation report, and renew both after every Material Change. `[IV.1 · seller · declared]`

**R-10.16** The Meter MUST publish the classifier of R-10.4 and the data it was trained on, and MUST test the same training procedure on the same items asked in the open wording of Section 6.2. There it must be right on at least 95% of at least 2,000 samples, half of them probes, or the set does not support the verdict `pass` and its windows are not sound (Section 9). `[IV.1; V.6 · meter · computed and declared]`

A coin toss would pass R-10.4. This shows that the classifier can see a mark where there is one. It does not show that it would see a subtler one. The classifier reads the full prompt, its timing and its length, and anyone may publish a better one. If that one tells a set apart, the set may not be used in a window that opens after that was published. Results already published stand.

---

## 11. Cost of useful work and valid figures

*Implements Article II, Sections 8 and 10, and the Schedule.*

```
C = S / W
```

*S* is everything spent on the workload in the window. *W* is the compliant work delivered. *C* is in the contract's currency, per million Served Tokens and, when task results are given, per Compliant Task. R-11.2 to R-11.8 apply to each of the two.

The *attempted* work is every output token position tested in Section 2, or every request when counting tasks.

**R-11.1** *S* MUST include every failed and every retried request, every fee that is not tied to one request, the label's reservation fee among them, and every request whose record was excluded (R-9.1). Work that failed MUST NOT enter *W*. `[II.8 · seller, buyer, meter · computed]`

*S* has a declared basis. `billed` counts the gross charge of every request. If the terms state an amount charged above the total of those, the excess is added as spend not tied to a request. If it is below, every gross charge is scaled by the amount charged over that total. `settled` counts the charge owed (R-9.11). If the amount charged less the refund, plus the additional charge, is below the total owed, every charge owed is scaled by that sum over the total. The amount charged leaves out the reservation fee, which belongs in the declared fixed spend. A figure is refused when the label has a fee and the fixed spend is zero, and every figure prints both, so that a reader can see whether one covers the other. An excluded record adds its gross charge to `billed` and nothing to `settled`, and its tokens count as attempted in both.

Two cautions for readers of a figure:

- *Fixed charges.* Under a take-or-pay contract *S* is the same however much is used. *C* then falls as more work is delivered, though nothing became cheaper. Read it beside the fixed spend and *W* ([The Denominator Problem](https://www.sidney.fyi/papers/the-denominator-problem.pdf), Section 3.3).
- *Agents.* A figure covers one contract. An agent's task may draw on several, as when one model directs cheaper ones. Its cost is the spend on all of them, the directing model and failed attempts included. In one small study of 11 coding tasks, the directing model cost 6.1 times what the workers did, with a 95% interval of 2.8 to 24 ([The Oversight Tax](https://www.sidney.fyi/papers/01-the-oversight-tax-positioning.pdf), Section 2.3).

**R-11.2** When *W* is zero, *C* MUST be reported as undefined, and never as zero or as a large number. `[II.8 · meter · computed]`

**R-11.3** A figure MUST rest on a signed `figure-declaration` issued before the window opens, and MUST cover every request in the settlement. Results MUST be reported for each group and in aggregate. Groups are the tags the declaration names, as the Buyer signed them in each request. Every other request, an excluded or unrecorded one included, is in the group `other`. `[II.10 · seller, buyer, meter · computed]`

A group with no request is left out. Spend not tied to a request is divided among groups in proportion to attempted tokens, or to requests if no token was attempted, so that the parts add up to what was paid. With no request at all there is no figure. Task results come in a separate signed document, `task-results`, because nobody can know them before the window. One signed before the period ends is refused, and so is a declaration or a task result that follows another version of this Specification than the label. It names every request in the settlement and no other.

The declaration and the task results are signed by the Seller, the Buyer or the Meter named in the terms. A document signed by anyone else is refused.

**R-11.4** Before the window opens, the party that signs a declaration MUST give its SHA-256 to the other party to the contract or to the Meter, and keep the acknowledgment. `[II.10 · seller, buyer, meter · declared]`

`issued_at` is the signer's own word. The digest in another party's hands is what shows that the scope was not chosen after the results.

**R-11.5** Every figure MUST carry a 95% interval by the Wilson score method on the compliance rate *p* = *W* / *attempted*. The number of trials is (Σ*w*)² / Σ*w*², where *w* is the attempted work of each request. For each bound *b* on *p*, the bound on *C* is (*F* + *V*(*b*)) / (*attempted* × *b*). *F* is spend not tied to a request. *V*(*b*) is the rest: constant on the `billed` basis, and scaled by *b* / *p* on the `settled` basis. `[II.10 · meter · computed]`

Requests are the trials because tokens in one request share its fate. The weights matter because one long request tells less than many short ones. With equal requests the number of trials is the number of requests. At *p* = 1 the upper bound on *p* is exactly 1, and a figure with *p* = 0 has no interval. z is 1.959963984540054.

**R-11.6** Every figure MUST carry a curve of compliance rate and cost with every limit multiplied by 0.5, 0.75, 1, 1.5 and 2. Spend at each point follows the declared basis. `[II.10 · meter · computed]`

**R-11.7** Every figure MUST carry the latency margin at the 50th and 99th percentiles of requests, by nearest rank on `measured / limit`: one minus that ratio, for TTFT and aggregate TPOT, or for the completion time of the last token. A request that delivered nothing ranks last for every limit, and a percentile that falls on one is null. A request that delivered one token has no TPOT and is left out of that ranking. When no request is left to rank, the figure omits that margin. `[II.10 · meter · computed]`

**R-11.8** The window MUST be split at its midpoint, rounded down to a nanosecond, by request arrival. A request that arrives at the midpoint is in the second half, and one with no readable arrival in the first. Spend not tied to a request is split equally, because it accrues with time. The window MUST be marked transient when the costs of its halves differ by more than 10% of the cost of the whole, or when either half has no cost. `[II.10 · meter · computed]`

**R-11.9** A figure MUST state the workload; the model with its version, precision and tokenizer; the placement and offered load; the service-level objective; the quality floor, the Assurance Level claimed, the levels supported (R-10.13) and the share of output tested; the window; and everything this section requires. The share tested is the probes sent over the requests observed, summed over the Deployment's probe results whose window overlaps the period. A figure that lacks any of these is not valid. `[II.10 · seller, buyer, meter, venue, administrator · schema]`

---

## 12. Comparison across models

*Implements Article II, Section 9.*

**R-12.1** Two figures MUST NOT be compared unless both follow the version of this Specification that the comparer implements, and they share workload, offered load, Service Class, limits, Grade, floor version, spend basis and currency, and either both or neither rest on probes. The comparison is made, and MUST be stated, at the highest Assurance Level that both support. They MAY be compared per Served Token alone only when model, version, precision and tokenizer are also equal. Any other comparison MUST use the price per Compliant Task, and is refused when either side lacks one. `[II.9; II.10; III.4 · meter, venue, administrator · computed]`

**R-12.2** A request MUST count as a Compliant Task only when its output was acceptable under the task panel, it has at least one output token, and every one of its output tokens was a Served Token. `[I.1; II.9 · meter · computed]`

**R-12.3** Where the two prices rank Deployments differently, the ranking by price per Compliant Task MUST govern. `[II.9 · meter, venue, administrator · computed]`

**R-12.4** An Index print MUST show the price per Compliant Task on the Grade's task panel beside the price per Served Token. `[II.9 · administrator · schema]`

**R-12.5** The price per Compliant Task of an Index input MUST be (its price per million Served Tokens × *k* + its price per million Reasoning Tokens × *q*) / 1,000,000. *k* is the model's Served Tokens per Compliant Task: the plain mean, over the suites of the task panel, of Served Tokens delivered divided by Compliant Tasks on that suite. *q* is the same mean for the Reasoning Tokens it bills, and zero if it bills none. The print's figure is the volume-weighted median of these prices (R-17.5). A list in which any input, used or not, has a *k* or a tokenizer factor that is not above zero, or a *q* below zero, is refused. `[II.9 · meter, administrator · computed]`

Tokens spent on wrong answers are in *k* and *q*, so a model that fails often pays for it. *k* counts the model's own tokens, and no tokenizer factor enters, because the price is per token of the same kind. Input is left out. *k* is undefined, and the input has no price per Compliant Task and is refused, when a suite has no Compliant Task.

The task panel for a Grade in v1.0 is its three suites. One item is one task, and its answer key decides whether the output was acceptable. The key of a sealed item is published when the item is retired (R-10.3).

---

## 13. Accounting of loss

*Implements Article II, Section 11.*

| Layer | Lost quantity | Denominator |
| --- | --- | --- |
| Unallocated | Capacity leased and not allocated | Capacity leased |
| Idle | Capacity allocated and not busy | Capacity allocated |
| Configuration | Output forgone against the best configuration | Output of the same silicon at its best measured configuration |
| Placement | Output per dollar forgone against a better-suited class of silicon | Output per dollar of the best-suited class of silicon |

The test between the last two layers comes from The Mismatch Tax: loss that could be recovered on the same class of silicon is configuration. Loss that needs another class is placement. That paper reports no measured rate for placement, so `unknown` is the expected entry until someone measures one.

**R-13.1** A statement of loss MUST give all four layers, each as a rate over its own denominator with its own provenance label. A layer that was not measured is stated as unknown. `[II.11 · seller, buyer, meter, venue, administrator · computed]`

**R-13.2** The layers MUST NOT be added. A single rate MAY be given only when all four are known, only beside them, and only as `1 - (1 - r1)(1 - r2)(1 - r3)(1 - r4)` with the rule stated. `[II.11 · seller, buyer, meter, venue, administrator · computed]`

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

**R-14.1** Every published figure MUST carry exactly one label. `[II.12 · seller, meter, venue, administrator · schema]`

A reconciliation report goes to the two parties and is not published, so it carries no label.

**R-14.2** A derived figure MUST carry the weakest label among its inputs. The order, strongest first, is the order of the table. A cost rests on a price, which is read from a contract, so no cost is stronger than `configured`. `[II.12 · seller, meter, venue, administrator · computed]`

**R-14.3** A comparison MAY be labeled measured only when every side was measured. Otherwise it MUST carry the weakest label among them. `[II.12 · seller, meter, venue, administrator · computed]`

---

## 15. Reference rating for capacity

*Implements Article II, Section 5.*

Capacity rented by time, on which the Buyer runs its own model, may be priced by time. Its offer carries a rating, so that it can be compared on output.

**R-15.1** Every offer of rented capacity MUST carry a Reference Rating: Served Tokens per unit-hour for every model on the panel at both shapes, at the ceilings of Table A.2 for one Service Class. An offer carries one rating for the interactive class and one for the batch class. Each score is the highest found over a sweep of offered loads, each held for at least 10 minutes. A rating with a missing cell or other limits MUST NOT be published. `[II.5 · seller, venue · computed]`

A rating prices a unit-hour in output: the hourly price over the rating, over the share of the hour it is kept busy. A dearer unit can be the cheaper one, and stops being so when it stands idle. The panel is also not the Buyer's own workload, and the gap between the two is a risk that stays with the Buyer. An independent index publisher makes both points ([Babbage Research](https://www.babbageindex.com/research/gpu-hour-wrong-unit), 2026).

**R-15.2** A rating MUST name the unit it rates, which is whatever the listing rents by the hour: a device, a slice or a system. It MUST state the accelerators in that unit, the Assurance Level, precision, serving system and load behind each score, and the Meter that measured it. `[II.5; VI.5 · seller, meter · schema]`

Some silicon is built for many slow streams and some for few fast ones. Two ratings show both, so neither design is judged on the other's ground alone.

Any precision that qualifies for a Grade may be used, and it is stated. Rating the rented unit and not "a GPU" lets one table hold a processor, a pod slice and a wafer-scale system.

A model the unit cannot serve at all scores zero, and its Grade, level, precision and serving system are null.

**R-15.3** The Administrator MUST publish the yield of Served Tokens per accelerator-hour by Grade and class of silicon: Served Tokens × 3,600 / (seconds × units × accelerators per unit). It MUST publish the yield per unit-hour beside it. In a rating the first is the second divided by the accelerators per unit, give or take 0.000001 for rounding, and a rating where it is not MUST NOT be published. `[II.5; XVII.2 · administrator · computed]`

An accelerator is one processor package as its maker sells it. The Constitution's fallback for a ceased Index multiplies an accelerator-hour benchmark by this yield. The count of accelerators says little where one package fills a rack, which is why the unit-hour stands beside it.

**R-15.4** The panel MUST be reviewed and rotated at least every 12 months under Section 22. `[II.5 · administrator · declared]`

**R-15.5** The Assurance Level of a rating MUST be A0. `[III.3; X.1 · seller, meter · schema]`

Article X, Section 1 reserves A1 and above for unmarked probes, and a rated unit has no live traffic to hide one in. The Meter can still test the Grade in the open, by R-6.6, at the load of the score. The digest of that test goes in `quality_evidence`, and the Meter publishes it: a JSON object in canonical form with the member `scores`, as in a probe result. Where `quality_evidence` is null, the Grade is the word of whoever offers the unit, and so is the claim that its tokens would be Served Tokens.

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

**R-16.1** Given runs at several offered loads, with the same limits and the same floor, goodput *G* MUST be taken as the highest request rate whose share of fully compliant requests is at least the attainment goal. Of two runs at that rate, the one with more Served Tokens is used. The goal is 90% where the other party states none. At that load: `[II.7 · meter, administrator · computed]`

```
Served Tokens per second = G × Served Tokens per request
```

Both factors on the right are measured at the same load. The conversion fails across different limits, floors or workloads.

**R-16.2** No conversion exists from uptime, replica availability or runtime goodput, because none of them measures output. A party MUST NOT publish one. It MAY publish an output rate measured under the same limits instead. `[II.7; III.4 · seller, meter, venue, administrator · computed]`

---

## 17. Index inputs

*Implements Article IX.*

**R-17.1** A print MUST draw first on settled transactions. It adds executed contracts only if those fall short of the minimum, and firm quotes only if the two together still do. `[IX.3 · administrator · computed]`

A quote's volume is the number of tokens it is firm for. It has no Buyer yet, and naming one is refused. It counts toward the inputs and the Sellers, and not toward the Buyers. So at least three Buyers must stand behind every print. An executed contract's volume is the Served Tokens it commits to and has not yet settled, so nothing is counted twice.

**R-17.2** A print MUST be withheld when its inputs fall below the minimum: 10 inputs with different evidence (`evidence_digest`, so one contract split by language band counts once), 3 Sellers, 3 Buyers, every Seller below 50% of volume, and every Buyer below 50% of the volume that has a Buyer. `[IX.3 · administrator · computed]`

**R-17.3** Before inputs are weighed or priced, each MUST be restated in SVT-RT1 reference tokens: volume times the tokenizer factor of R-7.3, and price divided by it. `[VI.4 · administrator · computed]`

Each input covers one tokenizer and one language band, and states the band. A contract with traffic in several bands gives one input for each. Traffic whose requests state no band is left out.

A Grade holds many models. Without this step, a tokenizer that splits text finely would add volume and lower its price per token with no more content.

**R-17.4** Each print MUST state its mix of inputs by volume, or null when no input is left. `[IX.3 · administrator · computed]`

**R-17.5** The price MUST be the volume-weighted median: the lowest price at which the inputs at or below it hold at least half the volume. `[IX.4 · administrator · computed]`

**R-17.6** Affiliates MUST count as one Seller or one Buyer, and a sale between Affiliates MUST be left out. `[I.1; IX.3 · administrator · computed]`

**R-17.7** Until an Administrator is appointed, every print MUST carry the notice in the `index-print` schema: it is a reference print, it is not the Index, and nothing settles on it. `[IX.7 · administrator · schema]`

**R-17.8** Each print MUST list its inputs, link to the raw samples behind them, and name the source of any currency conversion. `[V.5; IX.4; XVI.4 · administrator · schema]`

**R-17.9** A settled transaction MUST NOT enter a print unless a certified Meter's report stands behind it. `[V.4 · administrator · computed]`

Tokens of probes are taken out of a transaction's volume first, because a Meter paid for them.

**R-17.10** A contract that references an Index MUST name its fallback, and its label carries the name in `fallback_index`. `[XVII.3 · seller, buyer, venue · declared]`

**R-17.11** The prices of a settled input, for Served Tokens and for Reasoning Tokens, MUST be the label's, each times what the Buyer paid over what it owed when that is below 1. Paid is the amount charged, less the refund, plus the additional charge. Owed is the net charge (R-9.11). All are taken as the report prints them, and a shortfall of at most 0.000002 is rounding and counts as none. For a contract or quote not yet settled they are the label's prices. Every input MUST have the print's Grade, Service Class and Assurance Level. `[VI.1; IX.3; IX.4 · administrator · computed]`

Without this, a Seller could print a high price and give the difference back on the invoice. The ratio uses what was owed and not what was claimed, because a Seller that leaves a late token off its invoice gives no discount.

A reservation fee is not in the price. A Seller can ask little per token and much for the reservation, and its token price then looks low. Each print states the share of its volume that carries such a fee, so that a reader can see it.

Two more ways to shape a print are not caught. A Seller can pay a Buyer back outside the invoice, and two firms with no shared owner can trade with each other at a price they agreed on. And an input that is not yet settled enters at the volume its contract states, which no Meter has seen delivered. The caps of R-17.2 limit what one party can do this way.

---

## 18. Meter certification

*Implements Articles V and X.*

**R-18.1** A Meter MUST NOT be used in settlement before it holds a certificate number on the public register. `[V.4; X.2 · meter · computed]`

The Meter that signs a report answers for every probe result it used (R-9.20).

**R-18.2** A Meter MUST expose the reference harness interface: a command that takes a bundle and prints the report as canonical JSON. Files are UTF-8 without a byte order mark. Lines that hold nothing, or only spaces, tabs and carriage returns, are ignored. A `.jsonl` file holds one document per line, and only a line feed ends a line. Every file named below MUST be there, and an empty log is an empty file. Apart from `meter`, `issued_at` and `signature`, its bytes MUST equal the reference implementation's. Appendix C defines every member. `[V.5; X.2 · meter · computed]`

```
<meter> reconcile BUNDLE --json     BUNDLE holds terms.json, keys.json,
<meter> count     BUNDLE --json     seller.jsonl, buyer.jsonl, probes.jsonl,
<meter> cuw       BUNDLE --json     notices.jsonl and, for cuw,
                                    declaration.json and an optional tasks.json
```

**R-18.3** On the certifier's live reference traffic, a new Meter's count MUST agree with the reference count within the acceptance tolerance (0.1%), and a Meter in service within the maintenance tolerance (0.2%). The maintenance tolerance MUST NOT exceed twice the acceptance tolerance. Both apply equally to excess and deficiency. `[X.3 · meter · computed]`

The interface test is exact because it is arithmetic. The live test has a tolerance because the Meter captures its own evidence.

**R-18.4** Every change to a Meter's measurement parameters, and every other change to the policy of a Meter or the Administrator, MUST be an entry in that party's hash-chained log. Each entry holds the SHA-256 of the one before it. The party publishes the latest hash, and opens the log to every auditor and member. `[X.4; XI.4 · meter, administrator · computed]`

**R-18.5** Every entry MUST name at least two approvers with their organizations, and no change takes effect without both. The approvers are different people, and an automated agent is not one. Where the change can alter a count, a verdict, a refund, a cost or an Index print, at least one approver MUST come from outside the organization whose log it is. Each entry states whether it can. `[XI.4 · meter, administrator · computed and declared]`

Changes to probes, scoring, tolerances, clocks, keys and harness code count as able to alter a result, and so does any change where it is in doubt. The outside approver holds no interest in a Seller that the Meter measures. It may be a member of the charter body, an auditor or a researcher ([DECISIONS](docs/DECISIONS.md), D28).

**R-18.6** A Meter MUST be re-verified every 12 months by an audit chosen at random, and whenever the Oversight Committee selects it. `[X.5 · meter · declared]`

**R-18.7** Every probe result MUST name the version of its probe set and where its protocol was registered. Timing references and the reference tokenizer are versioned with this Specification. `[V.6; X.6 · meter · schema]`

**R-18.8** A Meter Operator MUST meet Article V, Sections 1 to 3. It does not sell, buy or broker the capacity it measures, and takes no Seller's payment for measurement, ranking or placement. It draws less than 10% of its annual net revenue from any one Seller and its Affiliates; at or above that it discloses the fact and does not grade that Seller. No one who designs its probes or grades results negotiates fees with, or holds a financial interest in, a Seller they grade. `[III.15; V.1; V.2; V.3 · meter · declared]`

---

## 19. Privacy

*Implements Article III, Sections 6 and 11.*

**R-19.1** Except as R-19.2 allows, a Meter MUST NOT read, receive or store a Buyer's prompts or outputs. It sees counts, times and its own probes. `[III.6 · meter · declared]`

**R-19.2** A Meter MUST audit live content only with the Buyer's written consent, or inside a hardware-attested enclave whose code is published. `[III.6 · meter · declared]`

**R-19.3** Audit material that holds a Buyer's content, opened fingerprints included, MUST be deleted 30 days after the period settles, or when any dispute or appeal over it ends, if later. The deletion is attested to the Buyer in writing. `[III.11; VII.5; VIII.6 · meter · declared]`

**R-19.4** Signed and countersigned records, Index inputs and audit trails MUST be kept for 5 years, then deleted, with the deletion attested for any record tied to a Buyer. `[III.11; XII.6 · seller, meter, administrator · declared]`

**R-19.5** Data a Meter Operator sells MUST be aggregated so that no Buyer or Seller can be identified, and each sale disclosed with the class of purchaser named. `[V.1 · meter · declared]`

---

## 20. Security

*Implements Article XI.*

**R-20.1** Every signing key MUST be generated and held in a hardware security module. A cloud key service backed by one qualifies. `[XI.1 · seller, buyer, meter, administrator · declared]`

**R-20.2** A key MUST be replaced at least every 366 days. `[XI.1 · seller, buyer, meter, administrator · computed]`

**R-20.3** Every key MUST be on the published key list with its owner, role and validity. A revocation MUST state when it was published (`revoked_at`) and when control of the key was lost (`invalid_from`). Every document issued at or after `revoked_at` MUST be rejected. Documents issued at or after `invalid_from` MUST be rejected too once a decision under Article VII, Section 5 proves that moment (`proof`). `[XI.1 · seller, buyer, meter, administrator · computed]`

**R-20.4** An incident that affects record integrity, model integrity or Buyer data MUST be reported within 24 hours of discovery, and in public within 30 days. `[IV.1; XI.2 · seller, meter, administrator · computed]`

**R-20.5** A Meter Operator and the Administrator MUST run a coordinated disclosure program with safe harbor for research in good faith. `[XI.3 · meter, administrator · declared]`

**R-20.6** The charter body, or its interim steward, MUST publish the key list. It MUST refuse an entry that R-9.24 would not use in full, and one whose owner has not shown that it holds the key. An entry once published MUST stay on the list after it expires, and MUST NOT change except to add a revocation, or a `proof` and the moment it proves. `revoked_at` MUST NOT be earlier than its publication. `[VII.5; XI.1 · administrator · declared]`

Without this, a Buyer could erase a bill by having its own entry shortened or withdrawn after the traffic. Settlement reads one list and cannot see what an earlier one said. Anyone can, by comparing two lists.

---

## 21. Energy disclosure

*Implements Article IV, Section 1, item 9. Reserved for version 1.1.*

The Schedule begins energy disclosure with version 1.1. The fields are defined now so that records need no new format: `energy_j` in the token record (joules for the request at the rented unit's power input), and `energy_j_per_thousand_svt` in the price label.

`energy_j` for one request is a share of what the unit drew for all the requests it served together. It is an allocation and not a measurement, and the rule used to allocate changes it. What a power meter can show is the energy of the unit over a window. Version 1.1 is planned on that basis ([DECISIONS](docs/DECISIONS.md), D38).

**R-21.1** In version 1.0 the two fields are optional. A document MUST NOT be refused because an energy field is absent, null or filled with a valid value. `[IV.1 · seller, meter, venue, administrator · schema]`

---

## 22. Versioning and change control

*Implements Articles VI, VII, XIV and XV.*

Versions follow semantic versioning. A major version changes a numbered rule so that documents or counts under the old one are no longer valid. A minor version changes a value in Table A.2 or A.3, a Grade, a panel or a suite, or adds an optional field. A patch changes no measurement. A contract keeps its version, so no change reaches back into one (R-22.3).

**R-22.1** A change other than an emergency patch (R-22.4) MUST carry a version number, a changelog entry, 60 days of public comment before adoption, and an effective date at least 30 days after adoption. `[XV.2; XV.4 · administrator · computed]`

**R-22.2** A change that the Administrator estimates would move any Grade's Index level by more than 1% MUST also have a public consultation. `[VI.6 · administrator · computed]`

**R-22.3** A contract MUST keep the version it references until it expires or both parties agree to move. Every document states its version. `[VII.7 · seller, meter · declared]`

**R-22.4** An emergency patch MUST be adopted by two-thirds of the Steering Group with its reasons published, take effect within 72 hours of adoption (at most two calendar days later, since dates carry no hours), expire within 90 days of taking effect unless ratified, and narrow no right in Article III. `[XIV.1; XIV.2 · administrator · computed]`

**R-22.5** Every public comment MUST receive a published answer. `[III.14; XV.2 · administrator · declared]`

**R-22.6** A change other than an emergency patch MUST be adopted by the votes that Article XV, Section 3 requires, and one that narrows a Buyer's right also by both Buyer seats. `[XV.3; XV.5 · administrator · declared]`

Until the Steering Group is seated, Reckon Research maintains this text in public, accepts every comment and publishes every answer (Article VIII, Section 10).

---

## 23. Open problems

The nine problems come from the paper. Each has its current answer and its status in this version.

| # | Problem | Answer in v1.0 | Status |
| --- | --- | --- | --- |
| 1 | Training output | None. The candidate is a trained token: one token of training data consumed in a step that reaches a durable checkpoint within a declared step time, with loss parity as the floor | **Open** |
| 2 | Cost of checking the floor | Sampled probes with a stated error rate (Section 10). At 1,000 items per suite they miss scores less than 3.8 to 4.7 points below the threshold, and drops of less than 4.1 to 5.4 points from the undamaged model, so a light quantization can pass. One study finds about 2.5 points lost per step from 16-bit to 8-bit to 4-bit, averaged over three suites ([Intelligence per Watt](https://arxiv.org/abs/2511.07885v7), Appendix E.5). A loss of 2.5 points on all three suites at once is flagged in about 40% to 55% of single windows at the minimum sample, and a loss of 5 points in more than 99% (`scripts/pilot_power.py`). Closed weights are tested against the threshold alone. Each window risks a false alarm, and the risk adds up over many windows. Whether sealed test items can pass for live traffic when the text is visible (R-10.4) is not yet known. The hash tree of Section 4 proves a count and not usefulness | **Partial** |
| 3 | Input and prefill | Published weights in two context bands (Section 5), set from list prices until a prefill study measures cost | **Addressed**, values provisional |
| 4 | Tokenizer inflation | A byte-based reference tokenizer with measured language bands (Section 7). Code and mixed-language text have no band of their own | **Addressed**, values provisional |
| 5 | Fungibility across models | Three Grades on three public suites, with the price per Compliant Task governing across models (Sections 6 and 12). Whether three suites capture what Buyers value is untested | **Partial** |
| 6 | Non-text workloads | None. R-1.6 bars settling them in Served Tokens | **Open** |
| 7 | Raw capacity rentals | A Reference Rating on four models at two shapes, in full (Section 15) | **Addressed**, panel provisional |
| 8 | Metering without reading content | Two signed logs, with unmarked probes to judge between them (Sections 8 to 10). A loss that strikes one Buyer and no probe cannot be proved, and a receipt that asks for more than the limit gets nothing. Without sound probes a Buyer can deny delivery. A Seller that states up to 1% too many tokens is not seen, and one that inserts a first token is seen only by reading an answer. A Buyer that disputes honest delivery pays for the reconstruction when sound probes hold the traffic, and the Seller pays when none do (R-9.10). A Buyer that carries probes knows them, and only its word keeps that from the Seller. Not yet run in the field | **Partial** |
| 9 | Reservation and readiness | A reservation fee beside the token price, with availability as a term of the fee (Section 9) | **Addressed** |

One question lies outside the nine. This Specification measures work after it is delivered. What a placement will deliver, asked before a contract is signed, needs a model of performance and not a unit ([The Denominator Problem](https://www.sidney.fyi/papers/the-denominator-problem.pdf), Section 10.4). **Open.**

---

## 24. What would falsify this specification

The paper registered four studies. All report by March 6, 2027, whatever they find. This table states what each outcome would change.

| Study | Result that counts against SVT | What changes in v1.x |
| --- | --- | --- |
| Rented-capacity run: MI355X and B200, same limits, open harness | Cost per Served Token within 1.2x across the two | List prices already track output. The Reference Rating (R-15.1) drops to a recommendation, and the case for an output unit across silicon is withdrawn from this text |
| Buyer interviews: ten teams spending $50,000 or more a month | Six or more of ten prefer hours of a named chip once shown the terms | Settlement in Served Tokens becomes optional beside hours with a rating. Sections 9 and 15 trade places as the default |
| Grade and probe pilot: one model, three providers, 30 days, 1% probes, with a seeded 4-bit and a seeded 8-bit quantization on a test endpoint | As registered: probes miss the 4-bit quantization, or flag more than 5% of unchanged days. Added January 1, 2027: at 3,000 items per suite, probes flag the 8-bit quantization in fewer than 80% of windows although it costs 2.5 points or more on every suite | A miss raises the sample size, or moves the floor to A2 evidence. Excess flags raise the critical value. A1 is suspended as a level until one of these passes. A miss on the 8-bit arm alone raises the minimum sample and does not suspend A1 |
| Steering group invitations | No buyer, no seller, or fewer than two outside members accept | The text stays labeled a Reckon Research proposal, and no 2.0 is issued |

The 8-bit arm was added after the paper registered the pilot. It is reported apart and changes nothing in the registered test. How much the quantization costs is measured first, against the undamaged model. If it costs less than 2.5 points, a pass is the right answer and not a miss ([DECISIONS](docs/DECISIONS.md), D39).

Three results outside those studies would also count against this text:

1. Two independent implementations read the same bundle and print different reports. Then the text is ambiguous. The fix is a new version under Section 22, and a patch only if it changes no count.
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
| V.2 | Largest share of a Meter Operator's annual net revenue from one Seller and its Affiliates | less than 10% | Section 18 |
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
| II.2; VII.3 | Interactive class: time to first token, added per declared input token | 425,000 ns per input token (0.425 ms) | The line through two MLPerf Server limits: 2 s for short prompts and 6 s at the 9,400-token mean input of Llama 3.1 405B. (6.0 - 2.0) s / 9,400 = 0.4255 ms, rounded to 0.425 ms. It treats the 2 s limit as sitting at zero input and carries the difference in model size. MLPerf asks 99% of requests to meet its limits; here the limit applies to each request. My pick. | MLCommons inference rules; MLCommons, LLM benchmarks in Inference v5.0 | 1 |
| II.2 | Interactive class: time per output token, ceiling | 200 ms per output token | The Server limit of MLPerf Llama 2 70B. It is loose: newer MLPerf Server limits are 80 ms to 175 ms. A label may declare any tighter limit. | MLCommons inference rules | 1 |
| II.2 | Batch class: completion window, ceiling | 86,400 s (24 h) | The completion window commercial batch APIs state. | Microsoft, Azure OpenAI Service pricing (Batch API) | 1 |
| II.2 | Asynchronous class: completion window, ceiling | 7,200 s (2 h) | Sits between interactive and batch. One large seller prices background work at a 2-hour completion window. | OpenAI, API pricing (background completion windows) | 1 |
| VII.3 | Largest declared clock uncertainty a record may carry | 10,000,000 ns (10 ms) | 0.5% of the 2 s base limit, and reachable with ordinary network time synchronization inside a data center. My pick. | my pick | 3 |
| VII.2 | Time allowed between the Seller's edge and the Buyer's client before the gap counts as evidence against the Seller's timestamp | 1,000,000,000 ns (1 s) | Several times a long intercontinental round trip, so an honest Seller is not charged for the Buyer's network. Without probes, a Seller can hide up to this much lateness at each end of a request, about 2 s in all, plus the upload allowance below. Sound probes measure such a bias directly, for the first token and for the later ones. My pick. | my pick | 3 |
| VII.3 | Extra time allowed between signing a request and its arrival, per declared input token | 10,000 ns per input token (0.01 ms) | A request arrives when its last byte does. At about 4 bytes a token, 0.01 ms a token suits an uplink of 3.2 Mbit/s, so a long prompt on an ordinary connection is not refused. My pick. | my pick | 3 |
| VII.2; VII.4 | Interactive class: wait after a period ends before it is settled | 3,600 s (1 h) | Long enough for an ordinary stream that began at the last moment to finish and be countersigned. The other classes wait for their completion window. My pick. | my pick | 3 |
| V.5 | Most output tokens one record may claim, or one countersignature hold | 1,000,000 output tokens | Without a limit, one false number could exhaust any implementation that looks at each token. Longer work is sent as several requests. My pick. | my pick | 3 |
| V.5; VII.2 | Timing bias: statistic over a window's probes | median over the probes of a window | One slow network path cannot move a median, so an honest Seller is not charged for an outlier. The price is that backdating fewer than half the requests is not seen. My pick. | my pick | 3 |
| VII.2; VII.3 | Smallest timing bias that is applied | 1,000,000 ns (1 ms) | Below this a Meter cannot tell bias from its own error. It is fixed, so a Seller cannot buy room by declaring a worse clock. My pick. | my pick | 3 |
| VII.2; VII.3 | Smallest stream bias that is applied | 100,000,000 ns (100 ms) | The measure takes the largest gap in each answer, so ordinary network jitter is part of it. The floor keeps that jitter from being charged to the Seller. My pick, to be replaced by measured jitter. | my pick | 3 |
| VII.2 | Largest correction the Meter credits to Buyers' receipts (R-9.8), expected cache (R-5.5) or tokens beyond the Seller's log (R-5.4), as a multiple of the probes' own rate | 2 times the rate the probes showed | Loss varies from Buyer to Buyer, so the probes' rate alone would be too tight. Twice that rate bounds what a false receipt can win. My pick. | my pick | 3 |
| VII.2 | Largest excess of the tokens a Seller states over the tokens its published tokenizer gives for the same text, on probes, before it is reported | 10,000 ppm (1%) | Encoding a text again can give a slightly different count than generation did. Above 1% the gap is ten times the acceptance tolerance and deserves an answer. My pick, to be replaced by a measured spread. | my pick | 3 |
| V.5 | Rounding of every printed quantity | 6 decimal places, half to even; 50 significant digits inside square roots | A millionth of a currency unit is below any invoice's precision, and half to even has no drift. My pick. | my pick | 3 |
| II.10 | Latency margin: percentiles reported, 50th and 99th | stated at left | The Constitution says the Schedule fixes the margin, and the Schedule does not list it. The median shows the usual request and the 99th percentile is the one MLPerf constrains. My pick. | my pick; MLCommons loadgen configuration for the 99th | 3 |
| VII.2; X.3 | Acceptance tolerance | 1,000 ppm (0.1%) | Ten times tighter than the 1.0% acceptance tolerance for vehicle chargers, because token counts are discrete and both parties hold the same stream. My pick. | NIST Handbook 44, Section 3.40, T.2.1 (structure only) | 1 |
| X.3 | Maintenance tolerance for Meters in service | 2,000 ppm (0.2%) | Twice acceptance, the most the Constitution allows, and the same 1:2 ratio Handbook 44 uses for vehicle chargers. | NIST Handbook 44, Section 3.40, T.2.1 | 1 |
| VII.2; X.3 | Periods over which one-sided differences are judged: every one on the same side, or their sum above half the acceptance tolerance | 10 periods | If errors fell either way with equal chance, ten in a row on one side would occur about once in 512 runs. The second limb catches a Seller that breaks a run on purpose. Handbook 44 treats errors predominantly in the device user's favor as improper maintenance, and Illinois sets the line at half the tolerance. My pick. | NIST Handbook 44, G-UR.4.1, as applied in 8 Ill. Adm. Code 600.770 | 1 |
| II.4; VI.3 | Input and Cached Input weights by context band: C1 up to 200,000 input tokens, 0.17 and 0.017; C2 above, 0.34 and 0.034 | stated at left | 0.17 is the median of three sellers' published input-to-output price ratios: 0.125 (Google, Gemini 2.5 Pro), 0.167 (OpenAI, GPT-5.5) and 0.20 (Anthropic). Cached input at one tenth of input is the usual list discount. The break at 200,000 tokens and the doubled input price above it follow Google's published list. Google raises its output price there too, by about half. A Served Token has one price at every length, so long input is set against that one price and the weight doubles. My pick. Touchmark's 0.20 and 0.02 is a precedent, not the basis. List prices carry margin as well as cost, so a measured prefill study should replace this. | Google, OpenAI and Anthropic published API price lists, read December 31, 2026 | 1 |
| II.3 | Time a Seller keeps the salts and fingerprints behind a commitment | 90 days after the period settles, or until any dispute over it ends, if later | Covers a quarterly audit. My pick. | my pick | 3 |
| VI.1 | Grade thresholds, floor version 2027.1: MMLU-Pro / GPQA Diamond / IFEval. G1 45% / 28% / 71%; G2 63% / 45% / 79%; G3 80% / 75% / 79% | stated at left | Set below public anchors, so that a faithful deployment of the anchor model clears each threshold on 1,000 items at least 95% of the time. MMLU-Pro and GPQA Diamond: Llama 3.1 8B (48.3 / 31.8) for G1 and Llama 3.1 70B (66.4 / 48.0) for G2. For G3: 82 to 90 on MMLU-Pro among 2025 reasoning models, and 79.2 on GPQA Diamond for DeepSeek V3.1 Terminus. IFEval: makers report the average of four scores (80.4 for 8B, 87.5 for 70B), and a count of items passed needs one of them, prompt-level strict. For 8B a third party measured 73.4 and 76.2 on it in two runs, and the lower sets G1. That run has 541 items, so 73.4 carries a standard error of 1.9 points. If the true score were one error lower, the model would clear 71% about 64% of the time. For 70B no such score was found: 81.9 is inferred, by taking off the 5.6 points that separate the two measures in the lower 8B run. G3 repeats G2's IFEval threshold. My pick, to be replaced by the first reference runs. | Meta, Llama 3.3 model card; DeepSeek-V3.2 report, Table 2; Artificial Analysis, as listed by OpenRouter; Llama 3.1 evaluation details (the IFEval average); Hugging Face, Llama-3.1-8B-Instruct discussion 118 (the four scores) | 2 |
| V.5; VI.1 | How each suite is asked and scored in the open: items, prompt, output limit, scoring | see Section 6.2  | Two Meters that ask differently get different scores, and a verdict moves money. MMLU-Pro and GPQA Diamond follow the setting behind their anchors (five examples and none, both with reasoning). IFEval uses the one of its four scores that gives each item a pass or a fail. The output limit leaves room for a reasoning model. My pick. | Llama 3.1 evaluation details; MMLU-Pro repository; IFEval paper, arXiv 2311.07911; my pick for the output limit and the wording of the prompts | 2 |
| IV.1; VI.1 | Smallest share of the reference run's score, on the same items, that a Deployment must keep on every suite | 990,000 ppm (99%) | MLPerf's accuracy gate. A Grade threshold alone would let a strong model be degraded down to the threshold unseen. | MLCommons inference rules | 1 |
| IV.1; VI.1 | Reference runs behind one reference score | 4 runs on the same items | One run is a sample too. With one, a faithful Deployment is flagged in up to about 12% of windows, and with four in up to about 4% (scripts/false_alarms.py). The number is fixed, so that no one runs until the mean suits. My pick. | my pick; simulation | 3 |
| VI.2 | Longest life of a registry entry | 366 days | A floor version may be used for 12 months, and no entry should outlast the test behind it. My pick. | my pick | 3 |
| I.1 | Material Change: smallest relative movement in any suite score | 10,000 ppm (1%) relative | The complement of the 99% fidelity gate. | MLCommons inference rules | 1 |
| I.1 | Material Change: smallest relative movement in the 99th percentile of time to first token or time per output token | 50,000 ppm (5%) relative | Large enough to sit above ordinary daily variation, small enough to catch a change of hardware or batching. My pick, to be replaced by measured session drift. | my pick | 3 |
| VI.4 | Reference tokenizer SVT-RT1: size of one reference token in English | 4 UTF-8 bytes of English | A convention that keeps one reference token close to one token of common English tokenizers. Its size cancels in any comparison, so it favors no model. My pick. | my pick | 3 |
| VI.4 | Language bands and their divisors | Table A.3 | Measured, not chosen: the median byte length of the same text in each band's languages, relative to English, times 4. | Universal Declaration of Human Rights, npm udhr 6.0.0; data/udhr_bytes.json | 1 |
| VI.4 | Corpus on which a tokenizer's factor is measured | npm udhr 6.0.0 (the translations listed for each band in data/udhr_bytes.json) | One named corpus gives one factor per tokenizer and band, whoever measures it. It is the text that set the divisors, so the two cannot disagree. It is short and formal, so a longer corpus of ordinary text should replace it. My pick. | Universal Declaration of Human Rights, npm udhr 6.0.0, as prepared by scripts/measure_bands.py; my pick | 3 |
| IV.1; X.1 | Smallest share of a Deployment's requests that are probes | 10,000 ppm (1%) of requests | The rate pre-registered for the grade and probe pilot. | Goodput Is Not a Unit of Account, pre-registered studies | 3 |
| X.1 | Smallest sample on which a floor verdict may be given | 1,000 distinct items per suite per window | At 1,000 distinct items a shortfall of 3.8 to 4.7 points is found with 80% power, depending on the threshold. Smaller shortfalls need more items. Some public suites are smaller than this, so the sealed pool must extend them. My pick. | my pick; exact binomial power | 3 |
| V.6; X.1 | Most items a Meter may register for a window | 10,000 items per suite per window | A Meter that registers more items than it will ever send never gives a verdict. Ten times the minimum leaves room for a finer test. My pick. | my pick | 3 |
| V.6; X.1 | Longest probe window | 31 days | A window stays open until its registered items are scored, so a slow one must end somewhere. A month also fits the usual billing period. My pick. | my pick | 3 |
| V.6; VII.2 | Time a Meter has to publish a probe result after its window ends | 7 days | A result that never comes would hold up every refund of a Seller. A week is enough to score the last answers. My pick. | my pick | 3 |
| III.7; VII.4 | Latest settlement of a period, and payment of its refund, after the period ends | 45 days | A probe window can run 31 days past the period, and its result can take 7 more. A week is left to settle and pay. My pick. | my pick | 3 |
| III.7; VII.4 | Latest arrival of a record or countersignature that reopens a settled period, after the period ends | 38 days | Leaves 7 days to settle again before the 45 days are over. My pick. | my pick | 3 |
| X.1 | Quantile for the floor verdict: one-sided, 5% across three suites | 2.128045234184984 standard normal quantile | 5% is the largest share of unchanged days the pilot allows to be flagged. Divided by three suites, each gets 1.67%. The chance is for one window. Over 30 daily windows a Deployment exactly on its floor is flagged at least once about 79% of the time. | Goodput Is Not a Unit of Account, pre-registered studies | 3 |
| II.3 | Reasoning Token commitment: leaves opened at random on audit | 32 leaves per audited request, or all if fewer | If 10% of the leaves hold something other than a row of the embedding table, 32 openings find one with 96.6% probability. It does not find leaves that hold real rows the model never generated. My pick. | my pick; exact binomial | 3 |
| IV.1 | Indistinguishability test: sample size | 2,000 samples, half of them probes | A classifier guessing at chance then has a 95% upper bound of 52.2%, clear of the 55% limit. My pick. | my pick | 3 |
| IV.1 | Indistinguishability test: largest upper bound on a classifier's accuracy at telling probes from traffic | 550,000 ppm (55%) | 50% is a coin toss. At 55% on balanced samples, a Seller that spares everything its best classifier might call a probe can degrade at most about 10% of live traffic unseen. My pick. | my pick | 3 |
| IV.1; V.6 | Indistinguishability test: smallest accuracy of the same classifier on probes that carry a mark | 950,000 ppm (95%) | A classifier that cannot find a marked probe proves nothing by missing an unmarked one. My pick. | my pick | 3 |
| V.5; VI.1 | Largest gap between the reference score on sealed items and on the public suite | 10,000 ppm (1 point) | Sealed items that are harder or easier than the public ones move the Grade. One point is about the standard error of four runs of 1,000 items. My pick. | my pick | 3 |
| X.1 | A2: outputs checked by verifiable computation | 300 outputs per window, with no failure | With no failure in 300, the share of outputs from other weights is below 1.0% at 95% confidence, since 0.99^300 is about 0.05. My pick. | my pick; exact binomial | 3 |
| IV.2 | Gaming test: smallest sample per arm | 867 items per arm | Finds a 5-point gap, 95% against 90%, with 94.9% power per run, and so 90% power over the two runs a finding needs, at a 1% false-positive rate per run. By the two-proportion formula. My pick. | my pick; two-proportion sample-size formula | 3 |
| IV.2 | Gaming test: critical value, a one-sided 1% false-positive rate per run | 2.3263478740408408 standard normal quantile | The penalty is 12 months without a Grade, so the test is strict, and a finding needs two independent runs: 1 in 10,000 if the runs are independent. My pick. | my pick | 3 |
| IV.2 | Gaming test: flagged runs a finding needs | 2 consecutive independent runs | Takes the chance of a false finding from 1 in 100 to 1 in 10,000. My pick. | my pick | 3 |
| IV.1 | Published floor of the performance bond | 10000.000000 USD, or its equivalent in the contract's currency | Keeps refunds funded for a new Seller whose trailing billings are near zero, at a level a small Seller can post. My pick. | my pick | 3 |
| IX.3 | Minimum inputs to an Index print: 10 inputs with different evidence, 3 unaffiliated Sellers, 3 unaffiliated Buyers, every Seller and every Buyer below 50% of volume | stated at left | Three is the fewest Sellers with which no one of them can see the others' prices by subtraction from a published aggregate. Keeping every share below half keeps one party's trades from setting the median alone. My pick. | my pick | 3 |
| II.5 | Reference Rating panel, 2027: Llama 3.1 8B, Llama 3.1 405B, gpt-oss-120b, DeepSeek-R1 | stated at left | Open weights from three makers, all with MLPerf reference implementations, spanning 8 billion to 671 billion parameters, dense and mixture-of-experts. My pick. | MLCommons inference rules | 1 |
| II.5 | Reference Rating shapes: 8,192 in and 256 out (compute-bound); 256 in and 2,048 out (memory-bound) | stated at left | Prefill is limited mainly by arithmetic and decode mainly by memory bandwidth, so the pair spans both limits on every panel model. My pick. | my pick | 3 |
| II.5 | Reference Rating: shortest measurement at each offered load | 600 s at each offered load | Ten minutes, long enough for hundreds of requests of the longest shape on a small device. My pick. | my pick | 3 |
| II.5 | Reference Rating panel: longest time between rotations | 12 months | The paper commits to an annual rotation. | Goodput Is Not a Unit of Account, open problem 7 | 3 |
| II.7 | Attainment goal used when converting to DistServe-style goodput, where the other party states none | 900,000 ppm (90%) | The example goal in the DistServe paper. | Zhong et al., DistServe, OSDI 2024 | 2 |
| XI.1 | Longest validity of a signing key | 366 days | The short end of the one to three years NIST suggests for private signature keys, with one day of slack for leap years. | NIST SP 800-57 Part 1 Rev. 5, Table 1 | 1 |
| III.11 | Retention period for audit material that holds Buyer content | 30 days after the period settles, or until any dispute or appeal over it ends, if later | One monthly settlement cycle. An open dispute or appeal extends it, because deleting evidence mid-dispute would harm the party it supports. Signed records hold no content and follow the five-year rule. My pick. | my pick | 3 |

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
| 3 | [The Missing Meter, Appendix A](https://themissingmeter.org/downloads/The_Missing_Meter.pdf) ([site](https://themissingmeter.org)) | First draft of the unit; basis of Article II, Sections 8 to 10 and 12, and so of Sections 11, 12 and 14 here |
| 3 | [The Mismatch Tax v1.2](https://www.sidney.fyi/papers/the-mismatch-tax.pdf) | Basis of Article II, Section 11, and so of the layers in Section 13 |
| 3 | [The Denominator Problem](https://www.sidney.fyi/papers/the-denominator-problem.pdf) | Fixed charges in Section 11; forecasting in Section 23 |
| 3 | [The Oversight Tax](https://www.sidney.fyi/papers/01-the-oversight-tax-positioning.pdf) and its methods paper, [The Meter and the Brake](https://www.sidney.fyi/papers/02-reckon-methodology-and-results.pdf) | Cost of a directing model in Section 11 |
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
| 2 | [Babbage Research, The GPU Hour Is the Wrong Unit of Compute](https://www.babbageindex.com/research/gpu-hour-wrong-unit), October 3, 2026. The publisher sells compute price indices | Use and limits of a rating in Section 15 |
| 2 | [Intelligence per Watt, Saad-Falcon, Narayan et al.](https://arxiv.org/abs/2511.07885v7), version 7, October 2026, with its [open-source harness](https://github.com/HazyResearch/intelligence-per-watt) | Loss from quantization in Section 23; plan for energy in Section 21 |
| 2 | [Joules-to-GDP, Zeinali, Saad-Falcon, Narayan et al.](https://arxiv.org/abs/2610.30858v2), version 2, November 2026 | Plan for energy in Section 21 |
| 2 | [CoIn, Sun et al.](https://arxiv.org/pdf/2505.13778) | Reasoning Token commitment |
| 2 | [TOPLOC, ICML 2025](https://proceedings.mlr.press/v267/ong25a.html) | Evidence for A2 |
| 2 | [DistServe, OSDI 2024](https://arxiv.org/pdf/2401.09670) | Goodput definition and 90% goal |
| 1 | E. B. Wilson, Journal of the American Statistical Association 22 (1927) | Wilson interval |

---

## Appendix C. Report and vector formats

This appendix is part of R-1.2 and R-18.2.

### C.1 The reconciliation report

Members are those of the `reconciliation-report` schema.

- **`inputs`.** `terms` and `key_list` are the SHA-256 of each document's canonical form, the key list without any entry that has none (R-9.24). Each log's digest is taken so that line order cannot matter: hash every document's canonical form, sort the lowercase hex digests, and hash the canonical JSON array of them. A repeated line appears twice. Lines that were left out of the settlement are in the digest too, except those that were dropped as no document.
- **`requests`.** One row per request in the report, excluded ones included, sorted by `request_id` in code point order. An excluded row has `claimed` as its records claimed, summed over conflicting records, and zero elsewhere. A record claims nothing, in tokens or gross charge, unless `output_tokens`, `input_tokens` and `cached_input_tokens` are non-negative integers, `output_tokens` is at most 1,000,000, and `reasoning` is null or holds such a `count`. Cached input above the input is priced as equal to it. Only the records of this period are summed. A request countersigned and not recorded has a row with `claimed` zero.
- **`counts`, `outcomes`.** Sums over those rows. `outcomes` follows the governing count. Tokens of an excluded record, as claimed, and tokens countersigned on an unrecorded request, have the outcome `RECORD_EXCLUDED`. The Meter's count is always computed, also when it does not govern.
- **`findings`.** Objects of `request_id` and `code`, sorted by both. A finding on the whole period has an empty `request_id` and appears once.
- **`assurance_supported`.** Every level supported, sorted. `A0` is always present. It uses the Deployment's probe results for the label's Grade and floor version that have a verdict and whose window holds at least one usable request. Levels above A0 need such a window for every usable request, and no `fail` among them.
- **Probe results.** One for another Seller is ignored. One for another Deployment of this Seller serves R-6.11 only. Each is signed by the Meter it names, which need not be the Meter of the settlement.
- **`issued_at`.** The `settled_at` of the terms.
- **Arrival of an excluded request.** The earliest readable `received_at` among its records of this period, or the first receipt time of an unrecorded request. Only R-11.8 uses it.
- **Cost of useful work.** It uses the governing count's outcomes and delivery times. The curve re-tests those same times against scaled limits. `share_tested` is zero when no probe result counts. When a record claims no output, its served share is 1.
- **`charged`.** The amount charged, or the gross charge when the terms state none.
- **Output.** Each command prints one line of canonical JSON and one newline.
- **`count --json`** prints an object with `counts` and `outcomes` from the report.

### C.2 Finding codes

| Code | Raised when |
| --- | --- |
| `SELLER_RECORD_INVALID` | A record fails R-9.1 on its own content |
| `REQUEST_NOT_AUTHORIZED` | The record holds no request validly signed by the Buyer, countersigned or not |
| `CONFLICTING_SELLER_RECORDS`, `CONFLICTING_BUYER_RECORDS` | Different documents share a request ID (R-8.12) |
| `SELLER_RECORD_MISSING` | A countersignature has no record with its request ID (R-8.3) |
| `COUNTERSIGNATURE_INVALID` | A countersignature fails its schema, signature, contract, clock or order, is dated before its last receipt or after `settled_at`, or follows another version than the label |
| `RECORD_DIGEST_MISMATCH` | A countersignature names another digest (Section 8.2) |
| `RECEIPT_CONTRADICTS_RECORD` | The Buyer's count and the reconstruction differ on a countersigned request (R-9.8) |
| `TOKENS_NOT_LOGGED` | The Buyer countersigned more tokens than a usable record claims (R-5.4) |
| `TOKEN_COUNT_INFLATED` | On probes, the Seller stated over 1% more tokens than a recount gives (R-2.8). On the whole period |
| `MATERIAL_CHANGE_LATE` | A Material Change of the label's Deployment was announced at or after it took effect (R-6.4). On the whole period |
| `NO_PROBE_EVIDENCE` | A usable request lies outside every sound probe window (R-9.8) |
| `REASONING_AUDIT_FAILED` | A probe result lists a failed audit for a usable request, whether or not its record holds a commitment (R-4.5) |
| `CACHE_MISREPORTED`, `CACHE_CORRECTED`, `CACHE_DISPUTED` | R-5.5 |
| `ASSURANCE_NOT_SUPPORTED` | There is a usable request, and the label claims a level its probes do not support (R-10.13) |
| `KEY_UNUSABLE` | The key list holds an entry that R-9.24 uses only in part or not at all. On the whole period |
| `PROBE_RESULT_UNUSABLE` | The probe log holds a line that is neither usable nor left out (R-9.25). On the whole period |
| `MATERIAL_CHANGE_UNUSABLE` | The notice log holds a document that R-6.4 does not use. On the whole period |
| `PROBE_RESULT_LEFT_OUT` | A probe result follows another version than the label (R-9.25). On the whole period |
| `LINE_UNPLACED` | A line of the Seller's log names this contract, and no request or no time (Section 9). On the whole period |
| `PROBE_WINDOW_UNFINISHED` | A window of the label's Deployment overlaps the period, has no verdict, and ended for another reason than `complete` (R-10.1). On the whole period |
| `ONE_SIDED_DIFFERENCES` | R-9.15 |

Countersignatures are judged first and on their own, so a conflict or fault in them is reported whatever became of the record. An excluded record raises one code: a conflict first, then `SELLER_RECORD_INVALID`, then `REQUEST_NOT_AUTHORIZED`. A document left out of the settlement raises none. R-9.23 lists what stops a settlement.

### C.3 Vectors

Each file in `vectors/` holds `section`, `spec_version` and `vectors`. A vector has `id`, `title`, the `rules` it tests, `op`, `input` and `expect`.

- `expect` is compared member by member: an object must have at least the members shown, and an array must have the same length with each element compared the same way. Other values must be equal.
- `{"error": true}` means that the input must be refused. `reference_message` is part of the reference implementation's message and binds no one.
- `"ok"` means that the input must be accepted.
- For `reconcile`, `codes` is the list of finding codes in report order, and `report_digest` is the SHA-256 of the canonical unsigned report.
- No vector runs the IFEval check of Section 6.2, because its files are not in this repository.
- Each operation applies the rules its vector cites. Inputs are named as in this text and the schemas.

<!-- BEGIN GENERATED: operations (python scripts/build_docs.py) -->
| `op` | Members of `input` | Result when accepted |
| --- | --- | --- |
| `settle_again` | `first`, `again` | The report when a period is settled again (R-9.22). `first` is the bundle first settled, and for a third settlement it holds the two logs of the second. `again` holds the new `settled_at`, `seller_log`, `buyer_log` and `keys` |
| `classify` | `received_at`, `input_tokens`, `deliveries`, `claimed`, `reasoning_count`, `service_class`, `limits`, `qualified`, `above_floor` | The outcome of each token, in order (Section 2) |
| `reconcile` | `terms`, `notice_log`, `seller_log`, `buyer_log`, `probe_log`, `keys` | The report, plus `codes` and `report_digest` |
| `cuw` | `bundle`, `declaration`, `task_results` | The figure |
| `compare` | `a`, `b` | `same_model`, `assurance_level`, `rankings_differ`, `provenance`, and `governing_unit`: `served_token` or `compliant_task`. `cheaper_by_served_token`, `cheaper_by_compliant_task` and `governing` are `a`, `b`, `tie`, or null when a figure has no such cost (Section 12) |
| `validate` | the document or object itself | `ok` |
| `parse` | `text` | The parsed value |
| `suite_prompt` | `suite`, `category`, `question`, `options`, `examples` | `prompt`, and its `sha256` in UTF-8 (R-6.12) |
| `suite_choice` | `suite`, `answer` | The letter, or null (R-6.12) |
| `log` | `text` | `documents`: lines of a log in JSON Lines that are not dropped (Section 9). `digest`: the digest of the log in a report |
| `canonicalize` | `json` | The canonical form and its SHA-256 |
| `verify_signature` | `document`, `key_list`, `role` | `ok` |
| `check_key_list` | the document or object itself | `ok` (R-8.2, R-20.2, R-20.3) |
| `check_label` | the document or object itself | `ok` (R-3.1, R-5.3, R-6.8) |
| `deployment_id` | the document or object itself | The identifier |
| `input_equivalents` | `input_tokens`, `cached` | Served Token equivalents |
| `bond` | `trailing_90_day_billings` | The bond required |
| `round` | `numerator`, `denominator` | numerator / denominator, rounded by R-9.18 |
| `reasoning` | `tokens`, `open`, `embedding_rows` | The root, the path of leaf `open`, and whether it opens with the right count and with one more |
| `qualification` | `grade`, `scores` | True or false |
| `floor_verdict` | the document or object itself | `pass`, `fail` or `insufficient` |
| `probe_rate` | `probes`, `requests` | True or false |
| `blind_test` | `correct`, `samples` | Accuracy, its two bounds, and whether the set may be used |
| `gaming` | `runs` | z and flag of each run, and the finding |
| `assurance` | `claim`, `verified_integrity`, `label`, `probe_results` | The levels supported, and whether the claim is allowed |
| `floor_current` | `published`, `on`, `existing_contract` | True or false (R-6.8) |
| `material` | `changed`, `before`, `after` | True or false (R-6.3) |
| `material_change` | the document or object itself | `ok` |
| `incident` | the document or object itself | `ok` |
| `change` | `kind`, `version`, `changelog`, `proposed`, `adopted`, `effective`, `narrows_buyer_right`, `expires`, `votes_for`, `seats`, `reasons` | `ok` |
| `consultation` | `before`, `after` | True when one is needed (R-22.2) |
| `parameter_log` | `log`, `head` | `ok` |
| `conform` | the document or object itself | `ok` |
| `settleable` | `report`, `key_list`, `register` | `ok` |
| `reference_tokens` | `text`, `band` | SVT-RT1 tokens |
| `tokenizer_factor` | `band`, `corpus` | Reference tokens per raw token |
| `tokens_per_task` | `suites` | *k* of R-12.5 |
| `capacity_yield` | `served_tokens`, `seconds`, `units`, `accelerators_per_unit` | Served Tokens per unit-hour and per accelerator-hour |
| `goodput` | `loads`, `seconds`, `attainment_ppm`, `measure` | The conversion of R-16.1 |
| `rating` | the document or object itself | True when complete (R-15.1) |
| `index` | `inputs`, `register` | The print's price, mix and inputs used |
| `input_price` | `label_price`, `charged`, `refund`, `additional_charge`, `net_charge` | The price of R-17.11 |
| `loss` | the document or object itself | The four layers and the combined rate |
| `weakest` | a list of labels | One label |
| `within_tolerance` | `count`, `reference`, `tolerance_ppm` | True or false |
<!-- END GENERATED: operations -->
