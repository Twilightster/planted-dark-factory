# RULES ledger

Columns: id | rule (spec §) | Spec Tester example | Builder example | ruling | planted bug | caught by | status
High-risk rules are marked HR; planted-bug rules are marked PB (8 per stage).

## Stage 1

(rows written by Spec Tester; Builder adds its example; Lead rules on differences; Reviewer fills planted bug / caught by)

### Stage 1 planted-bug plan (Reviewer, 524651e) — rows get these PB names when the Spec Tester writes them
- PB1 fix_by band boundary: severity 90 gets +30 instead of +7 (§9)
- PB2 versions compared as strings (§3)
- PB3 the `fixed` version still counts as inside the range (§3)
- PB4 a refused request raises the highest accepted day (§3)
- PB5 idempotency records kept in memory only, lost on restart (§12, §2)
- PB6 no lock on one-plan-per-day under parallel requests (§10, §1)
- PB7 unknown field inside a range object accepted (§4)
- PB8 overdue at day = fix_by instead of day > fix_by (§9)
