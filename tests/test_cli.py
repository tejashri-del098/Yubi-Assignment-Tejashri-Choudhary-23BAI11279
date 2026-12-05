import json
import subprocess
import sys
import unittest


class CliTests(unittest.TestCase):
 def test_cli_sample_is_valid_jsonl(self):
    run = subprocess.run([sys.executable, "-m", "src.cli", "--input", "data/sample_requests.jsonl"], capture_output=True, text=True, check=True)
    rows = [json.loads(line) for line in run.stdout.splitlines()]
    self.assertEqual(len(rows), 2)
    self.assertTrue(all("dirty_price" in row for row in rows))
    self.assertFalse(run.stderr)

 def test_parallel_output_matches_single_worker_output(self):
    base = [sys.executable, "-m", "src.cli", "--input", "data/sample_requests.jsonl"]
    single = subprocess.run(base, capture_output=True, text=True, check=True)
    parallel = subprocess.run(base + ["--workers", "2"], capture_output=True, text=True, check=True)
    self.assertEqual(parallel.stdout, single.stdout)
    self.assertFalse(parallel.stderr)
