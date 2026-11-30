import LeanTlaDemo.QueueRouter
import LeanTlaDemo.RetryLogic

open LeanTlaDemo

def parseOutcome (s : String) : Outcome :=
  if s.trim == "ok" then .ok else .err

def outcomeStr : Outcome → String
  | .ok => "ok"
  | .err => "err"

def printDemoSummary : IO Unit := do
  IO.println "=== Lean 4 Formal Proofs Verified (via `lake build`) ==="
  IO.println "QueueRouter.lean:"
  IO.println "  - enqueue_other_unchanged : enqueue for c1 leaves c2's queue untouched"
  IO.println "  - dequeue_other_unchanged : dequeue for c1 leaves c2's queue untouched"
  IO.println "  - dequeue_fifo            : dequeue returns head of client's queue (FIFO)"
  IO.println "  - route_isolation         : dequeued message always belongs to queue owner"
  IO.println "RetryLogic.lean:"
  IO.println "  - retries_bounded         : total attempts <= maxRetries + 1 (<= 4 for maxRetries=3)"
  IO.println "  - success_stops_early     : first .ok stops retries immediately"
  IO.println "  - all_fail_returns_err    : exhausting retries on .err returns .err"
  IO.println "  - pick_other_ne           : retry server is strictly different from failed server"
  IO.println ""
  IO.println "=== Concrete Runtime Checks ==="

  let q0 : QueueMap := fun _ => []
  let q1 := enqueue q0 "c1" { clientId := "c1", seq := 1 }
  let q2 := enqueue q1 "c1" { clientId := "c1", seq := 2 }
  let q3 := enqueue q2 "c2" { clientId := "c2", seq := 1 }
  let (d1, _) := dequeue q3 "c1"
  let (d2, _) := dequeue q3 "c2"
  IO.println s!"dequeue(c1) = {repr d1}"
  IO.println s!"dequeue(c2) = {repr d2}"

  let okOnThird := runRetries (fun n => if n == 2 then .ok else .err) 3
  let allFail := runRetries (fun _ => .err) 3
  let nextMs := pickOtherServer ["ms1", "ms2", "ms3"] "ms1"
  IO.println s!"runRetries(ok on 3rd try, max=3) = {repr okOnThird}"
  IO.println s!"runRetries(all err, max=3)         = {repr allFail}"
  IO.println s!"pickOtherServer([ms1,ms2,ms3], ms1) = {repr nextMs}"

def main (args : List String) : IO Unit := do
  match args with
  | ["--oracle-retries", maxStr, outcomesCsv] =>
    match maxStr.toNat? with
    | none =>
      IO.eprintln s!"Invalid maxRetries: {maxStr}"
      IO.Process.exit 2
    | some maxRetries =>
      let outcomes := (outcomesCsv.splitOn ",").map parseOutcome
      let tryFn : Nat → Outcome := fun n => outcomes[n]?.getD .err
      let res := runRetries tryFn maxRetries
      IO.println s!"{outcomeStr res.outcome},{res.attempts}"
  | ["--oracle-pick", failed, serversCsv] =>
    let servers := (serversCsv.splitOn ",").map String.trim |>.filter (· != "")
    match pickOtherServer servers failed with
    | some chosen => IO.println chosen
    | none =>
      IO.eprintln "No other server available"
      IO.Process.exit 1
  | [] => printDemoSummary
  | _ =>
    IO.eprintln "Usage: lean-tla-demo [--oracle-retries <max> <ok,err,...> | --oracle-pick <failed> <s1,s2,...>]"
    IO.Process.exit 2
