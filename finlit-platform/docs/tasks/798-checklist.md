# Task #798: a request the provider turns down unread no longer uses a call of the day

Seen live on 18 Dec 2026: gemini-card used all 20 of its day's calls on HTTP 404 (a retired model id) without one answer.

- [x] Reproduced live: Console > AI quotas showed gemini-card 20 of 20 (20 failed, 0 quota), gemini-light 21 failed. The canary note: "HTTP 404: This model models/gemini-2.5-flash-lite is no longer available to new users".
- [x] Model ids fixed in the Console (gemini-light `gemini-3.5-flash-lite`, canary 5 of 5; gemini-card `gemini-3.6-flash`).
- [x] Router: a ProviderError with HTTP 400, 401, 403 or 404 (a quota error is never one) gives its call back to the day and the minute counters (`Quota.give_back`).
- [x] An answer, a timeout, a 5xx and a quota error stay counted.
- [x] Console > AI quotas still counts the call under failed.
- [x] Test: 7 refusals with a cap of 5 spend nothing; a 500 and a timeout count; a good answer then counts (`test_world_ai_router.py`).
- [x] WORLD.md D143.
- [ ] CI green, merged, live: after the deploy, Console > AI quotas Used matches the answered and 5xx calls only.
