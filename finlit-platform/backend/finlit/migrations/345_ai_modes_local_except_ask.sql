-- FinLit AI answer pipeline W1 (docs/finlit-ai/ANSWER-PIPELINE.md, the decision of 25 Dec 2026): the writer comes back for FinLit AI answers
-- ONLY. Before the global switch `ai_outside` (finlit/ai_modes.py) is turned on in Console > Data health > FinLit AI modes, every other feature
-- is set to "local" explicitly, so that switching it on lets only "ask" reach an outside model and every other feature stays local (a feature
-- without a row would otherwise run as "outside", migration 286's default).
--
-- Only a row in "outside" mode changes (to local, marked as set by this migration); a feature with no row is added as local. A value an
-- administrator set by hand is never overridden, with ONE exception: "outside" on a feature other than "ask" is set to local too, even when an
-- administrator chose it, because the decision of 25 Dec allows an outside model for answers only. An administrator can still choose it again
-- in the Console afterwards; this migration runs once. "local" and "off" are kept as they are, whoever set them. "ask" is not touched.
-- The keys are ai_modes.FEATURES without "ask" (guard: tests/test_writer_w1.py).
INSERT INTO ai_feature_modes (feature, mode, updated_by)
SELECT f, 'local', 'migration 345'
  FROM unnest(ARRAY[
        'prism_summary', 'rerank', 'query_vector', 'passage_vectors', 'retrieval_test', 'filing_articles', 'doc_kpis', 'concall_summary',
        'swot_wording', 'earnings_calls', 'company_brief', 'answer_check', 'factcheck', 'h2h', 'world_lines', 'world_classify', 'world_impact',
        'world_exposure', 'world_brief', 'router_canary'
       ]) AS f
ON CONFLICT (feature) DO UPDATE SET mode = 'local', updated_by = 'migration 345', updated_at = now()
 WHERE ai_feature_modes.mode = 'outside';
