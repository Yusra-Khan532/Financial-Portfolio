# 07 · The server

**One field.** `finlit-platform/backend/finlit/auth/routes.py`, `PrefsIn`:

```python
navPins: List[Annotated[str, StringConstraints(pattern=r"^/[a-z0-9/#-]{1,60}$")]] = Field(default_factory=list, max_length=8)
```

It keeps the pages a member pinned with the rest of the preferences, so the pins follow the member to every device. No new address, no new table, nothing to migrate: preferences are saved as one record.

| Sent | Answer |
|---|---|
| up to eight addresses inside the site | 200, kept in the order sent |
| no `navPins` (a page from before the release) | 200, no pins |
| nine or more, a full web address, a capital letter, a question mark, a plain word | 422 |

The test is in `tests/test_auth.py`. The page cleans the list with the same pattern and the same limit before it sends it (`src/lib/prefs.ts`), so a member never sees the 422.

**Order of release:** server first or together. The old server does not know the field and drops it, so with the pages first a member's pins would be gone at the next visit.

**One thing to know:** an old page still open in a tab during the release saves preferences without `navPins`. If that member pinned something on another device in those minutes, the old tab's next save clears it. A reload ends it.

**Tried:** `test_auth.py` 52 passed, and the 31 test files of the server that touch preferences or a member's saved state, 480 passed. The whole server suite was not run to the end here; run it once before the release.
