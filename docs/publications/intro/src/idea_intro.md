# Idea for publication: Intro to formal methods for Python and TLA/Lean

Create publication about how TLA and Lean can be used to proof correctness for concrete distributed Python application.
use assets un this dir (also re-read docs dir to get all context). For demo.png explain regions shown
Make sure 1 screenshot for tla and lean from docs/explain is used as illustration.

Make sure that you have included mermaid diagram showing process:
* when Python code evolved - TLA and Lean checks are used to prove it's correctness 
* new requiremens independentely added by TLA/Lean ingeneers to corresponding specification
* static checks vs live traces (like in demo) checks

Invest explaining difference in approaches TLA vs Lean.
Also mention GitHub CI workloads included.

End up explaining other rather non-mature / experimental approaches for Python apps with formal methods (like generating contracts from Python code and others)

At the end as proposal propose idea for further publications: to introduce "external environment" as components for contracts to simulate real conditions:
* network fails
* storage consistency
* rate limitations
* external API services fails
* race conditions
