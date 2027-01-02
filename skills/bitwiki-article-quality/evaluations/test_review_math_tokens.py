import runpy
import unittest
from pathlib import Path

review = runpy.run_path(
    Path(__file__).resolve().parents[1] / "scripts/review_math_tokens.py"
)["review"]

class ReviewMathTokens(unittest.TestCase):
    def test_observed_pre_staging_language_loss(self):
        pairs = [
            ("H(Xmid Q)", r"H(X\mid Q)"),
            (")approx0.811", r")\approx0.811"),
            ("hat X", r"\hat X"),
            ("operatorname{Var}", r"\operatorname{Var}"),
            (")le h_2", r")\le h_2"),
        ]
        for (bad, good), token in zip(pairs, ("mid", "approx", "hat", "operatorname", "le")):
            with self.subTest(token=token):
                self.assertEqual(review(f"\n<math>{bad}</math>"), [{"line": 2, "token": token}])
                self.assertEqual(review(f"<math>{good}</math>"), [])

    def test_nonmatches_and_known_review_only_false_positive(self):
        self.assertEqual(review(r"operatorname{Var} outside <math>X_{mid}, y_{hat}, f(x)letter, X_{approx0}</math>"), [])
        self.assertEqual(review(r"<math>H(X m i d\,Q)</math>"), [])
        self.assertEqual(review(r"<math>\text{hat X}</math>"), [{"line": 1, "token": "hat"}])

if __name__ == "__main__":
    unittest.main()
