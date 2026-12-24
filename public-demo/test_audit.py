"""Failure injections on scratch copies only."""
import itertools
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from audit import audit


class AuditTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        src = Path(__file__).resolve().parent.parent
        self.demo = self.root/'public-demo'
        self.reports = self.root/'results/channels'
        shutil.copytree(src/'public-demo/site', self.demo/'site')
        shutil.copy(src/'public-demo/build.cjs', self.demo)
        self.reports.mkdir(parents=True)
        for name in ('fusion','time_budget','aws_review','review_allocation'):
            shutil.copy(src/'results/channels'/(name+'.json'), self.reports)

        audit(self.root)
        self.node = shutil.which('node')
        self.assertIsNotNone(self.node, 'Node.js is required for release validation')
        subprocess.run([self.node, self.demo/'build.cjs', '--check'], check=True, capture_output=True)

    def test_exchange_rows(self):
        path = self.demo/'site/data.js'
        data = json.loads(path.read_text().split(' = ')[1].strip()[:-1])
        keys = [(k,j) for k in data for j in data[k]]
        self.assertEqual(len(keys),7)
        for (k,j),(a,b) in itertools.combinations(keys,2):
            data[k][j], data[a][b] = data[a][b], data[k][j]
            path.write_text('window.results = '+json.dumps(data)+';')
            with self.assertRaisesRegex(ValueError,'public data mismatch'):
                audit(self.root)
            data[k][j], data[a][b] = data[a][b], data[k][j]

    def test_same_counts_wrong_identity(self):
        path = self.reports/'aws_review.json'
        original = path.read_text()
        for key in ('count','fraction','time'):
            report = json.loads(original)
            report['comparisons'][key]['events'][2][0] = 'ec2_cpu_utilization_c6585a#1'
            path.write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError,'AWS event ID mismatch'):
                audit(self.root)
            p = subprocess.run([self.node, self.demo/'build.cjs', '--check'], capture_output=True)
            self.assertNotEqual(p.returncode, 0)
            self.assertIn(b'aws_review source snapshot changed', p.stderr)
