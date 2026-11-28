"""Evaluations on synthetic data only (never the real database).

Meaning search (Stage 4):  cases.py, run.py   (__main__.py: python -m amber_memory.bench)
Recall (Stage 5):          recall_world.py, recall_queries.py, recall_run.py
Routing (Stage 5):         route_run.py, route_holdout.py
Answers (Stage 6):         answer_cases.py, answer_run.py
Reviewer (M3):             review_cases.py, review_run.py
Injection canary (M3):     poison_hook.py, poison_run.py (uses the owner's claude)
Same fact, two languages:  crosslang_probe.py
"""
