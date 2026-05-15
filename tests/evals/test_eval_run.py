"""End-to-end eval test. Runs the harness against all cases and reports.

Marked @pytest.mark.eval so it doesn't run on every CI cycle — these tests
hit the real Claude API and a real county website.

Run with: `pytest tests/evals/ -v -m eval`
"""

from __future__ import annotations

import pytest

from tests.evals.runner import calibration_report, load_cases, run_case


@pytest.mark.eval
@pytest.mark.anyio
async def test_eval_harness_runs_all_cases() -> None:
    """Run the full eval set and print the calibration report.

    This isn't strictly a pass/fail test — it's a measurement. Output goes
    to stdout for human review. Use the calibration report to decide if
    prompt changes improved or degraded quality.
    """
    cases = load_cases()
    if not cases:
        pytest.skip("No eval cases configured")

    results = []
    for case in cases:
        result = await run_case(case)
        results.append(result)
        print(
            f"\n[{result.case_id}] pass_rate={result.pass_rate:.2f} "
            f"overall={'PASS' if result.overall_passed else 'FAIL'}",
        )
        for fs in result.field_scores:
            print(
                f"  {fs.field_name}: "
                f"{'PASS' if fs.passed else 'FAIL'} "
                f"(stated_conf={fs.confidence}) {fs.detail}",
            )

    print("\n=== CALIBRATION REPORT ===")
    report = calibration_report(results)
    for bucket, stats in report.items():
        print(
            f"  {bucket}: count={int(stats['count'])}, "
            f"accuracy={stats['accuracy']:.2%}, "
            f"avg_stated_confidence={stats['avg_stated_confidence']:.1f}",
        )

    overall_pass_rate = sum(r.pass_rate for r in results) / len(results)
    print(f"\n=== OVERALL: {overall_pass_rate:.2%} pass rate across {len(results)} cases ===")

    # Soft assertion: at least 50% pass to flag major regressions
    assert overall_pass_rate >= 0.5, (
        f"Eval pass rate dropped to {overall_pass_rate:.2%}, "
        "investigate for prompt drift or model regression"
    )
