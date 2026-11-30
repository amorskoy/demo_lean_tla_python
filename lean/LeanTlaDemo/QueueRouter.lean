/-
  QueueRouter.lean
  Formalizes MC's per-client FIFO queue routing and proves:
  1. Non-interference across clients (enqueue/dequeue for c1 never mutates c2).
  2. Exact per-client FIFO dequeue order.
  3. Client isolation (dequeued message always belongs to the queue's owner).
-/

namespace LeanTlaDemo

structure Msg where
  clientId : String
  seq : Nat
  deriving DecidableEq, Repr

abbrev QueueMap := String → List Msg

def enqueue (q : QueueMap) (c : String) (m : Msg) : QueueMap :=
  fun k => if k = c then q k ++ [m] else q k

def dequeue (q : QueueMap) (c : String) : Option Msg × QueueMap :=
  match q c with
  | [] => (none, q)
  | m :: rest => (some m, fun k => if k = c then rest else q k)

def AllOwnedBy (q : QueueMap) : Prop :=
  ∀ c m, m ∈ q c → m.clientId = c

theorem enqueue_other_unchanged (q : QueueMap) (c1 c2 : String) (m : Msg)
    (h : c1 ≠ c2) : enqueue q c1 m c2 = q c2 := by
  simp [enqueue, Ne.symm h]

theorem dequeue_other_unchanged (q : QueueMap) (c1 c2 : String)
    (h : c1 ≠ c2) : (dequeue q c1).2 c2 = q c2 := by
  unfold dequeue
  cases hq : q c1 with
  | nil => simp
  | cons m rest => simp [Ne.symm h]

theorem dequeue_fifo (q : QueueMap) (c : String) (m : Msg) (rest : List Msg)
    (h : q c = m :: rest) : (dequeue q c).1 = some m := by
  simp [dequeue, h]

theorem enqueue_preserves_owned (q : QueueMap) (c : String) (m : Msg)
    (hq : AllOwnedBy q) (hm : m.clientId = c) : AllOwnedBy (enqueue q c m) := by
  intro k x hx
  unfold enqueue at hx
  by_cases hkc : k = c
  · subst hkc
    simp at hx
    rcases hx with hx | rfl
    · exact hq k x hx
    · exact hm
  · simp [hkc] at hx
    exact hq k x hx

theorem route_isolation (q : QueueMap) (c : String) (m : Msg)
    (hq : AllOwnedBy q) (hdeq : (dequeue q c).1 = some m) : m.clientId = c := by
  unfold dequeue at hdeq
  cases hqc : q c with
  | nil => simp [hqc] at hdeq
  | cons hd tl =>
    simp [hqc] at hdeq
    subst hdeq
    exact hq c hd (by simp [hqc])

end LeanTlaDemo
