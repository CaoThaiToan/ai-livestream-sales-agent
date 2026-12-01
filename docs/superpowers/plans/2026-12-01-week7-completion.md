# Week7 Completion Implementation Plan

> Execute the user's authorized week7 work using focused TDD and independent review. Week8 is planning only.

**Goal:** Finish queue lifecycle, Quynh adapter and runnable simulated input on the current published baseline.
**Spec:** docs/superpowers/specs/2026-12-01-week7-completion.md
**Architecture:** One queue worker per avatar, request-bound metadata/cancellation, existing agent/TTS/avatar, CLI HTTP source.

- [x] Verify baseline48tests, isolate worktree and restore onlyweek7 delta.
- [x] Queue owner: failing tests then fixes for active/request-bound completion, timeout/cancel, bounded hung calls, session cleanup and timezone validation.
- [x] Speech owner: failing tests then safe LLM/TTS failures, complete shortaudio, cancelled frame suppression and serializable metadata.
- [x] Adapter owner: failing tests then strict Quynh event normalizer and replayCLI with dry-run/token and duplicate preservation.
- [x] Coordinator: HTTP acceptance, session/error/payload handling, regression protection and10case evidence/template.
- [x] Run combined unit/mock/HTTP tests, attempt realservice/headlessWebRTC checks when available, document actual limits and request focused review.
- [x] Save completed week7code/evidence and detailed week8N8–N14plan without executing week8.

Final verification: 157 unit/integration tests green, 20/20 strict mock benchmark, independent review without substantive blockers. The first real HoaiMy run failed at upstream TTS and is preserved; isolated Edge7.4.2 improves failure reporting/bounded retries but did not restore that long Vietnamese voice. The explicitly labeled EmmaMultilingual technical run passed ten unique cases plus one duplicate over600seconds; human audibility, pronunciation, live five-comment burst observation and a second-device check remain separate acceptance items. Code saved at7e498d5; week8plan and Word export prepared, without week8UI/operator controls.
