#!/bin/bash
# (iii): a page title counted once per page (its first piece), with and without the cap and reference-set rarity
S=/tmp/claude-0/s/916893357088/scratchpad; V=$S/venv/bin/python; B=$S/wt_srch2/finlit-platform/backend; K=$B/finlit/learn/data/knowledge
cd $B; cp $S/measure/test_zz_kcplan_measure.py tests/ 2>/dev/null
run() { # set variant
  rm -rf $K; mkdir -p $K
  case $1 in all) cp $S/allk3/K*.json $K/;; grow) cp $S/allk3/K*.json $S/measure/standins/K*.json $K/;; none) ;; esac
  psql "postgresql://finlit:finlit@localhost:5432/postgres" -qc "DROP DATABASE IF EXISTS finlit_test" -c "CREATE DATABASE finlit_test OWNER finlit"
  out=$(KC_TITLE1=$T KC_VARIANT=$2 KC_KCAP=2 KCPLAN_OUT=$S/measure/t_${T}_$1_$2.json env -u ENVIRONMENT TEST_DB_TEMPLATE=0 TEST_DATABASE_URL=postgresql://finlit:finlit@localhost:5432/finlit_test TEST_REDIS_URL=redis://localhost:6379/0 timeout 3600 $V -m pytest -q -rfs -p no:cacheprovider tests/test_learn_640.py tests/test_learn_760_pieces.py tests/test_learn_pieces_844.py tests/test_learn_concepts.py tests/test_learn_pieces_gold_873.py tests/test_learn_faq_heading_entities.py tests/test_ask_873_cite.py tests/test_ladder_all_named_own.py tests/test_unlisted_806.py tests/test_zz_kcplan_measure.py 2>&1 | grep -E "^FAILED|^ERROR|^SKIPPED|passed|failed" | cut -c1-300 | tail -15)
  echo "== title-once=$T $1 $2"; echo "$out"
}
T=K run all V45; T=K run grow V0; T=K run grow V4; T=K run grow V45
rm -rf $K; echo ALLDONE
