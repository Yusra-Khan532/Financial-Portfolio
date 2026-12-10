-- Task #621, pack 06 (Glossary parts: Where to find it on FinLit, Worked example): switch p1_gloss on, as 198 said each pack's pull request
-- does, only while no administrator has set it by hand. Checked first at 1440 and 390 px, light and dark; Console > Feature switches turns it off.
UPDATE feature_flags SET enabled = true, updated_at = now() WHERE name = 'p1_gloss' AND updated_by IS NULL;
