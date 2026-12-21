"""Run the whole project: python run_all.py"""
import time

from src import build_cohort, evaluate, generate_data, model, report

STEPS = [("Generate synthetic claims", generate_data), ("Build cohort with SQL", build_cohort),
         ("Fit models", model), ("Score against the truth", evaluate),
         ("Draw charts and write summary", report)]

if __name__ == "__main__":
    for i, (name, step) in enumerate(STEPS, 1):
        t = time.time()
        print(f"\n[{i}/{len(STEPS)}] {name}")
        step.main()
        print(f"  done in {time.time() - t:.1f}s")
    print("\nFinished. Open results/SUMMARY.md")
