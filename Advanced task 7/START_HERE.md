# Advanced Task 07 — HealthSync

## Run this first

Keep your original 500,000-row data. In pgAdmin, open a fresh Query Tool tab
connected to `healthsync_week14`. Open **01_migrate.sql** and run the entire
file once. It renames the old table to `public.visit_logs_raw`, creates the
normalized tables and compatibility view, then backfills the course data.
It can take several minutes. Do not rerun the seed after migration.

## Then check and measure

1. Run **02_verify.sql**. Look for **PASS** in Messages. Its mock writes are
   rolled back. If it reports an error, stop before benchmarking.
2. In a new Query Tool tab, run **03_benchmark.sql**. It checks both result
   sets, then measures three trials for each of four paths. It ends with a
   12-row Data Output grid. Export all 12 rows as **benchmark_results.csv**.
3. Keep this export with the assignment files. The ZIP includes the recorded
   12-trial export as **benchmark_results.csv** and the initial GIN plan as
   **original_read_plan.csv**. The original time was 77.969 ms; use the
   three new paired trials as the direct comparison, not that first run.

No real patient data is used. Only run the scripts in the course database.
The trigger supports the required legacy INSERT contract; it is not a
general update/delete interface or a byte-for-byte JSON round trip.

## Files to review

- **HealthSync_Chen_ERD.drawio** — editable Chen ERD and relational schema
  on separate tabs in draw.io.
- **HealthSync_Chen_ERD.pdf** — diagram preview.
- **Advanced_Task_07_HealthSync.pdf** — three-page, two-column paper with the
  measured read and write comparisons.
- **healthsync_json_seed_500k.sql** — optional for a new, empty assignment
  database only. Skip this on your already-loaded database.

To regenerate the report locally, put **benchmark_results.csv** beside
**build_paper.py** and run `python build_paper.py` in an environment with
ReportLab and DejaVu Serif fonts. You can also send back the CSV to
regenerate the report without installing anything.
