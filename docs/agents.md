# The agents

![How the agents work](images/agents.svg)

## Roles

| Agent | Sees | Can do |
|---|---|---|
| Investigator | The brief, then whatever it asks for | Read a file, run an experiment, run the test with its own inputs, accuse a layer |
| Skeptic | The evidence, the accusation and the accused code | Approve, or send the case back once with a precise objection |
| Repairer | The finding, the evidence and the accused files | Propose one text replacement at a time, three times at most |

All three use `mistral-5-nano`. Their prompts are in `prompts/open.json`, and in `prompts/blackbox.json` when the chip code is hidden.

## The eight experiments

| Experiment | Question it answers |
|---|---|
| `second_checker` | Is the data really wrong? |
| `register_trace` | Does the firmware follow the datasheet? |
| `datasheet_probe` | Does the chip do what the datasheet says? |
| `simple_input` | Does the easiest case work? |
| `slow_motion` | Does the failure disappear when the firmware is slowed down? |
| `signal_count` | Do the counts inside the chip add up? |
| `other_data` | Do other inputs fail too? |
| `feed_checker` | Does the test accept a perfect answer? |

## Results

| Cases | Chip code | Right layer | Right and repaired |
|---|---|---|---|
| 50 demo cases, one per fault, this version, 25 December 2026 | readable | **100%** | **98%** |
| 36 sealed cases on 18 faults, first version, 24 December 2026 | readable | **97%** | 89% |
| The same 36 sealed cases | hidden | **97%** | 67% |

The demo cases were used to improve the tools, so the sealed lines are the fair measure. A closed chip cannot be patched, which explains the 67%.

The sealed faults were scored once per mode. A fixed checklist, on the same 36 cases, finds the right layer 58% of the time.

## How the prompts are improved

The model is never trained. Only its prompts change, by hill climbing.

The 50 faults are split into three sets that share no fault: 20 to practise on, 12 to confirm each change and 18 sealed ones. Each round, the model studies its worst practice cases and rewrites one prompt. The change is kept only if three things hold: practice improves, the confirming set does not get worse, and the gain is larger than its noise. `make final` scores the sealed faults, and refuses to run twice unless told to.

A case is worth 1 point for the right layer and 0.5 more for a verified repair. It loses up to 0.25 for misplaced confidence and up to 0.1 for the calls used.

The tuning that was run did not help. The rewritten prompts for the closed chip looked better on the first two sets, then fell from 97% to 83% on the sealed faults. The original prompts are therefore the ones in use.

## What the rewrite taught us

The agents read the same sources as a person, so names matter to them. When the comments were removed, the first two runs of the 50 demo cases dropped to 98% right, with 96% then 94% repaired. Two comments had carried real design facts: the meaning of the baud register and the parity codes. Those facts are now in the names, `clocks_per_bit_minus_one` and `PARITY_NONE`, and the third run came back to 100% and 98%.

## Traces

Every model call, tool call and graph step is an OpenTelemetry span with its tokens and timing. Spans always go to `data/traces`. They also go to Phoenix if `make phoenix` is running, and to Langfuse if its two keys are in `.env`.
