"""Generate the two required sample runs into samples/ (needs real API keys in .env)."""
from talent_scout.cli import run
from talent_scout.graph import default_graph

g = default_graph()
print("== Sample 1: clear request ==")
run(g, "Data Analyst", "Bangalore", out_dir="samples/01_clear_data_analyst_bangalore")
print("\n== Sample 2: ambiguous request (triggers the pause) ==")
run(g, "Engineer", "Texas", answers=["Software engineer", "Whole state of Texas"],
    out_dir="samples/02_ambiguous_engineer_texas")
print("\nSaved to samples/. Review them before submitting.")
