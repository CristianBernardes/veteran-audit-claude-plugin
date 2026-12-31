import time
import unittest

from tests.support import FAKE_AWS_KEY, FAKE_GITHUB_TOKEN
from veteran_audit.masking import mask

# Built in pieces so that secret scanners do not mistake the test for a leak.
KEY = "PRIVATE " + "KEY-----"


class MaskTest(unittest.TestCase):
    def test_hides_credentials(self):
        secret = "Tr0ub4dor-3"
        texts = [
            f'password = "{secret}"',
            f"$config['senha'] => '{secret}'",
            f"DB_PASSWORD={secret}",
            f'"api_key": "{secret}"',
            f"contraseña: '{secret}'",
            f"postgres://admin:{secret}@db.example.com/shop",
            f"-----BEGIN RSA {KEY}\n{secret}\n-----END RSA {KEY}",
            f"-----BEGIN {KEY}\n{secret} (cut in the middle)",
        ]
        for text in texts:
            with self.subTest(text=text):
                self.assertNotIn(secret, mask(text))

    def test_hides_known_token_formats_in_running_text(self):
        for token in (FAKE_GITHUB_TOKEN, FAKE_AWS_KEY):
            self.assertNotIn(token, mask(f"The value {token} is in the code."))

    def test_no_text_makes_it_hang(self):
        for text in ("pwd" * 20_000, "x" * 60_000, "a.b" * 20_000, "a://:" * 12_000, "token " * 10_000):
            with self.subTest(text=text[:6]):
                start = time.monotonic()
                mask(text)
                self.assertLess(time.monotonic() - start, 5)

    def test_keeps_what_locates_the_problem(self):
        self.assertEqual(mask('DB_PASSWORD="abcdef"'), 'DB_PASSWORD="[REDACTED:value]"')

    def test_leaves_ordinary_text_alone(self):
        for text in (
            "The token is never checked in src/auth.py:42",
            "token = request.headers",
            "https://example.com/path?page=2",
        ):
            self.assertEqual(mask(text), text)

    def test_masking_twice_changes_nothing(self):
        once = mask(f'token="{FAKE_GITHUB_TOKEN}" password="abcdef" SECRET=abcdefgh')
        self.assertEqual(mask(once), once)


if __name__ == "__main__":
    unittest.main()
