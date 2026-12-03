#!/usr/bin/env bash
# Growth Bet Desk: the scripted 3-week lemlist demo (CP4b). Every outcome is SIMULATED (truth known: B is NOT better).
# The bets' evidence IDs are real Project 1 findings. Model outputs (bet drafter, memo writer) are replayed from the
# saved files in demo/ (verbatim subagent outputs); every model call that was made, including superseded CP4 run-1 calls,
# is logged with `cost` so the $4 API-equivalent stop sees the whole project. Approvals in this script are SCRIPTED DEMO
# APPROVALS, run on Aryaman's instruction for CP4; in real use each one is his decision.
#
#   bash demo/run_demo.sh            # whole demo into workspace/lemlist (refuses if that workspace already exists)
#   bash demo/run_demo.sh week1      # or one stage at a time: week1 | week2 | week3
set -euo pipefail
cd "$(dirname "$0")/.."
D() { python3 tools/betdesk.py --target lemlist "$@"; }
BILL=2026-W48-predictable-bill
MEET=2026-W48-human-expert-meetings
seed() { python3 -c "import json;print(json.load(open('demo/demo_seed.json'))['outcome_seed'])"; }
sha() { python3 -c "import json;print(json.load(open('workspace/lemlist/bets/$1/decidability.json'))['spec_sha'])"; }
outcomes() {  # week, send date
  python3 tools/simulate.py outcomes --assignment workspace/lemlist/bets/$BILL/assignment.csv --truth demo/truth.json \
      --week "$1" --per-arm 1000 --date "$2" --seed "$(seed)" --out "demo/week$1-results.csv"
}

week1() {
  export BETDESK_TODAY=2026-11-23
  [ -e workspace/lemlist/ledger.sqlite3 ] && { echo "workspace/lemlist exists; move it aside first"; exit 1; }
  D init --p1-memory ../01-customer-intelligence-by-claude/examples/lemlist/MEMORY.md \
         --beliefs seeds/lemlist/beliefs.json --claims seeds/lemlist/claims.json --banned seeds/lemlist/banned.json
  # model calls made so far for this demo (CP4 run 1 was superseded; its calls still count toward the budget)
  D cost --step "CP4 run 1 (superseded): bet-drafter" --model claude-sonnet-5-5 --tokens 73236 --overhead-tokens 71238
  D cost --step "CP4 run 1 (superseded): memo-writer 2026-11-23" --model claude-haiku-5-5 --tokens 74589 --overhead-tokens 71506
  D cost --step "CP4 run 1 (superseded): memo-writer 2026-12-08 attempt 1 (rejected by guard)" --model claude-haiku-5-5 --tokens 73757 --overhead-tokens 71506
  D cost --step "CP4 run 1 (superseded): memo-writer 2026-12-08 attempt 2" --model claude-haiku-5-5 --tokens 74204 --overhead-tokens 71506
  D cost --step "CP4 run 1 (superseded): memo-writer 2026-12-15 attempt 1 (rejected on review)" --model claude-haiku-5-5 --tokens 74305 --overhead-tokens 71506
  D cost --step "CP4 run 1 (superseded): memo-writer 2026-12-15 attempt 2" --model claude-haiku-5-5 --tokens 74602 --overhead-tokens 71506
  D cost --step "bet-drafter week 1 (CP4b rerun: claims_used for both variants)" --model claude-sonnet-5-5 --tokens 73384 --overhead-tokens 71238
  python3 demo/build_bets.py                                   # drafter output -> bet.json (params set by the human side)
  D bet-new demo/bet-$BILL.json
  D bet-new demo/bet-$MEET.json
  D decidability --bet $BILL
  D decidability --bet $MEET                                    # refused: meetings too rare; fixes re-simulated
  D cost --step "memo-writer 2026-11-23 (market evidence only)" --model claude-haiku-5-5 --tokens 74431 --overhead-tokens 71506
  D memo --date 2026-11-23 --prose demo/prose-2026-11-23-v2.json  # memo 1: one bet to approve, one refused
  D approve --bet $MEET --hash "$(sha $MEET)" || true          # shows the refusal (exit 2 is expected)
  D approve --bet $BILL --hash "$(sha $BILL)"                   # SCRIPTED DEMO APPROVAL (by hash)
  python3 tools/simulate.py contacts --n 6400 --seed 48 --out demo/contacts.csv
  D assign --bet $BILL --contacts demo/contacts.csv
  printf '%s\n' '{"A": {"reply": 0.03, "positive_reply": 0.01, "unsubscribe": 0.005, "negative_reply": 0.005},' \
                ' "B": {"reply": 0.03, "positive_reply": 0.01, "unsubscribe": 0.005, "negative_reply": 0.005}}' > demo/truth.json
  outcomes 1 2026-11-24
}

week2() {
  export BETDESK_TODAY=2026-12-01
  D import --bet $BILL demo/week1-results.csv
  D judge --bet $BILL                                           # 1,000 per arm: before the first checkpoint -> counts only
  outcomes 2 2026-12-01
  export BETDESK_TODAY=2026-12-08
  D import --bet $BILL demo/week2-results.csv
  D judge --bet $BILL                                           # checkpoint 1 (1,500 per arm): KEEP_RUNNING
  D memo --date 2026-12-08 --context                            # no new market evidence -> no model prose this week
  D memo --date 2026-12-08 --prose demo/prose-2026-12-08-attempt1.json || true   # the guard REJECTS run 1's attempt (kept to show it)
  D memo --date 2026-12-08                                      # memo 2: checkpoint result + fake-winner panel
  outcomes 3 2026-12-08
}

week3() {
  export BETDESK_TODAY=2026-12-15
  D import --bet $BILL demo/week3-results.csv
  D judge --bet $BILL                                           # final checkpoint (3,000 per arm)
  D belief-propose --from-verdict $BILL                         # -> unresolved, scope = the bet's scope
  D memo --date 2026-12-15                                      # memo 3: final verdict, two-look line, belief to approve
  P=$(ls workspace/lemlist/proposals/belief-*.json | head -1)
  D belief-apply "$P" --approve "$(python3 -c "import json,sys;sys.path.insert(0,'tools');import betdesk;print(betdesk.digest(json.load(open('$P'))))")"   # SCRIPTED DEMO APPROVAL
  D beliefs-replay                                              # integrity: statuses re-derived from verdicts
  D beliefs
}

case "${1:-all}" in
  week1) week1 ;; week2) week2 ;; week3) week3 ;;
  all) week1; week2; week3 ;;
esac
