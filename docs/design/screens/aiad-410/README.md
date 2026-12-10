# AIAD-410 screenshots

Taken with `frontend/e2e/screens/aiad-410.spec.ts` (mocked API, synthetic data). Reference: board 10, template C, and `../aiad-202/non-admin-1280.png`.

Files: `aiad-202-non-admin-1280.png`, `non-admin-1280.png`, `non-admin-200pct.png`, `cards-1280.png`, `cards-200pct.png`.

Differences from the AIAD-202 screenshots:
- No-access title is "Only Admins can open this page." (was "No access"), because a Management-only user is in a group. Body text says the Admin role is missing.
- The sign-in link is gone, because a new sign-in does not change the role.
- Cards name each entity type with the singular for 1 and the plural otherwise (for example "1 company", "2 deal-company links").
