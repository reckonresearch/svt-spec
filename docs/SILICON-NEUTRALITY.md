# Silicon-neutrality check

Article VI, Section 5: "No conversion, Grade or Index shall favor a vendor, an architecture or a class of silicon."

**Result for v1.0.0: no rule or parameter uses the vendor, architecture or class of silicon as an input to a count, a charge, a Grade or a price.** Seven residual risks are listed below.

## Method

1. **By computation.** `tests/test_properties.py::test_silicon_neutrality` settles the same traffic for seven classes of silicon. It changes only the class name. Every count, charge and finding is identical.
2. **By shape of delivery.** `test_sending_a_token_sooner_never_hurts_once_the_first_is_out` checks 300 random streams. Once the first token is out, sending the others in earlier groups never lowers the count. Sending the first token itself earlier can, because it starts the schedule (Section 3). That holds for every class of silicon alike.
3. **By speed and grouping.** `test_delivery_patterns_of_different_silicon_are_billed_alike` settles one answer delivered in five patterns: many slow streams, few fast ones, groups from speculative decoding, whole-rack bursts, and uneven batching. Each keeps the same limits. Counts and charges are identical.
4. **By reading.** Each rule and parameter that touches hardware was read against three questions. Does it name a vendor? Does it assume a device count or a memory size? Does it reward a way of computing over what was delivered?

## Rules and parameters reviewed

| Item | Finding |
| --- | --- |
| Token test D1 to D4 (R-2.1) | Uses registry status, probe scores and times. Silicon is not read |
| TTFT and TPOT limits | The same for all. They come from MLPerf, which several vendors submit to. See risk 1 |
| TPOT schedule (R-3.3) | Chosen over a gap test because the gap test charges grouped delivery |
| `silicon_class` in the deployment identifier (R-6.1) | Required by Article I. It names the Deployment and enters no formula |
| Input weights | From three sellers' list prices. Those sellers serve on GPUs, TPUs and other accelerators. See risk 2 |
| Precision | Never ranked. A lower precision that holds the floor and 99% of the reference counts in full |
| Grade suites | Questions and answers. No hardware term |
| Reference Rating panel | Two dense and two mixture-of-experts models, 8 to 671 billion parameters, at a compute-bound and a memory-bound shape, all reported. See risk 3 |
| Rating classes (R-15.1) | Every offer is rated at the interactive and the batch ceilings, so silicon built for many slow streams is not judged on few fast ones alone |
| Rating unit (R-15.2) | Whatever is rented: device, slice or system. No device is assumed |
| Yield per accelerator-hour (R-15.3) | Required by Article II, Section 5. See risk 6 |
| A3 attestation | Needs a hardware enclave. See risk 4 |
| Index (Section 17) | Prices per Served Token. Silicon is not an input |
| Goodput conversion | A rate and a mean. Silicon is not an input |

## Residual risks, open for comment

1. **Loose limits hide speed.** A system far faster than 200 ms per token earns no more per token at the class ceiling. A label can declare tighter limits and carry its own price. The Index does not yet quote tighter tiers.
2. **Input weights from prices.** If prefill is cheap on one class of silicon and dear on another, a single weight favors the first. This is the strongest reason to replace Table A.2's weights with a measured study.
3. **A panel is a choice.** A device that cannot hold a 405-billion-parameter model scores zero on two cells. Every cell is reported so that a reader can see why.
4. **A3 is open only to silicon that has an enclave.** The Constitution sets this (Article X). A2 offers open-weight models another route to a claim of verified integrity.
5. **Model names.** The panel names models by several makers, and the anchors for the Grades come from two. No silicon vendor is named in any numbered rule. Section 24 names two chips because it restates a study registered in the paper.
6. **Accelerator-hours flatter large packages.** One wafer-scale package yields more per accelerator-hour than one small device, whatever either costs. R-15.3 publishes the unit-hour beside it for that reason.
7. **Hidden reasoning and the first-token limit.** Faster silicon can think longer inside the limit. That is speed, which the unit is meant to reward. A system that emits an answer all at once is judged on the first-token limit only (Section 3). The effect falls on architectures of models, not of chips, and is stated in Section 3.
