# Week 5–6 Integration Plan

> **For agentic workers:** Use superpowers:executing-plans for this approved integration task.

**Goal:** Combine Quỳnh's commits `3eda6c9`, `84b3218` with Toản's lookup and timing work before the final browser acceptance test.

**Architecture:** Keep `agent.service.answer_question()` as the common entry point, the 15-product catalog as canonical, and the existing LiveTalking speech pipeline. Preserve week 7 separately at `92a9b87`.

**Tech Stack:** Python, unittest, aiohttp, CSV fixtures, existing Gemini and Edge TTS clients.

**Spec:** Existing `docs/integration_contract.md` and week 5–6 handoff reports.

## Constraints and review focus

- Preserve both authors' reports and historical measurements; never convert mock results into live evidence.
- Keep API keys scoped to their selected provider and never change the real `.env`.
- Reject malformed agent output and false positive grading of price, IDs and stock.
- Keep known model/specification questions in lookup context without accepting unknown models.
- Leave browser audio observations pending until an actual run; no social collector claimed.

## Tasks

- [x] Inspect GitHub branches and identify Quỳnh's two unmerged commits; save all week 7 work on a local branch.
- [x] Merge handoff files, resolve provider/report conflicts, and restore only week 6 timing.
- [x] Reproduce evaluator/lookup/contract defects with failing tests, apply focused fixes and rerun tests.
- [x] Run the imported 20-case mock benchmark to a new file, audit catalog and comment fixtures, preserve prior artifacts.
- [x] Review combined diff; publish joint status, source commits and an unfilled final acceptance sheet; verify and save the local integration commit.

## Verification

- Independent review: no remaining must-fix issues after three focused fixes.
- 48/48 unittest cases and 20/20 strict mock benchmark passed; Python compilation and git whitespace checks passed.
- 29 manual cases remain not_run/not_observed. No live API, server restart or browser audio acceptance in this task.
- Week 7 preserved separately; final integration saved locally, without pushing shared branches.
