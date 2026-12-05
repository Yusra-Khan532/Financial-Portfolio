# Task #526: the sign-in heading (docs/TASK-PROMPT.md)

Task (workspace, Chinmay Jain, 4 Dec 2026, word for word): "in this y is not capital after comma" / "remove comma and full stop as show in red box".
The screenshot (sign-in page, dark) marks three things in red on the heading "Your research, your way.": the comma after "research", the small "y" of
"your way" and the full stop after "way".

| # | Point | Done | Evidence |
| --- | --- | --- | --- |
| 1 | "y is not capital": "your way" starts with a capital Y | yes | `526-shots/after-*.png`: "Your way"; `frontend/src/pages/Login526.test.tsx` |
| 2 | "remove comma" after "Your research" | yes | the same shots and test (no comma in the heading) |
| 3 | "remove ... full stop" after "your way" | yes | the same shots and test (no full stop) |
| 4 | The heading stays on two lines, the second in gold italic as before | yes | a line break keeps "Your research" over "Your way" at every width (without the comma the two would run together on a wide screen); measured 2 lines at 1920, 1440 and 390 px |
| 5 | Desktop and phone, light and dark; nothing else moves | yes | before (live) and after shots at 1920, 1440 and 390 px in light and dark; no sideways scroll, no console errors |

Before: `526-shots/before-desktop-dark.png`, `before-phone-light.png` (live, 5 Dec). The heading is on the sign-in page only (the same left column shows on
Create account); no other page, test or crawler page carries this text.
