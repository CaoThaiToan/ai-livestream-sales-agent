# Task 1 scoped rereview — round 1

Status: complete; both original P2 findings closed.

Reviewed range: `e3a80e1..8ba7ea3`; fix commit `8ba7ea3d42411b6a242c616d7489ccabcf0abe83`. Read the appended implementation report and the complete supplied fix diff. Scope was the two original findings and breakage caused by their fixes. No substantive new finding was found in this scope.

**Spec verdict: approved.** Content comparisons now exclude noncontent from all content result/incomplete counts while retaining the full planned cohort. Invalid Week8 status rejection is enforced before output/provider configuration without rewriting authored composite/operation statuses.

**Quality verdict: approved.** The fixes are focused, preserve the original source/rubric bytes, and add behavioral coverage for both directions of comparison and both offline/services validation boundaries. No additional fix round is requested.

## Closure of original findings

1. **P2 content comparison cohort — closed.** `compare_runs` derives its content cohort from manifest case roles and assigns `content=null` to noncontent pairs before grading. The counters omit these null values, including content incomplete coverage. All50 pairs and overall planned/attempted/missing coverage remain intact. Tests now assert31 jointly unrun content-incomplete cases, retain50 pairs, and exercise reviewed fail-to-pass and pass-to-fail labels on all50 observations: content counts only31; flow/retrieval count50; audio remains50 incomplete. The historical optional-suites-absent path retains30 overall pairs with21 content cases. Summary content filtering from the original change remains in place.

2. **P2 Week8 gold status validation — closed.** `_suites` calls `validate_week8_statuses` immediately after the inherited exact-ID/group validator, before settings/provider configuration or output creation. Content allows the unchanged four agent status values and the exact authored `ok / no_data` composite. Every F/E case requires its authored operation status. A focused read of the actual Week8 CSV confirmed all nine operation constants match the authored values, including `accepted -> duplicate`, `accepted xL -> rejected/full ở L+1`, `tts_error / tts_no_audio`, and `session_disconnected / failed`; A01 retains `ok / no_data`. The validator neither normalizes nor mutates the rows. Positive coverage verifies raw Week8 snapshot/hash/status preservation, and negative coverage checks arbitrary, operation-only, wrong-composite, every F/E, and truncated operation statuses in both execution modes, with isolated output paths and a provider-not-called assertion. Reusing the agent status constant for K9 leaves its allowed enum unchanged. The separate Week7/8 preparation loader and raw golds are untouched.

## Evidence inspected

No suites were rerun. The retained RED logs establish the original behavior: `fixround1-red.log` has2 historical comparison failures; `fixround1-suites-red-isolated.log` has33 assertion failures, including50-versus31 comparison counts, malformed offline golds proceeding, and provider configuration reached for malformed service golds. The isolated RED avoids masking failures through reused output paths/provider setup.

`fixround1-green.log` reports47 tests/OK in1.929s. `fixround1-full.log` reports421 tests/OK in9.902s with2 optional installed-native SDK skips, so419 passed. These are the same optional collector-boundary skips previously exercised successfully in the native interpreter; this validation/comparison-only fix does not change that boundary. All five current changed-file hashes match `task-1-fixround1-fingerprint.json`, which pins the fix commit above.

Warning disposition remains scoped and unchanged: aiohttp AppKey/state-mutation notices arise in existing HTTP/dispatcher fixtures; the two asyncio debug notices concern existing dispatcher tasks taking0.198s/0.140s and are not acceptance/performance measurements. Queue/agent/TTS/storage/trace diagnostics remain attached to injected-failure tests. There is no new ResourceWarning or warning suppression in the fix. None of these diagnostics is treated as an actual provider run, human acceptance, or a fix failure.

## Scope ledger

No additional unrelated observation was raised. The previously recorded K9-05/K9-09/L9-08 rubric/context issues and remaining human/audio acceptance stay in their existing ledger; this approval does not close or reinterpret them.

Only this ignored rereview artifact was written. No suite rerun, source change, Git mutation, service/provider call, private capture read, install, server/GPU startup, or subagent was used.
