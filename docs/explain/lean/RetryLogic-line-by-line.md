# `RetryLogic.lean` — Line-by-Line Explanation

Source: `lean/LeanTlaDemo/RetryLogic.lean`

| Line | Lean 4 Code | Explanation |
|---:|---|---|
| 1 | `/-` | Opens a multi-line block comment in Lean 4 (paired with `-/` on line 8). |
| 2 | `  RetryLogic.lean` | Comment text: file name. |
| 3 | `  Formalizes MC's bounded retry state machine and server selection, proving:` | Comment text: high-level purpose of the module. |
| 4 | `  1. Total attempts are bounded by \`maxRetries + 1\` (4 attempts when maxRetries = 3).` | Comment text: property 1 (attempt upper bound). |
| 5 | `  2. First \`ok\` stops retries immediately.` | Comment text: property 2 (early termination on success). |
| 6 | `  3. Exhausting all attempts on \`err\` returns \`err\`.` | Comment text: property 3 (failure propagation when all retries fail). |
| 7 | `  4. \`pickOtherServer\` never selects the failed server.` | Comment text: property 4 (failover server selection excludes the failed server). |
| 8 | `-/` | Closes the multi-line block comment. |
| 9 | *(blank)* | Visual separator. |
| 10 | `namespace LeanTlaDemo` | Opens the `LeanTlaDemo` namespace. All definitions and theorems until `end LeanTlaDemo` live under `LeanTlaDemo.*`. |
| 11 | *(blank)* | Visual separator. |
| 12 | `inductive Outcome where` | Declares an inductive (sum/enum) type named `Outcome` representing the result of an attempt. |
| 13 | `  \| ok` | Constructor `Outcome.ok` (success). |
| 14 | `  \| err` | Constructor `Outcome.err` (failure). |
| 15 | `  deriving DecidableEq, Repr` | Automatically synthesizes decidable equality (`DecidableEq`) and string representation (`Repr`) instances for `Outcome`. |
| 16 | *(blank)* | Visual separator. |
| 17 | `structure RetryResult where` | Declares a record/product type named `RetryResult` summarizing a retry run. |
| 18 | `  outcome : Outcome` | Field `outcome` recording the final `Outcome` (`ok` or `err`). |
| 19 | `  attempts : Nat` | Field `attempts` recording how many attempts were executed (`Nat`). |
| 20 | `  deriving DecidableEq, Repr` | Automatically synthesizes `DecidableEq` and `Repr` instances for `RetryResult`. |
| 21 | *(blank)* | Visual separator. |
| 22 | `def runRetriesAux (tryAttempt : Nat → Outcome) : Nat → Nat → RetryResult` | Defines recursive helper `runRetriesAux` taking an oracle/callback `tryAttempt` (mapping 0-based attempt index to `Outcome`), remaining retries `rem : Nat`, and current `attempt : Nat`. |
| 23 | `  \| 0, attempt =>` | Base case (`rem = 0`, no retries left after this attempt). |
| 24 | `    { outcome := tryAttempt attempt, attempts := attempt + 1 }` | Executes `tryAttempt attempt` and returns that outcome with total attempts `attempt + 1`. |
| 25 | `  \| rem + 1, attempt =>` | Recursive case (`rem + 1` retries remaining). |
| 26 | `    match tryAttempt attempt with` | Evaluates the current attempt `attempt`. |
| 27 | `    \| .ok => { outcome := .ok, attempts := attempt + 1 }` | If `.ok`, stops immediately and returns `.ok` with `attempt + 1` total attempts. |
| 28 | `    \| .err => runRetriesAux tryAttempt rem (attempt + 1)` | If `.err`, decrements remaining retries to `rem` and recurses with `attempt + 1`. |
| 29 | *(blank)* | Visual separator. |
| 30 | `def runRetries (tryAttempt : Nat → Outcome) (maxRetries : Nat) : RetryResult :=` | Defines the public entry point `runRetries` given `tryAttempt` and `maxRetries`. |
| 31 | `  runRetriesAux tryAttempt maxRetries 0` | Starts the retry loop with `rem = maxRetries` and initial attempt index `0`. |
| 32 | *(blank)* | Visual separator. |
| 33 | `theorem runRetriesAux_attempts_le (tryAttempt : Nat → Outcome) (rem attempt : Nat) :` | Declares helper theorem `runRetriesAux_attempts_le` bounding attempts for arbitrary `rem` and `attempt`. |
| 34 | `    (runRetriesAux tryAttempt rem attempt).attempts ≤ attempt + rem + 1 := by` | States that total attempts never exceed `attempt + rem + 1`, and enters tactic mode (`by`). |
| 35 | `  induction rem generalizing attempt with` | Performs induction on `rem`, keeping `attempt` universally quantified in the induction hypothesis (`ih`). |
| 36 | `  \| zero =>` | Base case `rem = 0`. |
| 37 | `    simp [runRetriesAux]` | Unfolds `runRetriesAux` at `0`: `attempt + 1 ≤ attempt + 0 + 1` closes by `simp`. |
| 38 | `  \| succ r ih =>` | Inductive step `rem = r + 1` with induction hypothesis `ih : ∀ attempt, ...`. |
| 39 | `    unfold runRetriesAux` | Expands `runRetriesAux` for `r + 1`. |
| 40 | `    cases tryAttempt attempt with` | Case-splits on whether `tryAttempt attempt` is `ok` or `err`. |
| 41 | `    \| ok =>` | Success branch: `runRetriesAux` returns `attempts := attempt + 1`. |
| 42 | `      simp` | Simplifies `attempt + 1 ≤ attempt + (r + 1) + 1`, which holds trivially. |
| 43 | `    \| err =>` | Failure branch: `runRetriesAux` recurses to `runRetriesAux tryAttempt r (attempt + 1)`. |
| 44 | `      simp` | Simplifies the goal to `(runRetriesAux tryAttempt r (attempt + 1)).attempts ≤ attempt + (r + 1) + 1`. |
| 45 | `      have h := ih (attempt + 1)` | Instantiates `ih` at `attempt + 1`, giving `... ≤ (attempt + 1) + r + 1`. |
| 46 | `      omega` | Linear arithmetic decision procedure closes the goal from `h`. |
| 47 | *(blank)* | Visual separator. |
| 48 | `theorem retries_bounded (tryAttempt : Nat → Outcome) (maxRetries : Nat) :` | Declares top-level bound theorem `retries_bounded`. |
| 49 | `    (runRetries tryAttempt maxRetries).attempts ≤ maxRetries + 1 := by` | States that `runRetries` performs at most `maxRetries + 1` attempts (initial try + `maxRetries` retries). |
| 50 | `  have h := runRetriesAux_attempts_le tryAttempt maxRetries 0` | Specializes `runRetriesAux_attempts_le` to `rem = maxRetries` and `attempt = 0`. |
| 51 | `  simpa [runRetries] using h` | Unfolds `runRetries` and simplifies `0 + maxRetries + 1` to `maxRetries + 1`, closing the goal with `h`. |
| 52 | *(blank)* | Visual separator. |
| 53 | `theorem success_stops_early (tryAttempt : Nat → Outcome) (maxRetries : Nat)` | Declares theorem `success_stops_early`. |
| 54 | `    (h0 : tryAttempt 0 = .ok) :` | Hypothesis `h0`: the very first attempt (`0`) succeeds. |
| 55 | `    runRetries tryAttempt (maxRetries + 1) = { outcome := .ok, attempts := 1 } := by` | Goal: even with `maxRetries + 1` retries available, `runRetries` immediately returns `.ok` after `1` attempt. |
| 56 | `  simp [runRetries, runRetriesAux, h0]` | Unfolds `runRetries` and `runRetriesAux`, rewrites `tryAttempt 0` to `.ok`, and closes the equality. |
| 57 | *(blank)* | Visual separator. |
| 58 | `theorem all_fail_returns_err (tryAttempt : Nat → Outcome) (rem attempt : Nat)` | Declares theorem `all_fail_returns_err`. |
| 59 | `    (herr : ∀ n, tryAttempt n = .err) :` | Hypothesis `herr`: every attempt `n` returns `.err`. |
| 60 | `    (runRetriesAux tryAttempt rem attempt).outcome = .err := by` | Goal: `runRetriesAux` must return `.err` regardless of `rem` and `attempt`. |
| 61 | `  induction rem generalizing attempt with` | Inducts on `rem` with `attempt` generalized. |
| 62 | `  \| zero => simp [runRetriesAux, herr]` | Base case `0`: unfolds `runRetriesAux` and rewrites `tryAttempt attempt` via `herr`. |
| 63 | `  \| succ r ih => simp [runRetriesAux, herr, ih]` | Inductive step `r + 1`: unfolds `runRetriesAux`, takes the `.err` branch via `herr`, and closes via `ih`. |
| 64 | *(blank)* | Visual separator. |
| 65 | `def pickOtherServer (servers : List String) (failed : String) : Option String :=` | Defines `pickOtherServer`, taking a list of candidate `servers` and the `failed` server name, returning an `Option String`. |
| 66 | `  servers.find? (fun s => s != failed)` | Uses `List.find?` to return the first server `s` in `servers` where `s != failed` evaluates to `true` (or `none` if none exists). |
| 67 | *(blank)* | Visual separator. |
| 68 | `theorem pick_other_ne (servers : List String) (failed chosen : String)` | Declares theorem `pick_other_ne` for `pickOtherServer`. |
| 69 | `    (h : pickOtherServer servers failed = some chosen) : chosen ≠ failed := by` | Hypothesis `h`: `pickOtherServer` returned `some chosen`. Goal: `chosen ≠ failed`. |
| 70 | `  unfold pickOtherServer at h` | Expands `pickOtherServer` inside `h` to `(servers.find? (fun s => s != failed)) = some chosen`. |
| 71 | `  induction servers with` | Inducts on the list `servers`. |
| 72 | `  \| nil => simp at h` | Empty list `[]`: `List.find?` returns `none`, so `none = some chosen` is a contradiction that closes the goal. |
| 73 | `  \| cons s ss ih =>` | Non-empty list `s :: ss` with induction hypothesis `ih` for tail `ss`. |
| 74 | `    simp [List.find?] at h` | Unfolds one step of `List.find?`, producing an `if (s != failed) = true then some s = some chosen else ...` in `h`. |
| 75 | `    split at h` | Case-splits on the `if` condition inside `h`. |
| 76 | `    · rename_i hne` | In the `true` branch, names the condition `hne : (s != failed) = true`. |
| 77 | `      injection h with hEq` | Extracts `hEq : s = chosen` from `some s = some chosen`. |
| 78 | `      subst hEq` | Substitutes `s` with `chosen` (or vice versa). |
| 79 | `      simp_all` | Simplifies `hne` (`chosen != failed = true` → `chosen ≠ failed`) and closes the goal. |
| 80 | `    · exact ih h` | In the `false` branch, `h` reduces to `ss.find? ... = some chosen`, so `ih h` closes the goal. |
| 81 | *(blank)* | Visual separator. |
| 82 | `end LeanTlaDemo` | Closes the `LeanTlaDemo` namespace. |
