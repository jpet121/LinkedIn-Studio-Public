import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import studio as app


class LocalData(unittest.TestCase):
    def test_optional_account(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(app, 'DATA', Path(tmp)):
            self.assertEqual(app.default_account(), '')
            (Path(tmp) / 'account.txt').write_text('demo-user\n', encoding='utf-8')
            self.assertEqual(app.default_account(), 'demo-user')
