# Silent TeX operator loss in a PR #166 candidate

During review before commit `f5991d9`, five forms in the draft Quantization and Rate-distortion theory technical material lost a TeX backslash. Examples include `H(Xmid Q)`, `)approx0.811`, `hat X`, `operatorname{Var}`, and `)le h_2`. Rendering did not establish meaning: the letters could still render as variables. No malformed version was staged remotely. The unit test records a red-to-green replay with the five corrected expressions.

An independent screen at `30c424c` found no warnings in 4,872 literal math expressions across 1,627 Main source files. This narrow historical result is not an accuracy claim or a reason to fail CI. The diagnostic deliberately has a documented benign match for `\text{hat X}` and can miss other corruption. Use it to guide review of the exact bytes being proposed, then inspect the actual MathML and check the example separately. This is independent of the hard control-character check.
