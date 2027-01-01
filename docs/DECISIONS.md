# Decisions

Choices made while writing v1.0, with what was traded away. The choices fixed before drafting (JSON with RFC 8785, Ed25519, RFC 3339 nanoseconds, Python, Markdown, JSON Schema 2020-12) were kept as given. Nothing better was found for this scope.

Each entry says whether the choice follows from a **constraint** (the Constitution, arithmetic) or is a **convention** that comment can change.

## D1. Count token by token, not request by request

**Constraint.** An earlier Reckon Research draft (November 2026) counted a request in full or not at all. The Constitution defines the unit per token: "a token that exceeds those limits ... is not a Served Token" (Article II, Section 1). The Constitution controls, so v1.0 counts tokens.

| Option | For | Against |
| --- | --- | --- |
| Per token (chosen) | Matches the Constitution. A stall costs what it delayed | Needs a time for each token or group |
| Per request | Two timestamps are enough | One late token voids a long answer, or none does |

## D2. A late first token fails the whole request

**Convention.** If it failed one token, the TTFT limit would cost a Seller almost nothing to miss. The price of this rule is a cliff: 1 ms decides the whole response. Comment is invited on a graded alternative.

The same rule can be turned around: one early token starts the schedule and saves an answer that comes late. A token the Seller inserts is barred (R-2.8). One the model generated, followed by a long pause, is not. A limit on the time of the whole answer would close that gap, and is the likeliest change for v1.1.

## D3. Each later token has a due time, and gaps are not tested

**Constraint, in effect.** Testing gaps would penalize systems that send tokens in groups, which depends on architecture (Article VI, Section 5). The schedule `(i - 1) × TPOT` after the first token does not. A Seller that runs ahead may then pause without losing tokens. That is intended, because a token on time is on time.

## D4. Exact limits, capped uncertainty

**Convention.** A limit is not widened by measurement uncertainty. Widening would reward a worse clock. Narrowing would charge an honest Seller for physics. Records above 10 ms of uncertainty are refused.

## D5. The Buyer signs requests, not only receipts

**Convention.** The Constitution requires a countersigned record. With receipts alone, a Buyer could withhold one to avoid paying, and a Seller could invent requests. A signed request closes both gaps with one more signature per request. A record without the signed request is excluded before counting, countersigned or not, so an invented request cannot hide inside the tolerance. The time of the signature also bounds the arrival time the Seller may record.

## D6. Input is charged in proportion to served output

**Constraint on direction, convention on form.** Article III, Section 1 bars billing for what did not arrive within the limits. Proportion has no cliff. Charging all input once one token is served would reward a Seller for serving one token.

## D7. Cache misreporting is a finding on the record, not on an output token

The build brief lists it among the grounds on which a token fails. The token it misprices is an input token, and the output is unaffected, so v1.0 corrects the input charge and leaves the output served. One proven misreport opens the rest of the period to correction, up to twice the share of cached input that the probes found missing.

## D8. A reference tokenizer with no vocabulary

| Option | For | Against |
| --- | --- | --- |
| Bytes over a measured divisor (chosen) | Favors no model maker. Applied from one line of text. Cannot be retired by its owner | Coarser than a real tokenizer. Code has no band |
| A published vocabulary, such as o200k_base | Close to one maker's billing | Its maker's models gain by design |

## D9. Within tolerance, a known shortfall is not refunded

Article VII, Section 2 lets the Seller's record govern within tolerance. Article III, Section 7 says no undelivered Served Token goes unrefunded. v1.0 reads them together: the tolerance decides whether a shortfall is established at all. To stop a Seller from living inside the tolerance, R-9.15 reports one-sided differences. Section 9 of the Specification states this reading beside the rule. **It should be confirmed in comment on the Constitution.**

## D10. Equal distance from the reconstruction splits the cost

**Gap in the Constitution.** It names the party that lies further off and is silent on a tie.

## D11. Input weights from list prices

**Convention, and the weakest number in the table.** List prices include margin and strategy. They are public, and a prefill cost study on several classes of silicon does not exist yet. Weights from one vendor's hardware would breach neutrality. Replace them when that study exists.

## D12. Ten schemas were asked for, and fifteen document schemas are here

Reconciling needs the key list and the settlement terms. A valid figure needs its declaration on file before the window opens. Rules that no record can prove need a conformance statement. Whether each answer was right is known only after the window, so task results are a document of their own. Each of the five is a document a third party must read to reproduce a result.

## D13. `computed`, `schema` and `declared` rules

A vector cannot prove that a key sits in a hardware module. Marking such rules `declared`, and testing only that the declaration is complete, states plainly what the test suite does and does not show.

## D14. A3 does not require A2

A2 is defined for open weights only (Article X, Section 1). Requiring it for A3 would bar every closed model from the top level.

## D15. Python only, no second implementation

Two implementations would test the text better than one. A second one written by the same author would share its misreadings. The offer stands for anyone who writes one: a differing report is a defect in the text (Section 24). During review, an independent reader wrote a clean-room version from the text alone. Every ambiguity it found is now settled in Section 9, Section 11 and Appendix C.

## D16. No allowance for hidden reasoning in the first-token limit

**Open for comment.** A model that reasons unseen before it answers can miss a limit that a streaming model meets. Adding one TPOT per committed Reasoning Token would treat the two alike. It would also let a Seller loosen its own deadline by committing to more tokens. v1.0 keeps the simple limit and states the effect in Section 3.

## D17. Probes decide between the two logs

**Constraint on the inputs, convention on the rule.** Article VII, Section 2 names timestamps, delivery logs and probes. Each log is its owner's word. An early version followed the Buyer's receipts, so a Buyer could void a bill by signing an empty one.

| Option | Who can cheat |
| --- | --- |
| The Buyer's log wins | Any Buyer, at once |
| The Seller's log wins | Any Seller, at once |
| Probes decide (chosen) | A Seller that can single out one Buyer and spare the probes. A Buyer, up to twice the loss the probes saw. Where no sound probe window holds the traffic, any Buyer, in full |

Why twice: loss varies from Buyer to Buyer, so a cap at the probes' own rate would turn away honest claims. A higher multiple pays more for a false receipt. When the probes lost nothing, a false receipt wins nothing. Two is my pick and is open for comment.

The chosen rule leaves an honest Buyer exposed to a loss that no probe shares. Signed acknowledgments during the stream would close that gap, at the cost of a protocol change. That is the leading candidate for v1.1.

## D18. Requests are weighted in the interval

**Constraint.** Counting requests of unequal length as equal trials gives intervals that are too narrow. In the reviewer's simulation, coverage fell from 95% to 77% and below. The effective number of trials corrects for length.

## D19. Energy fields are optional, not barred

The Constitution sets when the duty to disclose begins. It does not forbid disclosing early.

## D20. A failed Deployment suspends the Seller from the Grade

**Constraint.** Article VII, Section 6 says "a Seller that fails a quality audit is suspended from its Grade". An earlier draft suspended the one Deployment that failed. That is milder, and it is not what the Constitution says. The cost falls on honest Deployments of the same Seller, each of which must requalify. A narrower rule needs an amendment to the Constitution.

## D21. Completion windows do not scale with prompt length

**Convention.** Article VII, Section 3 says latency "shall scale with declared prompt length". The first-token limit does. A window of 2 or 24 hours would have to grow by seconds, which no one could notice, and would add a parameter. If comment reads the Article as covering every limit, a per-token term in the window is the fix.

## D22. Small shortfalls are credited first

**Convention.** Receipts can ask for more than the limit allows. Sharing the limit in proportion would pay part of every false claim. Taking the largest first would reward the boldest. Loss in a network is usually spread thin, so the smallest go first.

## D23. A key's owner is bound until it publishes the loss

**Convention.** A thief can date a document back, so the true cut-off is when control was lost. Only the owner knows that, and the owner gains by naming an early date: a Buyer could void its bill. v1.0 voids documents from the published revocation at once, and from the stated loss only when a dispute panel finds it proved.

| Option | Who can cheat |
| --- | --- |
| Void from the owner's stated date | Any owner, against its own debts |
| Void from publication only | A thief, with documents dated back |
| Publication at once, the earlier date once proved (chosen) | A thief, until the panel decides |

## D24. Tokens left out of the log

**Convention.** A Seller that leaves late tokens out of its log looks faster than it is. The Buyer's receipt shows the gap, and a Buyer could invent one. So the gap is always reported, and it changes the input charge only as far as probes show that the Seller logs too few. Section 11 uses the governing count, so on a request with the finding `TOKENS_NOT_LOGGED` its compliance rate may be too high.

## D25. The first transit bound includes upload time

**Convention.** A long prompt takes time to send. Without the 0.01 ms per token, a Seller would have to refuse honest requests from slow connections.

## D26. A Meter pays for its tests through consenting Buyers

**Decided by the interim steward, January 1, 2027. Open for comment until March 6, 2027.** Article V, Section 1 says no Meter Operator shall "sell, buy or broker the capacity it measures". Article IV, Section 1 tells Sellers to admit unmarked probes. A probe costs something, and a probe marked as free is marked.

*Capacity* means capacity acquired to use, hold or resell. It does not mean the cost of a test. The three verbs of the Article name a trader's acts, and its heading is Independence. The harm it bars is a Meter with a position in what it grades. A probe leaves no such position: it is spent when it is answered.

| Option | Fidelity 35 | Independence 30 | Works on day one 20 | Small entrants 15 | Total |
| --- | --- | --- | --- | --- | --- |
| "Buy" covers probes too | Fails: no unmarked probe could then exist | | | | Out |
| The Meter buys probes in its own name | 2 | 2 | 5 | 4 | 58 |
| The Meter repays a consenting Buyer, at cost (chosen) | 5 | 5 | 4 | 4 | 93 |

The limits that keep it narrow: the Meter holds no contract with the Seller, repays no more than the Buyer was charged, and resells nothing. Probe tokens never enter the Index. The criteria are in D37.

## D27. A broken answer carries no input charge

**Convention.** When an answer breaks off, the Buyer asks again and pays for the input again. v1.0 charges only the tokens served. The Seller states why an answer ended, so a dishonest one can write `stop`. Buyers see that the answer is broken, and the record is signed.

## D28. "More than one party" approves a change

**Decided by the interim steward, January 1, 2027. Open for comment until March 6, 2027.** Article XI, Section 4 wants approval "by more than one party". An earlier draft asked for two people and let both work for the Meter. One employer can direct both, so for the changes that matter that is one party.

| Option | Fidelity 35 | Independence 30 | Works on day one 20 | Small entrants 15 | Total |
| --- | --- | --- | --- | --- | --- |
| Two people, any organization | 3 | 2 | 5 | 5 | 68 |
| Two organizations for every change | 5 | 5 | 2 | 1 | 76 |
| Two people, and one from outside where a result can change (chosen) | 5 | 5 | 4 | 3 | 90 |

An office rule needs two people. A change to a probe, a tolerance or the harness needs an outsider, because it can move money. R-18.5 states the line, and the log shows who stood on which side of it.

## D29. One way to ask and score each suite

**Convention.** A count of items passed needs one pass or fail per item. IFEval has four scores, and the figures that model makers publish average them. Prompt-level strict judges a whole item, by the suite's stricter check, so the thresholds are set on it: 71% for G1 and 79% for G2 and G3. An earlier draft compared the published averages (80.4 and 87.5) with item counts. A faithful Llama 3.1 8B would have failed G1.

The G2 value rests on an inferred anchor (Table A.2). The first reference runs should replace it.

## D30. The Buyer signs the price

**Convention.** A label carries its own date, and that is the Seller's word. Without more, a Seller could put a dearer label in the settlement terms than the Buyer agreed to, and only the Buyer's own check would show it. So each signed request carries the digest of the label. It costs 64 characters per request. The Buyer's client has to fetch the label once. A Seller that changes its label closes the period first.

## D31. Open tests have public wording, probes do not

**Constraint.** A qualification has to give the same score whoever runs it, so its prompt is fixed to the byte. An earlier draft fixed the prompt of probes too. Every probe then held the same sentence, and a one-line filter could find them all, which Article IV, Section 1 and Article X, Section 1 rule out. So a probe's wording is sealed before the window and published afterwards. The same draft called an open test of a rented unit "A1". It is A0 with its evidence attached.

## D32. Only the contract's own papers can stop a settlement

**Constraint.** Article III, Section 7 and Article VII, Section 4 make refunds automatic. Earlier drafts stopped the settlement on a faulty probe result or a faulty notice, which let one party, or one Meter's mistake, hold up every refund. Now only the terms, the label and the key list can stop it. Everything else is used, or ignored and reported.

| Choice | Who can abuse it |
| --- | --- |
| A faulty document stops the settlement | The party that wrote it, to avoid a refund |
| It is ignored in silence | A Meter, to hide a failed probe |
| It is ignored and reported, with its log's digest in the report (chosen) | A Meter still, but in the open |

## D33. What came from The Missing Meter and The Mismatch Tax

[The Missing Meter](https://themissingmeter.org/downloads/The_Missing_Meter.pdf), Appendix A, is the first draft of this unit. Its rules reached this Specification through Article II of the Constitution. [The Mismatch Tax](https://www.sidney.fyi/papers/the-mismatch-tax.pdf) did the same for the accounting of loss. That paper counts configuration loss inside utilization. The Constitution makes it a layer of its own, and so there are four here.

| The Missing Meter, Appendix A | Here |
| --- | --- |
| *C* = *S* / *W*, with failed and retried requests in *S* (A.3) | Kept: R-11.1, R-11.2 |
| Different models compare by task, never by token (A.3) | Kept: Section 12 |
| Six conditions of a figure, declared before measurement (A.4, A.5) | Kept: R-11.3, R-11.4, R-11.9 |
| Halves that differ by more than 10% mark a transient (A.4) | Kept: R-11.8 |
| Five provenance labels, and the weakest is inherited (A.6) | Kept: Section 14 |
| Wilson interval, curve over the limits, margin to each limit (A.7) | Kept: R-11.5 to R-11.7 |
| Limits are percentiles over a window (A.2) | **Changed.** Each token is tested on its own (R-3.3), because Article II, Section 2 defines a Served Token one at a time. Percentiles remain in the margins |
| The party names its own limits and quality floor (A.2) | **Changed.** Classes have ceilings, and Grades fix the floor |
| Spend is reported on a reserved-share and a token-share basis (A.10) | **Not carried over.** R-11.1 counts what one contract was charged. How an operator divides the cost of its own shared hardware is left open |
| Window length is stated as a multiple of the 99th-percentile latency (A.4) | **Not carried over.** A figure states its window and its margins, and no ratio is required |
| Joules per compliant token (A.10) | Deferred to v1.1, as the Constitution sets |

The two rows marked not carried over are candidates for v1.1. Comment on them is welcome.

## D34. A fault in a key entry does not void what the key signed

**Convention.** An earlier draft left out every faulty entry and treated what its key had signed as unsigned. A Buyer could then void a bill by spoiling its own entry after the traffic, which D23 set out to prevent.

| Option | Who can cheat |
| --- | --- |
| A faulty entry stops the settlement | Anyone with one bad entry, against every refund |
| A faulty entry voids what its key signed | The owner, against its own debts |
| Use what can be read, and ignore the rest (chosen) | An owner whose publisher lets it withdraw an entry whole |

R-20.6 closes the last row: the publisher may not withdraw or shorten an entry. A settlement cannot check that, because it reads one list. Two published lists show it.

## D35. A second settlement changes only what came late

**Convention.** A record or countersignature that arrives after settlement reopens its period for 38 days. Everything else stays as it was the first time.

| Option | Who can cheat |
| --- | --- |
| Never settle again | A party whose counterpart's document came first, and a Seller loses a stream that outlasted the hour |
| Settle again on everything known by then | A party that holds back one record until a probe result, a suspension or a notice comes out that it likes |
| Settle again with the late records and a newer key list only (chosen) | A Buyer that reads the published loss rate and only then sends a receipt that asks for as much as the limit of R-9.9 allows. It gains at most twice what the probes saw lost, as it could have by guessing. A late `fail` has to be raised in a dispute |

## D36. What came from three later papers

None of the three sets a rule here. Each was read in full on January 1, 2027, and compared with the text.

[The Denominator Problem](https://www.sidney.fyi/papers/the-denominator-problem.pdf) restates Appendix A of The Missing Meter and names six clauses that a contract for delivered work would need (Section 8.3).

| Clause | Here |
| --- | --- |
| Declared service classes | Section 3. Each token is tested on its own, where the paper uses percentiles (D33) |
| A declared quality floor, with the share tested | Section 6 and R-11.9 |
| Spend shown on a reserved-share and a token-share basis | **Not carried over**, as in D33 |
| A window that is stationary | R-11.8. The ratio of window length to 99th-percentile latency is **not carried over**, as in D33 |
| No comparison of token prices across models | Section 12 |
| Measurement not commissioned by the party measured | Section 18 |

The paper proposes a fixed floor with settlement for delivered work above it (Section 8.2). A reservation fee beside the price per Served Token has that form. Training has no denominator in either text.

[The Meter and the Brake](https://www.sidney.fyi/papers/02-reckon-methodology-and-results.pdf) gives a served-token cost in equation (1) that counts all the output tokens of a call when the call's latency is within one target. **This Specification differs:** it tests every token against its own limit (R-3.3), and a late first token fails the whole request (R-3.2). The two can give different counts for the same call. A figure from that equation is not a count of Served Tokens under v1.0.

[The Oversight Tax](https://www.sidney.fyi/papers/01-the-oversight-tax-positioning.pdf) measures what a model spends directing others. The figure is quoted in Section 11 as a caution. It comes from 11 small tasks, one harness and one provider, and the author builds the software it measures.

The two papers' runtime for agents, its budget ledger, loop breaker and security gate, is outside the scope of a unit of account.

## D37. How an open reading is decided, and who pays for qualification

**Criteria.** Where the Constitution leaves a reading open, each option is scored from 0 to 5 on four criteria. An option that contradicts an Article is out, whatever its score. The weights and scores are the steward's judgment.

| Criterion | Weight | Question |
| --- | --- | --- |
| Fidelity | 35 | Does it fit the words of the Article, its heading and its neighbors? |
| Independence | 30 | Does it keep the result out of reach of anyone who gains by it? |
| Works on day one | 20 | Can it run before the charter body is seated? |
| Small entrants | 15 | Can a small Meter, Seller or Buyer meet it? |

The total is the sum of weight times score, over 5.

**Who pays for qualification, the reference run and a Reference Rating.** Decided by the interim steward, January 1, 2027. Open for comment until March 6, 2027.

| Option | Fidelity | Independence | Works on day one | Small entrants | Total |
| --- | --- | --- | --- | --- | --- |
| The Seller pays the Meter | Fails: Article V, Section 1 | | | | Out |
| The Seller pays the charter body, which pays the Meter | 2 | 3 | 0 | 2 | 38 |
| The Buyer that asks pays, always | 5 | 4 | 5 | 3 | 88 |
| The charter body pays from dues, always | 5 | 5 | 0 | 5 | 80 |
| The Buyer until the body is seated, then the body from dues (chosen) | 5 | 5 | 5 | 4 | 97 |

A Seller's fee that passes through the charter body is still a Seller's money paid for a measurement, and rating agencies show where that leads. Dues are equal within a class and do not follow results (Article XIII, Sections 1 and 3). The lot keeps a Seller from shopping for a lenient Meter. Only the first test of a Deployment in each floor version is paid from dues, so nobody can empty the fund by asking again. What it costs: the first Buyer pays for a result that later Buyers read for free. Sharing the fee softens that, and it ends when the body is seated.

## D38. What energy disclosure in version 1.1 has to settle

**Plan, open for comment. No rule in v1.0 depends on it.** Two papers from one Stanford group measured the energy of inference at scale. Both were read on January 1, 2027. Their figures of merit, accuracy per watt or per joule and net value per joule, rank systems. They do not add up across a fleet and cannot be invoiced, so they stand beside the Served Token and do not replace it. Their measurements show where a disclosure rule would fail.

| Question | Evidence | Plan for v1.1 |
| --- | --- | --- |
| What is measured | [Intelligence per Watt](https://arxiv.org/abs/2511.07885v7) reads the accelerator alone on NVIDIA and AMD. [Joules-to-GDP](https://arxiv.org/abs/2610.30858v2) adds processor and memory, and leaves out the facility | The whole rented unit at its power input, as Section 21 already says. Facility overhead is stated apart |
| How well | Software telemetry can be off by 10% to 15% (Intelligence per Watt, Section 3.2) | A disclosure names its instrument and its error. Software readings are labeled as such |
| Per request or per window | With 20 requests at once, two fair ways to divide the same energy changed the rank of 8 of 13 job categories by net value per joule, and the leader by time saved (Joules-to-GDP, Appendix F) | Energy of the window over Served Tokens of the window. No settlement rests on `energy_j` of one request |
| At what load | On one B200, energy per query fell about 12 to 20 times from 1 request at a time to 64 (Intelligence per Watt, Appendix E.9) | The offered load is stated, as for every figure (R-11.9) |
| What work counts | Joules-to-GDP charges the energy of failed and timed-out runs to the work that succeeded | The same: all energy in the numerator, only Served Tokens in the denominator, as for cost (R-11.1) |

The formula would be: joules per thousand Served Tokens = 1,000 × energy of the unit in the window / Served Tokens in the window, by Grade and Service Class, as Article IV, Section 1, item 9 asks.

## D39. The pilot also seeds an 8-bit quantization

**Decided January 1, 2027.** The registered pilot seeds only a 4-bit quantization. That is the easier one to catch. The downgrade a Seller is more likely to make unseen is the smaller one, so the pilot seeds both.

Share of single windows in which at least one suite fails, for a loss of the same size on all three suites, by simulation (`scripts/pilot_power.py`). The first figure has all variance redrawn in each run, the second has half of it fixed by the items.

| Items per suite | Nothing changed | 2.5 points lost | 5 points lost |
| --- | --- | --- | --- |
| 1,000 (the minimum) | 1.9% / 0.1% | 55% / 40% | 99.7% / 100% |
| 2,000 | 1.0% / 0.0% | 81% / 78% | 100% / 100% |
| 3,000 (the 8-bit arm) | 0.5% / 0.0% | 93% / 95% | 100% / 100% |
| 5,000 | 0.3% / 0.0% | 99% / 99.8% | 100% / 100% |

The losses of 2.5 and 5 points are what one study measured for one and two steps down from 16 bits, on average ([Intelligence per Watt](https://arxiv.org/abs/2511.07885v7), Appendix E.5). A given model may lose less, or lose it on one suite only, and is then harder to catch. The detection range of 4.1 to 5.4 points in Section 10 is for one suite alone at 80% power, and so reads higher.

The arm is reported at 1,000 and at 3,000 items. Its test was set before its data, and it stands apart from the registered one, so that neither can rescue the other.
