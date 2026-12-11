-- Task #542 (the team's dev pack 5.4.2, item M2, 5 Dec 2026): the team's own test posts on the forum go. Matched on the exact title and opening
-- text the team named (spacing aside), thread starters only, so a member's post that only looks alike is never touched. Their replies, votes and
-- reports go with them (ON DELETE CASCADE). Idempotent: a second run finds nothing.
-- "Shall we buy this stock", named as their sibling "if it is a test", is not matched: its author, date and text could not be checked from outside
-- the server (the boards are for signed-in members only). If it is a reply inside one of these two threads it goes with its thread; if it is a
-- discussion of its own, a moderator removes it in the forum (Remove) once the team confirms it is a test.
DELETE FROM forum_posts
 WHERE thread_id IS NULL
   AND (btrim(regexp_replace(title, '\s+', ' ', 'g')), btrim(regexp_replace(body, '\s+', ' ', 'g'))) IN (
        ('dicussion', 'hello nifty hiiinnnnnnn'),
        ('Is this stock reliable for a long run', 'Please let us know your thoughs'));
