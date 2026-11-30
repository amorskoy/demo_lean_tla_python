import Lake
open Lake DSL

package «LeanTlaDemo» where
  -- Pure Lean 4 standard library; no external dependencies required.

@[default_target]
lean_lib «LeanTlaDemo» where
  roots := #[`LeanTlaDemo.QueueRouter, `LeanTlaDemo.RetryLogic]

@[default_target]
lean_exe «lean-tla-demo» where
  root := `Main
