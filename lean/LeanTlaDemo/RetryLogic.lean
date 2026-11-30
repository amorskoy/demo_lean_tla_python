/-
  RetryLogic.lean
  Formalizes MC's bounded retry state machine and server selection, proving:
  1. Total attempts are bounded by `maxRetries + 1` (4 attempts when maxRetries = 3).
  2. First `ok` stops retries immediately.
  3. Exhausting all attempts on `err` returns `err`.
  4. `pickOtherServer` never selects the failed server.
-/

namespace LeanTlaDemo

inductive Outcome where
  | ok
  | err
  deriving DecidableEq, Repr

structure RetryResult where
  outcome : Outcome
  attempts : Nat
  deriving DecidableEq, Repr

def runRetriesAux (tryAttempt : Nat → Outcome) : Nat → Nat → RetryResult
  | 0, attempt =>
    { outcome := tryAttempt attempt, attempts := attempt + 1 }
  | rem + 1, attempt =>
    match tryAttempt attempt with
    | .ok => { outcome := .ok, attempts := attempt + 1 }
    | .err => runRetriesAux tryAttempt rem (attempt + 1)

def runRetries (tryAttempt : Nat → Outcome) (maxRetries : Nat) : RetryResult :=
  runRetriesAux tryAttempt maxRetries 0

theorem runRetriesAux_attempts_le (tryAttempt : Nat → Outcome) (rem attempt : Nat) :
    (runRetriesAux tryAttempt rem attempt).attempts ≤ attempt + rem + 1 := by
  induction rem generalizing attempt with
  | zero =>
    simp [runRetriesAux]
  | succ r ih =>
    unfold runRetriesAux
    cases tryAttempt attempt with
    | ok =>
      simp
    | err =>
      simp
      have h := ih (attempt + 1)
      omega

theorem retries_bounded (tryAttempt : Nat → Outcome) (maxRetries : Nat) :
    (runRetries tryAttempt maxRetries).attempts ≤ maxRetries + 1 := by
  have h := runRetriesAux_attempts_le tryAttempt maxRetries 0
  simpa [runRetries] using h

theorem success_stops_early (tryAttempt : Nat → Outcome) (maxRetries : Nat)
    (h0 : tryAttempt 0 = .ok) :
    runRetries tryAttempt (maxRetries + 1) = { outcome := .ok, attempts := 1 } := by
  simp [runRetries, runRetriesAux, h0]

theorem all_fail_returns_err (tryAttempt : Nat → Outcome) (rem attempt : Nat)
    (herr : ∀ n, tryAttempt n = .err) :
    (runRetriesAux tryAttempt rem attempt).outcome = .err := by
  induction rem generalizing attempt with
  | zero => simp [runRetriesAux, herr]
  | succ r ih => simp [runRetriesAux, herr, ih]

def pickOtherServer (servers : List String) (failed : String) : Option String :=
  servers.find? (fun s => s != failed)

theorem pick_other_ne (servers : List String) (failed chosen : String)
    (h : pickOtherServer servers failed = some chosen) : chosen ≠ failed := by
  unfold pickOtherServer at h
  induction servers with
  | nil => simp at h
  | cons s ss ih =>
    simp [List.find?] at h
    split at h
    · rename_i hne
      injection h with hEq
      subst hEq
      simp_all
    · exact ih h

end LeanTlaDemo
