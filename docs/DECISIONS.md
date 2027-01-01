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

## D3. Each later token has a due time, and gaps are not tested

**Constraint, in effect.** Testing gaps would penalize systems that send tokens in groups, which depends on architecture (Article VI, Section 5). The schedule `(i - 1) × TPOT` after the first token does not. A Seller that runs ahead may then pause without losing tokens. That is intended, because a token on time is on time.

## D4. Exact limits, capped uncertainty

**Convention.** A limit is not widened by measurement uncertainty. Widening would reward a worse clock. Narrowing would charge an honest Seller for physics. Records above 10 ms of uncertainty are refused.

## D5. The Buyer signs requests, not only receipts

**Convention.** The Constitution requires a countersigned record. With receipts alone, a Buyer could withhold one to avoid paying, and a Seller could invent requests. A signed request closes both gaps with one more signature per request.

## D6. Input is charged in proportion to served output

**Constraint on direction, convention on form.** Article III, Section 1 bars billing for what did not arrive within the limits. Proportion has no cliff. Charging all input once one token is served would reward a Seller for serving one token.

## D7. Cache misreporting is a finding on the record, not on an output token

The build brief lists it among the grounds on which a token fails. The token it misprices is an input token, and the output is unaffected, so v1.0 corrects the input charge and leaves the output served. One proven misreport shifts the burden for the rest of the period, because probes see few requests.

## D8. A reference tokenizer with no vocabulary

| Option | For | Against |
| --- | --- | --- |
| Bytes over a measured divisor (chosen) | Favors no model maker. Applied from one line of text. Cannot be retired by its owner | Coarser than a real tokenizer. Code has no band |
| A published vocabulary, such as o200k_base | Close to one maker's billing | Its maker's models gain by design |

## D9. Within tolerance, a known shortfall is not refunded

Article VII, Section 2 lets the Seller's record govern within tolerance. Article III, Section 7 says no undelivered Served Token goes unrefunded. v1.0 reads them together: the tolerance decides whether a shortfall is established at all. To stop a Seller from living inside the tolerance, R-9.12 reports one-sided differences. **This reading should be confirmed in comment on the Constitution.**

## D10. Equal distance from the reconstruction splits the cost

**Gap in the Constitution.** It names the party that lies further off and is silent on a tie.

## D11. Input weights from list prices

**Convention, and the weakest number in the table.** List prices include margin and strategy. They are public, and a prefill cost study on several classes of silicon does not exist yet. Weights from one vendor's hardware would breach neutrality. Replace them when that study exists.

## D12. Ten schemas were asked for, and fourteen are here

Reconciling needs the key list and the settlement terms. A valid figure needs its declaration on file before the window opens. Rules that no record can prove need a conformance statement. Each of the four is a document a third party must read to reproduce a result.

## D13. `computed`, `schema` and `declared` rules

A vector cannot prove that a key sits in a hardware module. Marking such rules `declared`, and testing only that the declaration is complete, states plainly what the test suite does and does not show.

## D14. A3 does not require A2

A2 is defined for open weights only (Article X, Section 1). Requiring it for A3 would bar every closed model from the top level.

## D15. Python only, no second implementation

Two implementations would test the text better than one. A second one written by the same author would share its misreadings. The offer stands for anyone who writes one: a differing report is a defect in the text (Section 24).
