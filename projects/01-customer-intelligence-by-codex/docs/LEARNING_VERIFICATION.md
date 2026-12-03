# Company decision memory — 12 November 2026

## Implemented

Company/customer knowledge imports with deal and segment metadata; whole-record bounded retrieval; append-only human decisions; linked outcome events; automatic reassessment of every latest decision during each explicitly started learning cycle; saved previous-cycle comparison; decision entry UI; two-round synthetic demonstration; report export. The model is not retrained. No scheduled ingestion or automatic background analysis is implemented.

## Actual execution

Study study_a27128b2eb074977. Round one run_77662e5f820f41d1: 5,267 total model tokens. Round two run_37d2388edcca4bda: 9,956 tokens. Both completed with one gpt-4.1 request each, no search tools. Nine initial records, four later records, all explicitly synthetic. Six fictional deals with competing maintenance, budget, timing and technical-owner circumstances. Source groups do not establish real customers.

The script recorded a simulated accepted scope-clarification decision and linked a synthetic stalled-deal observation. Round two cited two newly added source records in its reassessment and retained the original ownership-clarity action while recommending assessment of buyer technical ownership. A revision is not forced merely to make the demo dramatic. No measured commercial improvement or general intelligence gain is established.

The UI subsequently recorded a real demonstration-review action: postpone a qualification recommendation until validated. This is a labelled demo decision, not a real company decision. It was added after round two and is not retroactively injected into the frozen round-two snapshot/report. A subsequent cycle will consider it.

## Checks

27 offline tests pass, including the prior 22 checks and five new memory tests. Coverage includes: decision persistence between cycles and immutable earlier snapshots; new-source detection; foreign recommendation/source rejection; outcome evidence/previous-event requirements; append-only supersession and duplicate branch rejection; repeated round-two imports deduplicated; visible failures for missing reassessments or unknown passages; retrieval-budget exclusions; and rejection of recommendations backed only by company text. JavaScript syntax checks pass.

Browser: reopened saved fictional study, displayed second-cycle summary/reassessment and source links, entered a postponed decision with rationale/owner/intended outcome, and observed it in the persistent ledger. The saved UI distinguishes generated advice from human inputs. Screenshot outputs/learning-memory.jpg. The new report renderer includes recommendations, evidence, reassessments and the decision history captured in the run snapshot.

## Honest remaining errors

Human spot-check found that the model describes some buyers as withdrawing; supplied observations show hesitation/stalling and stated needs, not observed withdrawal. Some evaluation fields are vague rather than executable tests. In the historical live execution, the proposal was incorrectly classified as customer evidence; new imports now classify proposals as company evidence, preventing company-only recommendations from passing the customer-evidence gate. The saved example retains its original metadata and explicit engineering review notes. Source-classification correction was checked offline, not through another paid execution.

This learning mode is one structured model analysis with deterministic checks, not the earlier multi-stage skeptical-review workflow. Its semantic quality has not been benchmarked against a strong single-prompt baseline. Earlier 3/5 review evaluations apply to the earlier reviewer, not as a score for this new mode. No quality improvement percentage is claimed.

Lexical retrieval can miss relevant records. Omitted source IDs are exposed; records longer than the retrieval budget can be omitted. Very large documents should be supplied as contextual excerpts. Recommendations remain hypotheses, accepted decisions remain choices, and outcomes remain observations. All synthetic fixtures demonstrate mechanics only. Real-company benefit requires authorised data and user evaluation.
