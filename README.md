<p align="center"><img src="assets/hero.svg" alt="The Served Token Specification, version 1.0. The unit of account for AI compute, defined to the token and settled to the cent. Public comment to March 6, 2027." width="100%"></p>

<p align="center">
<a href="https://github.com/reckonresearch/svt-spec/actions/workflows/verify.yml"><img src="https://github.com/reckonresearch/svt-spec/actions/workflows/verify.yml/badge.svg" alt="Verify"></a>
<img src="https://img.shields.io/badge/version-1.0.0-257de0" alt="Version 1.0.0">
<img src="https://img.shields.io/badge/status-public%20comment-f0883e" alt="Status: public comment">
<img src="https://img.shields.io/badge/comments%20close-2027--03--06-257de0" alt="Comments close March 6, 2027">
<img src="https://img.shields.io/badge/text-CC%20BY%204.0-257de0" alt="Text: CC BY 4.0">
<img src="https://img.shields.io/badge/code-Apache--2.0-257de0" alt="Code: Apache-2.0">
</p>

<p align="center"><a href="SPEC.md">Read the Specification</a> · <a href="#count-a-log">Try it</a> · <a href="SPEC.md#appendix-a-parameters">Parameters</a> · <a href="docs/TRACEABILITY.md">Traceability</a> · <a href="docs/DECISIONS.md">Decisions</a> · <a href="#comment">Comment</a> · <a href="#scope-and-status">Scope and status</a></p>

**Every market that lasted was built on a unit. Power has the kilowatt-hour. Freight has the container. AI compute has the served token.**

**One served token is one output token, delivered to the buyer, from a qualified deployment, within its deadline.** If it is late, undelivered or below its grade, it is not billed.

This Specification turns that sentence into a measurement. It defines the record each side signs, the clock that times it, the grade that qualifies it, the arithmetic that settles it and the evidence that decides a dispute. Two strangers who hold the same records compute the same count, the same refund and the same cost, to the last digit. The code that proves it is here.

| | |
| --- | --- |
| **The law** | [The Compute Constitution](https://github.com/reckonresearch/compute-constitution) sets what buyers, sellers and meters owe one another |
| **The measure** | [This Specification](SPEC.md) makes those duties computable, rule by rule |
| **The proof** | [Conformance vectors](vectors) test every computed rule, and [the reference implementation](svt) passes them all |
| **The custodian** | Reckon Research wrote the unit and maintains it in public, as interim steward, until the Steering Group takes its seat |

Compute is becoming the most important input in the world economy. What it is measured in will decide who can compare it, finance it and trust it. That measure belongs to the whole market, so it is open: any party may adopt it without signing, paying or asking.

## How a token is counted

![Decision flow. Each output token is tested in order: qualified deployment, grade floor, time limit, delivery. The first failed test is its outcome. A token that passes all four is served.](assets/decision-flow.svg)

## Count a log

[`examples/tiny`](examples/tiny) holds four signed requests, each claiming five output tokens, and the buyer's countersignatures. The label allows 1 second plus 0.1 ms per input token to the first token, then 50 ms per token.

```bash
pip install git+https://github.com/reckonresearch/svt-spec && git clone https://github.com/reckonresearch/svt-spec && cd svt-spec
svt validate examples/tiny
svt count examples/tiny
```

```
12 Served Tokens of 20 claimed
        12  SERVED
         5  LATE_FIRST_TOKEN
         1  SLOW_TOKEN
         1  REASONING_BILLED_AS_SERVED
         1  UNDELIVERED
  chat-1: 5 of 5
  chat-2: 0 of 5
  chat-3: 4 of 5
  chat-4: 3 of 5
```

- **chat-2** began after 1,500 ms against a limit of 1,010 ms. All five tokens fail.
- **chat-3** sent its second token 80 ms after the first, and it was due at 50 ms. The next three caught up.
- **chat-4** delivered three tokens and billed five. Its record commits to one reasoning token, which explains one of the two. The other never arrived.

`svt reconcile examples/tiny` then settles it: $0.001770 charged, $0.001062 owed, $0.000708 refunded from the bond. `svt cuw examples/tiny` gives the cost of useful work with its interval, and marks the window a transient. With `--json`, both print canonical JSON, so two implementations can be compared byte for byte.

`reconcile` handled about 700 short requests, or 65 requests of 300 separately timed tokens, per second on one core of the build machine, and its time grows in proportion to the log. Contracts settle independently, so they can run in parallel.

## How two logs become one number

![Reconciliation timeline. The buyer signs the request; the seller stamps arrival and each token, then signs its record; the buyer countersigns it; the meter reconciles both logs and its probes. Within 0.1 percent the seller's count governs, beyond it unmarked probes decide. Unserved tokens are refunded from the bond.](assets/reconciliation-timeline.svg)

The meter reads counts and times. It never reads a prompt or an output. A record that carries either, or a hash of either, does not validate.

## What a quality claim rests on

![Assurance ladder. A0 declared: counts and latency verified. A1 probed: unmarked probes pass the grade floor. A2 verified: verifiable computation, open weights only. A3 attested: hardware enclave with a published weight hash.](assets/assurance-ladder.svg)

## What is settled and what is provisional

| | Where | Status |
| --- | --- | --- |
| The token test, record formats, settlement arithmetic | Sections 2, 8, 9 | Normative in v1.0 |
| Values the Constitution fixes: 95% intervals, 10% transients, 24-hour incident reports and 19 more | [Table A.1](SPEC.md#a1-values-the-constitution-fixes) | Used exactly as fixed |
| Values this Specification proposes: latency ceilings, tolerances, weights, grade thresholds, probe rate, index minimum | [Table A.2](SPEC.md#a2-values-this-specification-proposes) | **Provisional, open for comment until March 6, 2027** |
| Training and non-text units | Section 23 | Open |

## Check it yourself

```bash
svt vectors            # every conformance vector
pip install ".[dev]" && pytest
```

Each numbered rule names the Article it implements and has at least one vector ([TRACEABILITY](docs/TRACEABILITY.md)). `python scripts/mutate.py` changes the reference code one operator or number at a time and lists every change that no vector notices. Expected results are worked out by hand in [`scripts/build_vectors.py`](scripts/build_vectors.py), with the arithmetic beside them. Build your own from the text alone. If it prints a different report, [tell us](#comment): a standard has one reading, and we will make it so.

## Comment

Standards are made by those who show up. The comment period runs through **March 6, 2027**, and every comment gets a written, published answer.

1. **[Open an issue](https://github.com/reckonresearch/svt-spec/issues/new?template=comment.yml)** and name the rule or parameter.
2. Or email **sidney@reckonresearch.com**. Emailed comments are posted here as issues, named unless the sender asks otherwise.

See [COMMENTING.md](COMMENTING.md).

## Scope and status

A measure earns trust by stating exactly what it covers.

| | In force at v1.0 |
| --- | --- |
| **Effect** | Public comment draft. It binds the parties to a contract that adopts it once the Constitution is ratified, and no one before then |
| **Certification** | Opens with the measurement harness, due January 12, 2027. No meter is certified yet. The reference implementation computes, and does not measure live traffic |
| **Proposed values** | Input weights rest on list prices and Grade thresholds on published scores. Settlement has not yet tested either |
| **Resolution of the probes** | At the minimum sample, a score is flagged from 3.8 to 4.7 points below the grade's threshold, or a drop of 4.1 to 5.4 points from the undamaged model. Smaller ones need more items. The pilot study answers whether sealed items pass for live traffic |
| **Limit of proof** | A loss that strikes one buyer and no probe cannot be proved. A buyer's receipt is credited up to twice the loss the probes saw. Without probes, a seller cannot prove delivery ([D17](docs/DECISIONS.md)) |
| **Interest** | Reckon Research wrote this text and operates a meter (Constitution, Article V, Section 9) |

## Repository

```
SPEC.md                  the normative text
schemas/                 JSON Schema 2020-12, one per document
svt/                     reference implementation and params.json, the source of every number
vectors/                 conformance vectors, by section
tests/                   vectors, properties, and checks on this repository
examples/tiny/           the worked example
docs/                    TRACEABILITY, DECISIONS, SILICON-NEUTRALITY
scripts/                 builders for the tables, vectors and figures
data/                    byte counts behind the language bands, and the Constitution's section list
```

## Cite

Scott, S. (2027). *The Served Token (SVT) Specification* (Version 1.0.0). Reckon Research. https://github.com/reckonresearch/svt-spec

See [CITATION.cff](CITATION.cff).

## Related work

- [The Compute Constitution](https://github.com/reckonresearch/compute-constitution), which governs this Specification.
- [The Missing Meter](https://themissingmeter.org) ([PDF](https://themissingmeter.org/downloads/The_Missing_Meter.pdf)), whose Appendix A is the first draft of the unit. [DECISIONS](docs/DECISIONS.md), D33, lists what was kept, changed and left out.
- [The GPU Hour Is the Wrong Unit of Compute](https://www.babbageindex.com/research/gpu-hour-wrong-unit) (Babbage Research, October 2026), which argues from an index publisher's side for a denominator of work that meets a quality threshold and a deadline.
- [Intelligence per Watt](https://arxiv.org/abs/2511.07885v7) and [Joules-to-GDP](https://arxiv.org/abs/2610.30858v2) (Stanford University and co-authors), which measure what intelligence costs in energy. [DECISIONS](docs/DECISIONS.md), D38, draws on them for the energy disclosure of version 1.1.
- [The Mismatch Tax](https://www.sidney.fyi/papers/the-mismatch-tax.pdf), on which the accounting of loss in Section 13 is based.
- [The Denominator Problem](https://www.sidney.fyi/papers/the-denominator-problem.pdf), [The Oversight Tax](https://www.sidney.fyi/papers/01-the-oversight-tax-positioning.pdf) and [The Meter and the Brake](https://www.sidney.fyi/papers/02-reckon-methodology-and-results.pdf), which set no rule here. [DECISIONS](docs/DECISIONS.md), D36, says where they agree with this text and where they differ.

## License

Text, figures and vectors: CC BY 4.0. Code and schemas: Apache-2.0. Details in [LICENSE](LICENSE). Any party may adopt the Specification without signing, paying or asking (Constitution, Article XII, Section 1).
