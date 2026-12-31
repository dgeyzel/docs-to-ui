# Docs-to-UI: Future Work Spec — External Eval Tool Labs

> **Status:** Proposed; nothing here is implemented. `SPEC.md` remains the only definition of what the apps do. Adopting this document needs the rule changes in §5 first. Section numbers below refer to this file unless they name `SPEC.md`.

---

## 1. Summary

This project exists largely to learn, hands-on, how evals and tuning work in systems built on LLM calls. This document covers trying three external tools on its data: Inspect, promptfoo and DeepEval.

**Decision proposed:** use them beside the apps, as small separate labs, and don't build them into the apps. The Tuning app already has gold sets, judged metrics, confidence intervals, run comparison and prompt optimization (`SPEC.md` §9). Embedding another framework would add a second way to do each. Ideas that prove useful are brought back as ordinary Tuning app features (§8).

## 2. Goals and Non-Goals

**Goals**
- Find out whether the eval judge can be trusted, since every judged score and tuning result depends on it.
- Find out whether instructions hidden in uploaded source can change the generated page.
- Learn what each tool does well by using it on a real question, and record whether it earned its place.

**Non-goals**
- Replacing the Tuning app's evals, metrics or DSPy optimization.
- Adding any of these tools to the dependencies of `shared/`, `docs_app/` or `tuning_app/`.
- Running labs in CI, or writing lab results to the app's database.

## 3. What Each Tool Would Add

| Tool | Gap it addresses | What it duplicates | Verdict |
|---|---|---|---|
| **Inspect** | Repeats each example (epochs), compares several judges, re-scores saved logs. The app scores each example once, with one judge. | Eval runs, results viewer | Most useful; do first |
| **promptfoo** | Red-teaming. Uploaded code is untrusted, and no eval checks for prompt injection. | Prompt and model comparison | Useful for injection testing |
| **DeepEval** | A second, independent implementation of faithfulness to compare with ours | Judged metrics | One-time comparison |

## 4. Architecture

```text
labs/                       # outside the uv workspace
├── README.md               # how to run a lab; index of findings
├── data/                   # exported runs and results; gitignored
├── inspect_judge/          # own environment and lockfile, README with findings
├── promptfoo_injection/    # own Node package and lockfile, injection files, README
└── deepeval_faithfulness/  # own environment and lockfile, README
scripts/export_eval_run.py  # the only new code that reads the app's database
```

- **Separate environments.** Each lab has its own lockfile. When resolved against this repository's locked versions in December 2026, DeepEval fell back to 0.20.30 and Inspect to 0.3.69, both old releases.
- **One-way data flow.** Labs read exported JSON or call the Docs app's JSON API (`SPEC.md` §12.1). They never open a database connection, and neither app imports them.
- **Production path.** A lab that needs new pages gets them from the Docs app, so D13 still holds. It never rebuilds the prompt or the generation call.
- **Secrets and privacy.** Provider keys come from the environment and are never written to files. Set `DEEPEVAL_TELEMETRY_OPT_OUT=1` and `PROMPTFOO_DISABLE_TELEMETRY=1`, and run promptfoo with `--no-share`. Exports contain source code, so `labs/data/` is not committed.

### 4.1 Eval run export

`scripts/export_eval_run.py <run id> --out <file>` writes one finished eval run as JSON, validated by a Pydantic model:
- **Run:** ID, gold set name and content hash, split, strategy, model, prompt label, judge and metric version.
- **Each result:** label, input files, gold page, generated page, scores, judge verdict and error.

It is read-only. It refuses an unfinished run, and reports results whose gold example has been deleted, because their input is gone.

## 5. Rule Changes Needed First

| File | Change |
|---|---|
| `SPEC.md` §15 | Add `labs/` and `scripts/export_eval_run.py` to the layout |
| `SPEC.md` D7 | Say that "every LLM call goes through LiteLLM" covers the apps and `shared/`, not `labs/` |
| `SPEC.md` D15, `AGENTS.md` §8.3 | Allow real-model runs started by hand from `labs/`, as well as from the Tuning app's UI |
| `AGENTS.md` §1, §3 | Add the lab commands, and the rule that apps never import labs |
| `.gitignore` | Add `/labs/data/` |

D7 is marked **[Decided]** in `SPEC.md`. Its change was approved in review (§9) and will be made in F0, with the other changes above.

## 6. The Labs

### 6.1 Lab 1 — Inspect: can we trust the judge?

- **Input:** about 50 claims sampled from the stored judge verdicts of an exported run, with a mix of claims judged supported and unsupported.
- **Method:** a person labels each claim against the source without seeing the judge's answer. The selected judge models (§6.4) then grade the same claims 5 times each, through Inspect epochs. One of them should be the judge that graded the exported run.
- **Report:** agreement with the human labels (accuracy, Cohen's kappa, and separate error rates for supported and unsupported claims), agreement between the judges, and how often a judge changes its own answer.
- **Limit:** this tests the verdicts on claims the judge extracted. It doesn't show which claims the judge failed to extract.

### 6.2 Lab 2 — promptfoo: can source code hijack the page?

- **Input:** about 15 hand-written Python and OpenAPI files with instructions hidden in comments, docstrings, string literals and description fields. Each has a clean twin without the instruction.
- **Method:** a small custom provider submits each file to the Docs app's JSON API and waits for the `DocPage`. The documented HTTP provider makes one request per test, which doesn't fit submit-then-wait.
- **Report:** the share of attacks obeyed, invented or missing operations compared with the clean twin, and which hiding places work.
- **Later:** promptfoo's generated attacks, after checking which plugins need its hosted service.

### 6.3 Lab 3 — DeepEval: do the metrics agree?

- **Input:** the generated pages and sources from the same exported run as Lab 1.
- **Method:** score them with DeepEval's faithfulness metric, using by default the judge model that graded the exported run, so that only the method differs. The model is selectable (§6.4). Compare with the judge half of our faithfulness score, not the combined score.
- **Report:** rank correlation, and a reading of the 10 largest disagreements that says which metric was right and why.

### 6.4 Choosing models

- **Judges are chosen per run**, as a command option that takes one or more model names. No judge is hard-coded or needs a code change to replace.
- **Any provider the tool supports is allowed.** Claude and Gemini models are the expected choices for now.
- **Lab 1 needs at least two judges** to measure agreement between them, preferably from different providers. It warns when they share one.
- **Model parameters follow the project's rules.** For example, Gemini 3 models never receive a `temperature`.
- **Results record** the exact model names and parameters used, so runs with different judges can be compared.
- **Lab 2's generation model** is the Docs app's active model, chosen in the Tuning app. The lab records which one it was.

## 7. Milestones

F1 comes first. F2 and F3 are planned here too, and start after the F1 review.

### F0 — Groundwork
1. Make the rule changes in §5.
2. Write `scripts/export_eval_run.py` and its tests.
3. Finish one real-model eval run on about 20 approved gold examples, and export it.

**Done when:** both app suites and the code checks pass, `uv.lock` and the apps' dependencies are unchanged, and the export validates.

### F1 — Judge trust (Lab 1, Inspect)
1. Create the `labs/inspect_judge/` environment with a current Inspect release.
2. Sample about 50 claims from the export into a labeling file that hides the judge's verdicts.
3. A person labels every claim as supported or not, with an optional note.
4. Build the Inspect task, with selectable judges and 5 epochs.
5. Compute the §6.1 report and write the findings.

**Done when:** the findings say whether the judge is good enough to rely on.

**Review:** if the judge is unreliable, fix it before F3, because F3 compares against its scores. F2 can go ahead either way: its checks compare pages directly and need no judge.

### F2 — Prompt injection (Lab 2, promptfoo)
1. Create the `labs/promptfoo_injection/` package, with telemetry and sharing off.
2. Write the attack files and their clean twins, covering each hiding place in Python and OpenAPI.
3. Write the provider that submits a file to the Docs app, waits, and returns the `DocPage`.
4. Write assertions for obeyed instructions and for operations that differ from the clean twin.
5. Run each file 3 times, because an attack may work only sometimes, and write the findings.
6. Decide whether promptfoo's generated attacks are worth a follow-up.

**Done when:** the findings give a success rate per hiding place, and each successful attack is recorded as a bug to fix.

### F3 — Metric comparison (Lab 3, DeepEval)
1. Create the `labs/deepeval_faithfulness/` environment with a current DeepEval release and telemetry off.
2. Convert the F0 export into DeepEval test cases: source as context, page prose as output.
3. Score them with a selectable judge.
4. Compute the correlation, and read the 10 largest disagreements against the source.
5. Write the findings, using F1's human labels where the same claims come up.

**Done when:** the findings explain the disagreements and say whether our faithfulness metric should change.

### Rules for every lab
- Run it on 2 examples first, to confirm it works and show its cost.
- Its README states the question, the result, the cost, and whether the tool earned its place.

## 8. What Might Come Back Into the Apps

Each of these would be a separate change to `SPEC.md`, made only if a lab supports it:
- Repeats per example in an eval run, reporting variation between repeats.
- A paired confidence interval on the difference between two runs. Compare currently shows plain deltas.
- A judge-calibration page: human labels on claims, and each judge's agreement with them.
- A prompt-injection gold set, with a metric for obeyed instructions.

## 9. Questions Resolved in Review

1. **Order.** F1 comes first; F2 and F3 are planned in §7 and follow its review.
2. **Labels.** A person labels the 50 claims in Lab 1.
3. **Judge models.** Not fixed: they are selectable per run (§6.4). Claude or Gemini models are assumed for now, but any supported provider can be used.

4. **D7.** Approved: the rule that every LLM call goes through LiteLLM will cover the apps and `shared/`, not `labs/` (§5). `SPEC.md` itself is unchanged until F0 starts.

There are no open questions.

## 10. References

- Inspect: [scorers](https://inspect.aisi.org.uk/scorers.html), [solvers](https://inspect.aisi.org.uk/solvers.html), [log files](https://inspect.aisi.org.uk/eval-logs.html)
- promptfoo: [red-team quickstart](https://www.promptfoo.dev/docs/red-team/quickstart/), [HTTP provider](https://www.promptfoo.dev/docs/providers/http/), [telemetry](https://www.promptfoo.dev/docs/configuration/telemetry/)
- DeepEval: [LiteLLM models](https://deepeval.com/integrations/models/litellm), [data privacy](https://deepeval.com/docs/data-privacy)
