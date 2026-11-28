"""Run this project's full unittest suite from the repository root.

Besides the original regression in ``tests/`` this also loads the batch
rehearsal business assertions in ``examples.batch_checks`` so a single entry
point covers both.  Any failure makes the process exit non-zero.
"""
import importlib
import sys
import unittest


def build_suite():
    loader = unittest.defaultTestLoader
    suite = loader.discover('tests', top_level_dir='.')
    for module_name in ('examples.batch_checks',):
        module = importlib.import_module(module_name)
        suite.addTests(loader.loadTestsFromModule(module))
    return suite


def main():
    suite = build_suite()
    if suite.countTestCases():
        result = unittest.TextTestRunner(verbosity=2).run(suite)
    else:
        print('No tests discovered in tests/ or examples/batch_checks.', file=sys.stderr)
        result = unittest.TestResult()
    for status, failed_cases in (
        ('FAIL', (test for test, _ in result.failures)),
        ('ERROR', (test for test, _ in result.errors)),
        ('UNEXPECTED_SUCCESS', result.unexpectedSuccesses),
    ):
        for test in failed_cases:
            print(f'{status} {test.id()}')
    successful = result.testsRun > 0 and result.wasSuccessful()
    print(f'TEST SUMMARY total={result.testsRun} failures={len(result.failures)} '
          f'errors={len(result.errors)} skipped={len(result.skipped)} '
          f'expected_failures={len(result.expectedFailures)} '
          f'unexpected_successes={len(result.unexpectedSuccesses)} '
          f'result={"PASS" if successful else "FAIL"}')
    return 0 if successful else 1


if __name__ == '__main__':
    raise SystemExit(main())
