# `QueueRouter.lean` — Line-by-Line Explanation

Source: `lean/LeanTlaDemo/QueueRouter.lean`

| Line | Lean 4 Code | Explanation |
|---:|---|---|
| 1 | `/-` | Opens a multi-line block comment in Lean 4 (paired with `-/` on line 7). |
| 2 | `  QueueRouter.lean` | Comment text: file name. |
| 3 | `  Formalizes MC's per-client FIFO queue routing and proves:` | Comment text: high-level purpose of the module. |
| 4 | `  1. Non-interference across clients (enqueue/dequeue for c1 never mutates c2).` | Comment text: property 1 (isolation of state updates). |
| 5 | `  2. Exact per-client FIFO dequeue order.` | Comment text: property 2 (head-of-list dequeue). |
| 6 | `  3. Client isolation (dequeued message always belongs to the queue's owner).` | Comment text: property 3 (ownership invariant preservation & safety). |
| 7 | `-/` | Closes the multi-line block comment. |
| 8 | *(blank)* | Visual separator. |
| 9 | `namespace LeanTlaDemo` | Opens the `LeanTlaDemo` namespace. All definitions and theorems until `end LeanTlaDemo` live under `LeanTlaDemo.*`. |
| 10 | *(blank)* | Visual separator. |
| 11 | `structure Msg where` | Declares a record/product type named `Msg` representing a routed message. |
| 12 | `  clientId : String` | Field `clientId` of type `String` identifying the owning client. |
| 13 | `  seq : Nat` | Field `seq` of type `Nat` (natural number: `0, 1, 2, ...`) for message sequence number. |
| 14 | `  deriving DecidableEq, Repr` | Automatically synthesizes a decidable equality instance (`DecidableEq`, allowing `=`/`≠` checks and `if` branching on `Msg`) and a string-representation instance (`Repr`, for `#eval`/debugging). |
| 15 | *(blank)* | Visual separator. |
| 16 | `abbrev QueueMap := String → List Msg` | Defines a transparent type alias `QueueMap` as a total function from client ID (`String`) to a list of messages (`List Msg`). Because it uses `abbrev` (reducible), Lean unfolds `QueueMap` automatically during typechecking and proofs. |
| 17 | *(blank)* | Visual separator. |
| 18 | `def enqueue (q : QueueMap) (c : String) (m : Msg) : QueueMap :=` | Defines `enqueue`, taking current queue state `q`, target client `c`, and message `m`, returning an updated `QueueMap`. |
| 19 | `  fun k => if k = c then q k ++ [m] else q k` | Returns a new function mapping any client `k`: if `k = c`, append `[m]` to the end of `q k` (FIFO tail insertion); otherwise leave `q k` unchanged. |
| 20 | *(blank)* | Visual separator. |
| 21 | `def dequeue (q : QueueMap) (c : String) : Option Msg × QueueMap :=` | Defines `dequeue`, taking `q` and client `c`, returning a pair (`×`): an optional dequeued message (`Option Msg`) and the updated `QueueMap`. |
| 22 | `  match q c with` | Pattern-matches on the list of messages currently queued for client `c`. |
| 23 | `  \| [] => (none, q)` | Empty queue case: returns `none` and leaves `q` unchanged. |
| 24 | `  \| m :: rest => (some m, fun k => if k = c then rest else q k)` | Non-empty queue case (`m` at head, `rest` as tail): returns `some m` (FIFO head removal) and a new map where `c` maps to `rest` and every other key `k` still maps to `q k`. |
| 25 | *(blank)* | Visual separator. |
| 26 | `def AllOwnedBy (q : QueueMap) : Prop :=` | Defines a proposition (`Prop`) representing the global ownership invariant for a `QueueMap`. |
| 27 | `  ∀ c m, m ∈ q c → m.clientId = c` | States that for every client `c` and every message `m` in `q c`, `m`'s `clientId` equals `c`. |
| 28 | *(blank)* | Visual separator. |
| 29 | `theorem enqueue_other_unchanged (q : QueueMap) (c1 c2 : String) (m : Msg)` | Declares theorem `enqueue_other_unchanged` with parameters `q`, `c1`, `c2`, `m`. |
| 30 | `    (h : c1 ≠ c2) : enqueue q c1 m c2 = q c2 := by` | Hypothesis `h : c1 ≠ c2`; goal is that enqueuing for `c1` leaves `c2`'s queue equal to `q c2`. Enters tactic mode (`by`). |
| 31 | `  simp [enqueue, Ne.symm h]` | Unfolds `enqueue` and simplifies `if c2 = c1 then ... else q c2` using `Ne.symm h` (`c2 ≠ c1`), closing the goal `q c2 = q c2`. |
| 32 | *(blank)* | Visual separator. |
| 33 | `theorem dequeue_other_unchanged (q : QueueMap) (c1 c2 : String)` | Declares theorem `dequeue_other_unchanged` with parameters `q`, `c1`, `c2`. |
| 34 | `    (h : c1 ≠ c2) : (dequeue q c1).2 c2 = q c2 := by` | Hypothesis `h : c1 ≠ c2`; `.2` projects the second component (the new `QueueMap`) of `(dequeue q c1)`. Goal: `c2`'s queue is unchanged. |
| 35 | `  unfold dequeue` | Expands the definition of `dequeue` in the goal so the `match q c1` becomes visible. |
| 36 | `  cases hq : q c1 with` | Performs case analysis on `q c1`, naming the equality `hq : q c1 = ...` in each branch. |
| 37 | `  \| nil => simp` | Empty branch (`q c1 = []`): the new map is `q`, so `q c2 = q c2` closes by `simp`. |
| 38 | `  \| cons m rest => simp [Ne.symm h]` | Non-empty branch (`q c1 = m :: rest`): simplifies `if c2 = c1 then rest else q c2` using `c2 ≠ c1` (`Ne.symm h`), closing the goal. |
| 39 | *(blank)* | Visual separator. |
| 40 | `theorem dequeue_fifo (q : QueueMap) (c : String) (m : Msg) (rest : List Msg)` | Declares theorem `dequeue_fifo` with queue `q`, client `c`, head `m`, and tail `rest`. |
| 41 | `    (h : q c = m :: rest) : (dequeue q c).1 = some m := by` | Hypothesis `h : q c = m :: rest`; `.1` projects the first component (`Option Msg`) of `dequeue q c`. Goal: it equals `some m`. |
| 42 | `  simp [dequeue, h]` | Unfolds `dequeue`, rewrites `q c` using `h`, evaluates the `match` to `some m`, and closes `some m = some m`. |
| 43 | *(blank)* | Visual separator. |
| 44 | `theorem enqueue_preserves_owned (q : QueueMap) (c : String) (m : Msg)` | Declares theorem `enqueue_preserves_owned` (inductive step for `AllOwnedBy` under `enqueue`). |
| 45 | `    (hq : AllOwnedBy q) (hm : m.clientId = c) : AllOwnedBy (enqueue q c m) := by` | Assumes `q` satisfies `AllOwnedBy` (`hq`) and the new message belongs to `c` (`hm`); goal is `AllOwnedBy (enqueue q c m)`. |
| 46 | `  intro k x hx` | Introduces arbitrary client `k`, message `x`, and membership hypothesis `hx : x ∈ enqueue q c m k`. Goal becomes `x.clientId = k`. |
| 47 | `  unfold enqueue at hx` | Expands `enqueue` inside `hx`, turning it into `x ∈ (if k = c then q k ++ [m] else q k)`. |
| 48 | `  by_cases hkc : k = c` | Splits into two cases: `hkc : k = c` and `hkc : k ≠ c`. |
| 49 | `  · subst hkc` | In the `k = c` branch, substitutes `k` with `c` everywhere. |
| 50 | `    simp at hx` | Simplifies `if c = c then q c ++ [m] else ...` and `x ∈ q c ++ [m]` into `x ∈ q c ∨ x = m`. |
| 51 | `    rcases hx with hx \| rfl` | Splits the disjunction: either `hx : x ∈ q c`, or `x = m` (`rfl` substitutes `x` with `m`). |
| 52 | `    · exact hq k x hx` | Subcase `x ∈ q c`: applies the invariant `hq` to conclude `x.clientId = c` (note `k` was unified with `c`). |
| 53 | `    · exact hm` | Subcase `x = m`: directly uses hypothesis `hm : m.clientId = c`. |
| 54 | `  · simp [hkc] at hx` | In the `k ≠ c` branch, simplifies the `if` in `hx` to `x ∈ q k`. |
| 55 | `    exact hq k x hx` | Applies invariant `hq` to `x ∈ q k` to conclude `x.clientId = k`. |
| 56 | *(blank)* | Visual separator. |
| 57 | `theorem route_isolation (q : QueueMap) (c : String) (m : Msg)` | Declares theorem `route_isolation` (safety property for `dequeue`). |
| 58 | `    (hq : AllOwnedBy q) (hdeq : (dequeue q c).1 = some m) : m.clientId = c := by` | Assumes `AllOwnedBy q` (`hq`) and that dequeuing from `c` yielded `some m` (`hdeq`); goal is `m.clientId = c`. |
| 59 | `  unfold dequeue at hdeq` | Expands `dequeue` inside `hdeq` to expose the `match q c`. |
| 60 | `  cases hqc : q c with` | Case-splits on `q c`, recording `hqc : q c = ...`. |
| 61 | `  \| nil => simp [hqc] at hdeq` | Empty branch (`q c = []`): `hdeq` simplifies to `none = some m`, a contradiction that closes the goal. |
| 62 | `  \| cons hd tl =>` | Non-empty branch (`q c = hd :: tl`): enters subproof. |
| 63 | `    simp [hqc] at hdeq` | Simplifies `hdeq` to `hd = m`. |
| 64 | `    subst hdeq` | Substitutes `m` with `hd` (or vice versa) across the context and goal. |
| 65 | `    exact hq c hd (by simp [hqc])` | Applies `hq` to `c` and `hd`, proving `hd ∈ q c` via `by simp [hqc]`, yielding `hd.clientId = c`. |
| 66 | *(blank)* | Visual separator. |
| 67 | `end LeanTlaDemo` | Closes the `LeanTlaDemo` namespace. |
