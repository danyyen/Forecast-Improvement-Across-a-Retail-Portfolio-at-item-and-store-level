# How changes are checked and shipped

This project follows the habits of a small analytics team: work happens on branches, every change is checked by machine before it is merged, and a tagged version is packaged for download. Nothing here needs the 125 million row raw data, so the checks run in a couple of minutes on a clean machine.

## The flow

1. **Branch.** Make a change on a branch such as `fix/break-even-wording`, never directly on `main`.
2. **Pull request.** Open a pull request. The template lists what to confirm (tests, numbers recomputed, simulated figures labelled).
3. **Automatic checks (CI).** `.github/workflows/ci.yml` runs on every push and pull request, on a pinned Ubuntu 24.04 runner because Python 3.9 is not built for newer images:
   * **Tests.** All of `tests/` on Python 3.9, the version the project was built on. Tests that need the raw data or the saved backtest skip on a fresh clone, so CI runs 148 and skips 14. The tests use small datasets where the right answer is known (for example the strict validation check, the break even ratios and the Power BI export rules).
   * **Repository checks.** `.github/scripts/check_repo.py` confirms that every Power BI JSON file parses, every image and file linked from a markdown file exists, and nothing from `.claude/` or the data folders is tracked.
4. **Merge.** Merge only when both checks are green. In the repository settings, turn on branch protection for `main` and require the two checks, so this is enforced and not just agreed.
5. **Release (CD).** Tag a version, for example `git tag v1.0.0 && git push --tags`. `.github/workflows/release.yml` packages the Power BI project and the reports into two zip files and attaches them to a GitHub release.

## What it deliberately does not do

* It does not re run the forecasting pipeline. That needs the raw data and hours of compute, so it stays a manual step: `python -m src.powerbi_export` after the pipeline, then refresh Power BI.
* It does not open Power BI. The report pages are plain text files, and CI only checks that they parse. A visual check in Power BI Desktop is still needed before a release.
* It does not publish to the Power BI service. That would need a workspace and a service account.

## Ways to extend it later

* Add a linter such as ruff as a third job.
* Run the pipeline on a schedule against a small sample to catch breakage early.
* Publish the report to a Power BI workspace from the release job once one exists.
* Add Python 3.11 to a test matrix when the pinned packages allow it.
* Dependabot (`.github/dependabot.yml`) opens a monthly pull request for GitHub Action updates only. Package versions are pinned on purpose, because a new version can change a forecast or need a newer Python, so version bumps are made by hand on a branch. GitHub still raises security alerts for the pinned packages.

## Running the same checks locally

    python -m pytest -q
    python .github/scripts/check_repo.py
