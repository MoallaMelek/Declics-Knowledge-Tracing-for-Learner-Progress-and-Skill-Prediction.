# Independent audit of Claude's O08 architecture revision

6 December 2026. Requested comparison: the complete 30-section prompt against the delivered ZIP. No subagents used. No project implementation, database migration, training, commit, push or deployment performed.

## Verdict

**Claude did substantial work and delivered every named document, but he did not fully satisfy the prompt. Accept the architectural direction; request targeted corrections before approving the measurement model, canonical contracts and vertical slice as an implementation-ready specification.**

This is considerably stronger than a report that merely repeats the prompt. It contains executable contracts, hypothetical numerical examples, a reproducible scenario, a structured response to the earlier assessment, and unusually explicit limitations. However, its test fixtures do not establish several of the guarantees advertised by the documents. Independent counterexamples below change learner outcomes, bypass eligibility requirements, or leave the prototype in an inconsistent state.

Do not interpret the findings as a requirement to implement the complete project now. Your prompt explicitly forbids that. The requested repair is to finish the specification, correct the demonstrations, and add discriminating tests within the isolated prototype.

## What was actually inspected and verified

The local downloaded archive was read from `C:\Users\moall\Downloads\declic-livrables-2026-12-06.zip`. It is 21,270,639 bytes, matching the attached archive's reported size. Its SHA-256 is `5020a8acfd1a7c1581087819827789583a3f564c90a407817fd5d9a74de8e6a2`. The attachment download connection failed; an attachment-side digest was unavailable, so byte-for-byte identity with the newly uploaded copy is not independently established. The local file's internal inventory and manifests identify the expected delivery.

The archive contains 186 entries in three historical deliverable folders. The current answer to your prompt is **`3-revision-o08-2026-12-06/`**. Paths below are relative to that folder unless another folder is named.

| Check | Independent result | What it establishes |
|---|---|---|
| Outer checksum manifest | 185/185 listed files match; none missing | Integrity relative to the delivered manifest |
| Revision checksum manifest | 124/124 listed files match; none missing | Revision files were internally consistent when audited |
| Named revision documents | 00–12 present, plus 13 coverage document; Markdown sources present | Required deliverable presence |
| Consolidated PDF | 180 pages; text extracted from all pages; no Unicode replacement characters in extraction | PDF exists and contains substantial readable text |
| PDF visual inspection | Eight sampled pages, including a dense measurement table, plus temporal reference captures | Sampled layout is readable; not a pixel-by-pixel review of all 180 pages |
| Diagrams | Eight Mermaid sources and eight corresponding PNG files present; sources reviewed | Architecture/temporal/milestone diagrams delivered |
| Assessment response data | 68 findings, including all 15 A–H substantive items; no empty required response fields | Documentary response coverage, not proof that every criticism is resolved |
| Component specifications | All 15 component cards include the requested categories | Template coverage; some fields remain proposals or incomplete contracts |
| Masterplan | 41 tasks: 9 P0, 11 P1, 12 P2, 9 P3; 33 decisions; 7 open decisions | Structured plan and decision register delivered |
| Bundled experimental JUnit | 107 cases, zero failures/errors/skips | A preserved log reports a successful cloud run |
| Bundled repository JUnit | 542 cases: 539 passing, 3 skipped | A preserved log reports the repository test result |
| Bundled browser logs | Final counts 16 + 12 + 6 = 34; living log explicitly uses `synthetic_fixture_real_weights` | Browser test reports, not a new execution against your current application |
| Independent stock experimental test run | **99 passed, 1 failed, 7 skipped** | Available prototype tests mostly reproduce; qualification below |
| Schema regeneration | All five regenerated schema JSON objects equal the delivered schemas | Code/schema consistency |
| Example/scenario regeneration | `export_schemas.py`, `dump_examples.py`, `run_slice.py`, `worked_examples.py` all exit 0; regenerated JSON values equal delivered values | Numerical examples and fixed scenario reproduce in this environment |
| Document consistency checker | All seven self-contained check groups pass: 722 section pointers, 371 identifiers, stale-value checks, counts, routes, headers and five log hashes | Structural consistency; it does not test statistical validity or behavioral guarantees |
| Independent edge cases | 18 recorded probes, supplied with source and results | Counterexamples outside Claude's fixed fixture set |

The single stock test failure is the naive-datetime JSON Schema case. **This environment lacks the explicitly documented `rfc3339-validator` dependency.** Pydantic rejects the timestamp; the JSON Schema format checker silently accepts it without its optional validator. This is an environment qualification, not proof that Claude fabricated a green run. Seven tests require the original repository clone. Installed versions also differ: Pydantic 2.12.5, NumPy 2.3.5 and SciPy 1.16.3 here, versus the versions documented in Claude's cloud run. No exact-environment reproduction is claimed.

Regeneration was done in a separate working copy. JSON byte differences were platform line endings; semantic values matched. The delivered project sources were not edited.

The complete user prompt was read. The earlier assessment was read from its available downloaded copy, and the official objectives PDF was read in full (10 pages). The official PDF confirms the O08/O09 numbering inconsistency and the distinction between upstream perception and longitudinal prediction.

## Findings that should be corrected

Severity below means impact on authorizing this specification, **not a claim of a remotely exploitable production vulnerability**. The prototype is explicitly experimental and in memory.

### F01 — Expected opportunities are not represented precisely enough

**Priority: essential before approving the evidence-to-outcome contract.**

Evidence: `experimental/declic_evidence/ledger.py:334`, `attempt_success`; `AttemptInfo` stores only an onset tuple, not the expected event-occurrence/repetition schedule.

The success condition tests `k == n` and `n >= expected`. That verifies a count, not coverage of the required opportunities. In a reproduced counterexample, six successful repetitions of **only `ev_0`** were accepted as a successful exercise with six expected score events. The other five events had no evidence. Conversely, a submission containing one correct observed event out of six expected events produced `attempt_success = 0`, even though no explicit missed-performance evidence was supplied for the other five.

Both results violate the desired distinction between missing evidence, repeated events and observed failure. The contract allows partial/delayed submissions; it has no authoritative completeness/finalization declaration that makes an omitted observation a known performance failure.

Required repair: define the expected opportunity set, including authorized repeats, chords, omitted/skipped passages, and exercise completion. Define when an attempt outcome is determinate, partial, interrupted, or unknown. Compare sets, not just counts. Until complete, a partial evidence submission must not silently become failure. Add both counterexamples as acceptance tests.

### F02 — Eligibility fields exist but are not enforced

**Priority: essential.**

Evidence: `md/04` §7.1–7.2; `contracts.py:541`; `ledger.py:379` and `_predict_with`.

The design correctly rejects universal fallbacks and separates research populations. The prototype enforces target ID, exercise family, instrument, population and a few hardcoded history thresholds. It does **not** enforce several other declared card conditions.

Independent changes to a served Elo card produced a normal served prediction of **0.55006** when:

- `required_inputs` named a nonexistent input;
- `competencies` specified piano fingering;
- `output_scale` was `continuous` rather than a probability.

`validated_capabilities` is explicitly absent from the schema, as Claude acknowledges. The prompt specifically requires validated modalities and supported input characteristics. `output_scale` is also not a substitute for the requested **observation/input scale**.

Required repair: finish the eligibility schema and executable routing predicate, including target/rule, competency, validated capabilities, input scale and characteristics, history, population, instrument, calibration applicability and model version. Demonstrate refusal/abstention for each independent mismatch. Missing fields that can be designed now should not simply be deferred to implementation.

### F03 — Model retirement and the single-served-model invariant are not demonstrated

**Priority: essential.**

Evidence: `ledger.py:376` `_cards_at`, `add_card`; `md/04` §7.2 and A12.

The register appends cards, while `_cards_at` returns every historically effective `served`/`shadow` card. A newer `retired` card does not supersede the older served card. Adding a retirement decision still allowed the old Elo card to serve. Adding a second served card produced **two served predictions** for the same request.

The documents require one principal served card and versioned, immutable governance. They also say the old model becomes retired, but do not precisely specify the immutable retirement/supersession event and its as-of resolution.

Required repair: a dated governance lifecycle that selects the latest applicable decision for a logical card/model slot; explicit replacement/withdrawal semantics; uniqueness constraints; tests before/after retirement, overlapping cards, and historical replay across the change.

### F04 — A schema-valid submission can partially commit and become unrecoverable by retry

**Priority: essential to the prototype's reliability claim.**

Evidence: `ledger.py:136`, sequence mutation at line 184, `_qc` at line 193.

The schema permits identifiers such as `ev_abc`, but `_qc` assumes score keys end in an integer and calls `int(...)`. Replacing the second observation's event key with `ev_abc` caused `ValueError` **after** the submission, sequence and first record had been stored. Retrying the same submission returned `duplicate`, leaving only one of its six records.

The production plan correctly proposes SQLite transactions; it would be unfair to demand production persistence now. However, this counterexample shows that the experimental prototype does not safely validate all permitted inputs and cannot substantiate its complete ingestion/retry behavior.

Required repair: lookup score keys in an authoritative reference rather than parse arbitrary IDs; validate/interpret the entire submission before mutating the in-memory ledger, or roll back every mutation on failure. Include a failure on a later observation and assert unchanged state plus a recoverable retry.

### F05 — Millisecond measurements permit missing conversion context

**Priority: essential to the canonical contract.**

Evidence: `contracts.py:110` `OnsetTiming`; `ledger.py:209` `_outcome`; `md/05` §7.2.

The prose says milliseconds require `tempo_bpm`, but the model makes it optional for both units. A millisecond observation with `tempo_bpm = null` passes Pydantic, then raises `TypeError` during conversion. It leaves a stored submission and no records.

Required repair: conditionally require tempo/reference tempo mapping when conversion is needed; decide when a tempo curve replaces a scalar; reject before mutation or explicitly abstain on unsupported context. Add negative and boundary tests. A context-free 120 ms error must never reach learner updating.

### F06 — Detector calibration is demonstrated separately, not integrated into updating

**Priority: essential before any calibrated detector updates a learner; explicitly disclosed limitation.**

Evidence: `md/07` §8 item 2; `ledger.py:347`; `measurement.py:186`.

Claude correctly separates detector error from BKT slip/guess and implements a composition demonstration. He also explicitly admits that the slice does not use the audio error model numerically. The consequence is broader than its one conflicting fixture: when audio is the only admitted observation source, changing sensitivity/specificity from **0.90/0.85 to 0.50/0.50** produced exactly the same state update. An uninformative binary detector should not provide the same learner information as a useful one under the specified observation model.

This is not a concealed limitation. It is nevertheless an incomplete bridge for prompt §§7–8 and 18. Mathematical demonstrations in a different script do not establish that the canonical evidence record, producer policy and state update use the same semantics.

Required repair: either connect the error model to updating and test the likelihood end to end, or enforce `context_only` for every calibrated-detector path that the prototype cannot model. Explicitly model whether two agreeing observations are independent or derived from the same source.

### F07 — An audio producer can assert a missed note as certain failure

**Priority: essential.**

Evidence: `ledger.py:209`; `md/02` §3.1 and §4; `md/07` §5.1.

The `not_aligned` branch checks `COMPLETE_CAPTURE`; the `not_performed` branch returns binary zero without checking it. An admitted audio submission claiming `missing_reason = not_performed` was accepted as update evidence with outcome zero, despite audio capture being marked incomplete.

The intended design requires complete capture or an appropriate validated observation model. Merely trusting a producer's reason string does not establish the actual musical omission.

Required repair: define producer authority to assert each missing reason, required capture coverage and calibration, and uncertain-absence likelihoods. Reject/quarantine unsupported claims. Include audio-only missing-note tests as well as the current tap-capture fixture.

### F08 — The proposed interval validation confuses probability uncertainty with outcome prediction

**Priority: essential scientific correction.**

Evidence: `md/09` §3, row “Couverture d'un intervalle à 80 %”; §5.2(b); `measurement.py` `predict_attempt_success`; example candidate interval approximately **[0.405, 0.871]**.

The code returns quantiles of a model-implied **success probability** under posterior uncertainty in theta. That is not an interval containing the next binary result. The document proposes checking whether realized outcomes/levels lie in the interval of the probability, with an unclear grouped workaround.

For the interval [0.405, 0.871], neither binary outcome 0 nor 1 lies inside. That does not make the probability interval miscalibrated. Grouped empirical success rates also have finite-sample uncertainty and dependence; they cannot simply be substituted as the true individual probability. Likewise, an independent ordinal teacher rating is not on the same scale as theta or a reference-item probability interval.

Required repair: name the estimand for each interval. For latent-parameter/probability credible intervals, use simulation with known truth and a stated calibration procedure; for future counts or measurements, construct posterior predictive distributions; for binary forecasts, use proper scores and reliability analyses. For mastery, specify the map from state to a held-out criterion and its measurement error. Keep these validation procedures separate.

Reference: Stan's primary documentation distinguishes parameter/posterior uncertainty from the posterior predictive distribution over new observations: https://mc-stan.org/docs/stan-users-guide/posterior-predictive-checks.html .

### F09 — Patch revisions can violate effective-set uniqueness

**Priority: important.**

Evidence: `contracts.py` `ProducerSubmission`; `ledger.py:275` `_effective_keys`.

Uniqueness is checked only inside each submitted payload. A valid patch that adds a renamed observation for an already-live opportunity produces **seven effective records for six opportunities**, with two records from the same producer on one opportunity. Agreeing values happen to be collapsed later; disagreeing values become a false conflict between a producer and itself. The effective revision state is no longer guaranteed to satisfy the canonical rules.

Required repair: validate the fully materialized post-patch set, stable observation-key rules and occurrence consistency. Decide whether moving an observation to another opportunity is allowed. Enforce revision scope on producer capability/reference versions as well as producer identity and attempt. Add valid patch, retract, renamed-key collision and cross-capability revision tests.

### F10 — Historical replay can return the stored answer instead of reconstructing it

**Priority: important.**

Evidence: `ledger.py:442` `replay`.

When the historical card cannot be found, `replay` returns the supplied prediction unchanged. Removing every card still returned the very same stored object and an equality check passed. Thus “all seven predictions replay identically” includes cases that were not reconstructed through a model. The normal eligible prediction path does recompute; this is a missing-dependency/fail-open diagnostic problem, not evidence that all replay tests are worthless.

Required repair: return a distinct `unreconstructable` result with a reason when required historical model/policy/context is missing. Preserve historical decisions and state interpretation versions. Tests must fail when a necessary dependency is deliberately removed or changed; equality with a returned input is not proof of replay.

### F11 — Held-out evidence is not excluded by the projection predicate

**Priority: important; boundary limitation, not a demonstrated external ingestion attack.**

Evidence: `contracts.py` `EvidenceRecord.evidence_role`; `ledger.py` `attempt_evidence`; `md/09` §5.3.

The internal schema supports `evaluation_holdout`, but `attempt_evidence` selects by property, QC and producer policy without filtering that role. A set of valid internal records marked `evaluation_holdout` still contributed 6/6 to the update evidence.

Claude proposes a **separate validation store** and explicitly defers it. That separation can solve the problem, but it is not implemented by this prototype. Decide one authoritative mechanism: a separate store that projections cannot access, plus fail-closed role validation, or a consistently enforced role model. The requested independence guarantee should have a small executable negative fixture now.

### F12 — The temporal posterior breaks after a longer inactivity gap

**Priority: important.**

Evidence: `measurement.py:196` `drift`, convolution at line 205.

`np.convolve(..., mode='same')` returns the length of the larger input. With the delivered grid and hypothetical variance, a **90-day** gap produces 1,343 weights for a 1,201-point grid. Summary/prediction then cannot multiply the arrays. A 365-day probe produced a broadcast error. The provided 60-day demonstration misses the boundary.

Required repair: a grid-preserving transition operator with explicit boundary/tail policy, or a bounded supported-gap range with abstention. Test 0, 1, 60, 90 and 365 days, normalization, finite results, tails and the stated mean/uncertainty behavior. This is an arithmetic/engineering correction; no real learners are needed.

### F13 — Producer admission needs capability/version/job scope, not just identity

**Priority: essential before external integration.**

Evidence: `ledger.py:120` `policy_at`; `Principal`; `ProducerPolicy`; `md/03` principles; `md/08` §4.2 and §5.3.

`policy_at` ignores the policy's capability when looking up producer/version approval. A token permitted to submit a second capability inherited the existing tap capability's `state_update` policy even though no approval existed for the second capability. The proposed token includes allowed versions in prose, but `Principal` does not represent or enforce versions. Model/config identity is optional and is not bound to calibration approval.

The evidence ingestion boundary also checks only that an `attempt_id` exists, not that this producer was assigned that particular job/recording. Using the valid tap principal and another known learner's attempt was accepted. A globally trusted internal capture producer may legitimately need broad access; the specification must distinguish it from external, scoped producers. Opaque IDs alone do not establish object authorization.

Required repair: bind approval to producer, capability, model/config/producer version, instrument and calibration conditions; bind external submission authority to an assigned attempt/job/media scope. Add negative tests for valid token/wrong capability, unapproved version and known-but-unassigned attempt. Do not portray withholding `learner_id` as sufficient prevention of cross-learner writes.

### F14 — The general ambiguity claim is stronger than the demonstrated property

**Priority: important scientific/measurement clarification.**

Evidence: `md/02` §3.2; `md/03` §5; `test_tolerance_windows_never_overlap`.

Nonoverlapping acceptance windows prove that one tap cannot be in two windows simultaneously. They do **not** prove that every ambiguously aligned tap lies outside both windows, nor that every possible alignment gives two failures. For events at 0 and 0.5 beats, with tolerance 0.225, a tap at 0.49 is inside one window and outside the other. Candidate alignment uncertainty must be assessed explicitly. Claude's midpoint fixture at 0.25 is a valid particular example, not a theorem about every ambiguous observation.

Required repair: limit the invariant to taps proven outside the union of candidate windows, under a fixed validated tempo/offset/reference mapping. Otherwise preserve uncertain outcomes or abstain. Test near-boundary candidates, uncertainty in fitted tempo and offset, and repeated score passages.

### F15 — Seven examples exist, but not every example completes the requested numerical chain

**Priority: important for prompt §7.5.**

All seven requested situations are discussed and their supplied numerical calculations reproduce. However, the uncertain-fingering, correlated-detector and teacher-correction examples do not each show every requested stage with a complete numerical next prediction. The OMR correction example computes a conceptual before/after state, but there is no executable reference-correction/re-alignment/revision workflow in the ledger. The teacher-correction example is likewise separate arithmetic, not actual human-priority arbitration in the slice.

Required repair: for each example, enumerate raw input, QC decision, interpreted outcome, canonical evidence, update and next target prediction/explicit abstention. Use actual contract objects and the same state-update mechanism where supported. Mark intentionally unsupported transitions; do not count a numerical anecdote as an integrated validation.

### F16 — Not every official contribution has the required complete candidate contract

**Priority: important for prompt §17.**

Evidence: `md/05` §7.1–7.10; `experimental/fixtures/axes/`.

Eight example payload files are supplied. Transcription, timing, alignment, fingering, posture, quality, instrument recognition and teacher review have useful candidate evidence examples. But OMR explicitly has **no example and no `ReferenceScore` schema**; its contract and negative cases are deferred. Feedback selection has a conceptual consumer description without concrete request/response examples. Some short capability tables omit units, detailed confidence/coverage semantics, error conditions, dependencies and eligibility specifics, relying on a generic common paragraph that does not resolve their modality-specific meanings. Posture coverage, for example, is described as visible time, while the generic schema primarily provides opportunity counts.

Unknown teammate interfaces are a legitimate external limitation. Writing clearly marked **candidate** request/response schemas and negative examples does not require pretending to know those interfaces; your prompt expressly asks for them.

Required repair: complete a per-contribution 15-field crosswalk; create candidate reference and feedback contracts/payloads; identify genuinely unavailable decisions separately from design work that can be done now. Supply conformance tests for every provided candidate example.

### F17 — Research opportunities omit requested experiment details

**Priority: important for prompt §23.**

Evidence: `md/06` §7 and its opportunity table.

The nine opportunities, feasibility priorities, data dependencies and cautious novelty discussion are good. Primary-paper checks confirm that the cited SingPAD, uncertainty-preserving KT, multimodal architecture-search and ES-KT-24 papers exist and concern the cited areas. This is a targeted literature review, not an established novelty claim.

However, each opportunity was required to include **experimental design, baselines and computational requirements**. Those fields are absent from the per-opportunity table. The temporal research opportunity inherits a useful benchmark elsewhere; the quality/correlation simulations recommended “now” do not receive equivalently concrete simulation protocols, baseline lists, estimands or compute budgets. Cross-instrument literature is explicitly not reviewed; that is acceptable for deferral, but it is not completion of the requested assessment.

Required repair: short experiment cards per opportunity with controlled factors, outputs, independent split/evaluation strategy, baselines, approximate resource class and limits, expected contribution and explicit novelty uncertainty. Values need not be falsely precise.

### F18 — The roadmap has inconsistent acceptance/dependency and migration scope

**Priority: important before authorizing milestones.**

Evidence: `md/10` T04/T06/T09 and milestones; `md/00` §5; `md/10` §4.

T04's acceptance requires **all N1–N24** security tests. That set includes consent (T06), prediction immutability/replay and future routes (T09), and model-integrity behavior. T06 depends on T04; T09 also depends on T04. If T04 must pass every listed future test before completion, acceptance creates an avoidable circular gate. If only applicable authorization tests are meant, the scope must say so.

The executive approval request also says approval does not authorize migrating an existing database, while M3/T09 explicitly proposes additive tables/migrations in the existing product database. “No destructive data rewrite” and “no migration whatsoever” are different authorization scopes. Resolve this before an engineer is told implementation is approved.

Required repair: task-specific acceptance tests and stage-appropriate prerequisites; explicit fixture-only versus real-user milestones; precise permission for additive schema changes, backup and rollback. Check task/milestone graphs against **acceptance requirements**, not only the textual `deps` field.

### F19 — Recarting an incumbent on a changed target needs a separate evidence policy

**Priority: important scientific governance clarification.**

Evidence: `md/04` §7.3; `md/07` §8 item 1; `md/06` §6.

Claude correctly keeps the current scoring rule served and the new rule in shadow. But the proposed next step gives the same Elo a new `grandfathered_incumbent` card on the changed target after teacher approval of the rule. Teacher approval establishes pedagogical acceptability of the rule, not calibration or accuracy of an old model trained/updated under a different outcome definition.

Required repair: grandfathering is scoped to the unchanged target. Specify a transition study, state reconstruction/re-estimation policy and evidence required before serving probabilities for a new rule. Until then, keep the new target in shadow or clearly abstain. This closes a loophole in the otherwise improved promotion policy.

### F20 — Controlled exports need a concrete withdrawal/deletion policy

**Priority: important before a pilot; not a legal compliance certification.**

Evidence: `md/08` §7–9.

The package substantially improves retention: per-purpose consent, explicit media windows, authorized erasure, backup expiry and an erasure ledger. It correctly distinguishes published aggregates from individual data. However, existing research exports are allowed to remain until expiry, while withdrawal is described as erasing previously collected purpose-bound data. Destroying an export's HMAC key does not delete the observations, timestamps or a recipient's downloaded copies.

Required repair: distinguish controlled local exports from copies genuinely beyond recall; maintain export manifests, ownership and recipient obligations; delete/redact controlled individual exports on withdrawal; define the retention/exception rationale with the institution. Preserve the honest limitation for already published nonidentifying aggregates. The cited 2004 law text was accessible, but current applicability/exceptions and institutional procedures are not certified by this audit.

### F21 — The coverage matrix overstates closure on several design-completable requirements

**Priority: important for prompt §28.**

The matrix does a good job distinguishing “specified,” “prototype,” “local,” and “external.” It explicitly marks correlation handling and eligibility as partial. But broad rows M17, M23 and M28 are presented as delivered/specified despite the missing per-axis contracts, missing research experiment fields and behavioral contradictions above. M10 also bundles repetitions, chords, patches and arbitrary event identities under one prototype status, although the checked fixtures do not cover all those semantics.

Required repair: downgrade affected rows, link each to concrete missing subrequirements and the new negative fixtures, and separate **field presence**, **example validity**, **runtime enforcement**, **statistical validity** and **production implementation**. Passing a consistency checker is not closure of a semantic finding. This audit's companion CSV provides an independent verdict on all 57 of Claude's coverage rows.

## Scientific details to retain, and clarifications that are not hard failures

- The detector/learner composition `P(observed | theta) = sum P(observed | true) P(true | theta)` is the right separation. The BKT slip/guess correction is substantive and useful.
- The ordinal formula is **`P(Y >= k)`**, not `P(Y = k)`: it is a cumulative formulation. A terminal that cannot render `>=`/Greek symbols correctly can make it look wrong. This audit does **not** report an erroneous ordinal PMF. Implementation still needs ordered cutpoints, boundary categories and category probabilities from cumulative differences.
- The Kish effective-sample-size correction is a pragmatic approximate/composite-likelihood approach. It should not be described as the exact posterior of the beta-binomial used for prediction. Label the approximation and examine interval coverage in simulation before interpreting the intervals scientifically.
- The table of uncertainty types partly conflates state uncertainty with model uncertainty: `p(theta | evidence)` is uncertainty about the learner state. It does not by itself quantify uncertainty in the detector calibration, item difficulties, decay parameters or chosen model family. Reserve separate representations if those uncertainties are claimed.
- Fixed hypothetical priors, correlation and drift parameters are allowed in this isolated demonstration. Their existence is not a violation. Treat them as sensitivity-analysis inputs and keep them out of served-model promotion claims.
- Keeping Elo in the product while using EnhancedGRU and temporal models in research follows the stated scope. Failure to train a new multimodal model is **not** noncompliance with this prompt.

## Comparison against all 30 prompt sections

“Met as design” means the requested specification is substantially present; it does not mean the project feature has been implemented or scientifically validated. “Qualified” means a reported historical action cannot be independently established from this ZIP alone. “Partial” identifies missing or inconsistent work, not merely unavailable external resources.

| Prompt | Independent disposition | Evidence and remaining work |
|---|---|---|
| 1 Context/read the three sources | Qualified | The package responds specifically to the original review, independent assessment and official PDF. The old review is preserved. Logs cannot prove the order in which Claude read them. |
| 2 Access inventory/cloud constraints | Met as documentation; execution qualified | `11` identifies SHA, detached HEAD/origin snapshot, resources and eight evidence classes, with local handoff. Clean-tree/no-push and original repository inspection are reported rather than independently reconstructed here. |
| 3 Ten mission responsibilities | Partial | All are addressed; completion/readiness depends on F01–F21. |
| 4 Execution boundaries | Consistent with delivered artifacts; qualified | New code is isolated and labeled experimental. The old UX patch belongs to the previous deliverable, not evidence of violating this mission. No deployment/full implementation in the revision folder. External Git history is not established by a ZIP. |
| 5 Formal A–H response | Met documentarily | All 15 substantive criticisms and 53 other findings have nonempty required fields. Several resolutions remain partial, as the next table records. |
| 6 Disconnected learner models | Met as architecture | Unified identity/evidence/taxonomy/time/eligibility; research/simulation separation; logical-before-physical storage rationale. Target transitions and actual routing still need repair. |
| 7 Measurement model | Partial | Seven-layer explanation, nine outcome families, eleven evidence-type rows, model comparison and seven numerical examples exist. F01, F05–F08, F14–F15 remain; several nonslice likelihoods are candidates rather than fully executable update specifications. |
| 8 Detector versus learner uncertainty | Strong conceptual response; partial end-to-end demonstration | Correct composition and conservative context-only policy; F06–F07, F13 and the uncertainty clarification remain. |
| 9 Competency architecture | Met as proposed design | Versioned nodes, instrument separation, vocabulary/observation/parameters/transfer distinctions, draft initial slice and teacher approvals. No claim of pedagogical validation required. |
| 10 Canonical evidence contract | Partial | Five Pydantic contracts/schemas, fine IDs, examples and validation exist. F01, F04–F05, F09 and incomplete future reference contracts prevent complete closure. |
| 11 Correlation-aware evidence | Partial, largely honestly disclosed | Source hashes/lineage/opportunities, conflict handling, intra-attempt approximation, aggregation alternatives. Declared-upstream inheritance and actual arbitration are untested; useful aggregate remainder remains context pending a model. F06/F09/F14 matter. |
| 12 Temporal/replay architecture | Met conceptually; prototype partial | Bitemporal cutoff, policy dates, immutable predictions, recomputable states. F03/F10/F12 and governing version resolution require correction. |
| 13 Time-Aware GRU | Strong qualified specification | Accessible-code limits, temporal feature availability, eight benchmark models, granularity, short-gap limits and local reproduction handoff. Original temporal result JSON/model code not in this ZIP; numerical reconciliation cannot be independently recomputed from the ZIP alone. |
| 14 Promotion policy | Substantially improved; partial | No automatic temporal-Elo fallback; primary endpoint, learner-level uncertainty, practical threshold, calibration/coverage, untouched final evaluation. F08/F19 plus explicit noninferiority margins/decision rules still need tightening. |
| 15 Routing/fallback eligibility | Partial, explicitly acknowledged | Right principle; missing modalities/input-scale fields and F02–F03 enforcement. |
| 16 Multimodal architecture | Met as design | Producer-to-pedagogical-output pipeline and evidence/context/reference/alignment distinction. No trained multimodal AI claimed. |
| 17 Every official/future axis boundary | Partial | Most evidence examples supplied, statuses distinguished. OMR schema/payload, feedback payload and per-capability attributes incomplete (F16). |
| 18 Complete vertical slice | Partial | All eleven named cases appear in a 23-step fixture scenario; scenario reproduces. F01–F07/F09–F14 show its guarantees are narrower than the labels suggest. Existing rule parity, real DB/HTTP/auth and discriminating repeat fixture are explicitly future production criteria. |
| 19 Three-output real validation | Partial | Separate prediction/mastery/weakness protocols, blind assessment, sample-size sensitivity, training/update/holdout separation and feasibility limits. F08/F11 and criterion mapping/uncertainty prevent calling it a finalized statistical protocol. |
| 20 Security/privacy | Broad design present; partial | Roles, object access, producer auth, consent, retention, exports, erasure, backups, audit, upload safety, limits and 24 negative cases. F13/F20 remain; current application security is not independently certified here. |
| 21 Engineering | Substantially present; partial | All sixteen topics, simpler alternatives, modular FastAPI/SQLite, migration preservation. F04/F09/F18 need repair; exact SQL/HTTP production tests correctly await authorized implementation. |
| 22 Numerical/laboratory integrity | Strong correction plan; partial definitions | ECE and Brier fixes, hardcoded constants, AMME/sample limits, target separation, artifact traceability. F08 is a new metric-definition issue; a complete authoritative executable metric/result contract remains proposed, not delivered. No redesign required. |
| 23 Research opportunities | Partial | Nine opportunities and literature context; per-opportunity experimental design/baselines/compute missing (F17). |
| 24 Cloud/local/Kaggle/team/teacher matrix | Met as documentation | Every task mapped; minimal unlocking artifacts and reproducible local commands. External licenses/teachers remain legitimate open resources. |
| 25 Fifteen implementation-ready components | Template coverage met; semantic readiness partial | All fifteen cards have responsibilities, I/O, dependencies, interface, schema sketch, ownership, failures, security, acceptance, tests and migration. Canonical fields/predicates and statistical validation still need the listed fixes. |
| 26 Smaller dependency-aware plan | Substantially met; partial acceptance graph | 41 tasks with required categories, qualitative complexity, P0–P3 and immediate work. F18 identifies a circular acceptance gate and migration authorization conflict. |
| 27 Deliverables | Met | 00–12, additional coverage document, consolidated PDF, Markdown, diagrams, machine-readable examples, original review preserved separately. The 180-page revision is long, but is not just the old 59-page report repeated. |
| 28 Coverage/consistency | Partial | All requested coverage columns present, structural checks reproduce. Several grouped statuses overstate semantic closure (F21). |
| 29 Sixteen final questions | All sixteen answered; readiness answer too broad | `00` §3 directly answers every question. “Yes for M0–M3” should be narrowed pending measurement/contract repairs; routine numeric/security cleanup can be approved independently. |
| 30 Precise bridge/complete cloud-feasible design | Partial | The direction is coherent and modest in infrastructure. Several remaining omissions are fixable with fixtures/math/schema work now, not blocked by private data or teammates. |

## Did he resolve the prior assessment's A–H criticisms?

| Item | Independent verdict | Why |
|---|---|---|
| A1 Missing measurement model | Major improvement; partial | A real model is proposed, but opportunity/completeness, uncertainty validation and example integration need correction. |
| A2 Confusion matrix versus slip/guess | Conceptually resolved; integration partial | Correct conditional-probability separation and arithmetic; detector likelihood not used by the actual slice. |
| B1 Universal fallback | Policy resolved; enforcement partial | Target-specific eligibility adopted; missing fields, ignored predicates and card lifecycle remain. |
| C1 Temporal Elo fallback contradiction | Resolved in policy | Incumbent retained; temporal Elo becomes an ordinary candidate. Preserve this correction while closing changed-target grandfathering. |
| C2 Temporal numeric discrepancy | Plausibly reconciled; source calculation not independently reproduced | Supplied high-resolution glyph capture supports +0.03; report gives source hash and precise range. Source `results.json` is absent from ZIP. |
| C3 Completion timestamp leakage | Resolved as a design rule | Server timestamps, current gap and future-truncation tests specified. Source timestamp semantics remain legitimately unresolved. |
| D1 Coarse event identity | Major improvement; partial | Event/occurrence/repetition/chord/alignment separated. Required opportunity schedule and full patch/reference semantics incomplete. |
| D2 Priority versus correlation | Partial, disclosed | Priority no longer sold as a complete statistical solution. Some aggregate/lineage behavior remains a proposal. |
| E1 Decision history in replay | Substantially specified; partial | Dates/versions/as-of cutoffs included; missing-card replay and retirement semantics need repair. |
| E2 Revision semantics/recovery | Substantially specified; partial | Replacement versus patch explicit; effective-set uniqueness and atomic retry counterexamples remain. |
| F1 Independent validation | Design addressed; demonstration partial | Separate validation store proposed; no executable proof of isolation, and internal holdout role is ignored. |
| G1 Overlapping splits are not replications | Resolved in policy | Pre-registration, paired learner-level evaluation and final prospective test replace “2 of 3.” |
| G2 Universal sample thresholds | Resolved in policy | Power/sensitivity formulation and hypothetical examples replace universal learner/prediction counts. |
| G3 Equal-information comparison | Addressed as research specification | Explicit feature budgets, strong tabular alternatives and order ablations. Actual comparison is correctly left to future local work. |
| H1 Append-only versus retention | Major improvement; partial | Authorized deletion, media windows and backup erasure ledger specified; controlled research exports need more precise withdrawal handling. |

All A–H criticisms are **answered**. That does not mean all are **resolved**. The distinction is the central answer to your question.

## What should remain explicitly unverified

1. Claude's actual cloud Git cleanliness, lack of pushes/deployments, exact branch enumeration and detailed source inspection. The ZIP is consistent with these claims but does not independently prove them.
2. The 539 repository tests and 34 browser scenarios on the stated source snapshot: logs and their hashes are present, but the complete repository/checkpoints/private prepared data needed for rerunning them are not in the ZIP.
3. Exact temporal percentages, power calculations and source timestamps against original experimental JSON and predictions. The report supplies local procedures and fingerprints; the original data/weights/code remain unavailable in this audit.
4. Current Windows application/database state. This audit used Windows to inspect the package and run isolated tests, not your real learner database or current application.
5. Actual teammate interfaces, detector accuracy/calibration, musical tolerances/taxonomy, learner outcomes, educational effectiveness and cross-instrument transfer.
6. Complete legal compliance/current regulatory status. The privacy design still requires institutional review; the accessible law text alone is not a compliance certificate.

These are evidence boundaries, not accusations of fabrication. Most are legitimate constraints anticipated by your prompt. In contrast, fixes F01–F05, F08–F14 and the missing candidate design fields do not require real learners, production deployment or private datasets.

## Concrete disposition

**Accept:** longitudinal learner/evidence layer; structured fusion; versioned identities and interpretations; modular FastAPI and SQLite; separate research/simulation/product populations; incumbent retention; conservative abstention; independent teacher evaluation; preserved existing UX and historical experiments.

**Ready to authorize separately, if you choose:** narrowly scoped numerical wording/traceability fixes, safe model-artifact loading, authentication/object authorization and resource limits, each with its own reviewable change. This audit itself grants no implementation approval.

**Request revision before approving the central contracts/slice:** F01–F05, F07–F14 and F18–F19. For detector-likelihood integration, either implement the experimental path correctly or make its unsupported behavior fail closed. Finish the remaining example/producer/research-design deliverables and update the coverage matrix.

**Do not authorize from this package alone:** a new served model, changed scoring target without transition evidence, real external producer updates, learner pilot, learned multimodal fusion, destructive data migration or deployment. This largely agrees with Claude's own limitations; the disagreement is that his “M0–M3 ready” statement is too broad for the unresolved core semantics.

## Suggested message to Claude

> The revision is substantial, but I do not yet approve the measurement/contracts/slice as finalized. Keep the architecture and preserve the project. In the isolated prototype, fix expected-opportunity coverage and partial-result semantics; enforce every eligibility condition and card retirement; make ingestion atomic for schema-valid errors; require conversion context; enforce calibrated missing-evidence behavior; distinguish credible probability intervals from predictive intervals; validate effective patch sets; fail replay when reconstruction is impossible; protect holdout evidence; and support longer temporal gaps. Finish producer-policy/job scope, OMR/feedback candidate contracts, the complete seven worked-example chains and the per-opportunity research experiment cards. Resolve the roadmap's circular acceptance gates and additive-migration authorization conflict, and close the changed-target grandfathering loophole. Add the independent counterexamples as regression fixtures and update every affected coverage/decision row. Do not implement the full project or replace served models. Return the revised package with the new tests and explicit remaining uncertainties.

## Reproduction files and sources

- `audit_probes.py`: independent source for the 18 edge-case probes; imports the delivered prototype and operates only on synthetic in-memory fixtures.
- `audit-probe-results.json`: exact observed probe outputs, including exceptions and returned predictions.
- `O08-requirement-verdicts.csv`: independent verdicts on all 57 delivered coverage rows, preserving their exact original wording and evidence pointers.
- `O08-assessment-response-verdicts.csv`: independent verdicts on the 15 A–H substantive response items.

Example probe command, from the audit working directory with the extracted input under `audit-input/`:

```powershell
python -X utf8 audit_probes.py
```

The probe program is an audit artifact, not code proposed for merging into DÉCLIC. It intentionally constructs invalid or mismatched states to test the guarantees. Findings F06 and F11 are qualified above so those probes are not misrepresented as production exploit demonstrations.

Primary references checked during the audit:

- Posterior predictive distributions: https://mc-stan.org/docs/stan-users-guide/posterior-predictive-checks.html
- Ordered logistic cumulative/category formulation: https://mc-stan.org/docs/functions-reference/bounded_discrete_distributions.html
- Guo et al., calibration: https://proceedings.mlr.press/v70/guo17a.html
- SingPAD paper: https://educationaldatamining.org/EDM2024/proceedings/2024.EDM-short-papers.30/index.html
- Christie et al., uncertainty-preserving KT: https://educationaldatamining.org/edm2024/proceedings/2024.EDM-posters.108/index.html
- Ding et al., multimodal KT: https://arxiv.org/abs/2111.04497
- ES-KT-24: https://arxiv.org/abs/2409.10244
- JSON Schema string formats: https://json-schema.org/understanding-json-schema/reference/string
- Cited Tunisian law text, inspected as a source rather than a current-compliance determination: https://www.ins.tn/sites/default/files/2020-04/Loi%2063-2004%20Fr.pdf
