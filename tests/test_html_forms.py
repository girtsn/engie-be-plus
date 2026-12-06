import unittest
from diagnostics.html_forms import harvest, state_from_body, MAX_BODY

class FormTests(unittest.TestCase):
    def test_scoped(self):
        body = """<form><input type="hidden" name="state" value="wrong"></form>
        <form data-form-primary="true"><input value="yes&amp;ok" name="state" type="hidden">
        <input name="empty" type="hidden"><input name="code" type="text"></form>"""
        self.assertEqual(harvest(body), {"state":"yes&ok","empty":""})

    def test_redirect(self):
        self.assertEqual(state_from_body('<a href="/resume?x=1&amp;state=abc_123">Continue</a>'), "abc_123")

    def test_primary(self):
        self.assertEqual(state_from_body('<form data-form-primary="true"><input type="hidden" name="state" value="ok"></form>'), "ok")

    def test_pick(self):
        self.assertEqual(harvest('<form class="x ulp-action-form-pick-authenticator"><input type="hidden" name="state" value="pick"></form>', form_marker="ulp-action-form-pick-authenticator"), {"state":"pick"})

    def test_missing(self):
        self.assertEqual(harvest("<html></html>"), {})
        self.assertIsNone(state_from_body("<html></html>"))

    def test_large(self):
        with self.assertRaises(ValueError):
            harvest("x" * (MAX_BODY + 1))

    def test_no_outside_state(self):
        self.assertIsNone(state_from_body('<a href="?state=wrong">x</a><form data-form-primary="true"></form>'))

if __name__ == "__main__":
    unittest.main()
