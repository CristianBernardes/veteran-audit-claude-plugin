import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from ledger.transfers import Transfer, TransferError, all_or_nothing, create_schema, execute


class TransferTest(unittest.TestCase):
    def setUp(self):
        self.connection = sqlite3.connect(":memory:")
        self.addCleanup(self.connection.close)
        create_schema(self.connection)
        self.connection.executemany("INSERT INTO accounts VALUES (?, ?)", [(1, 1000), (2, 0)])
        self.connection.commit()

    def balances(self):
        return dict(self.connection.execute("SELECT id, cents FROM accounts"))

    def test_moves_the_exact_amount(self):
        execute(self.connection, Transfer(1, 2, 1000))
        self.assertEqual(self.balances(), {1: 0, 2: 1000})

    def test_a_refused_transfer_changes_nothing(self):
        for transfer in (Transfer(1, 2, 1001), Transfer(1, 9, 100), Transfer(9, 1, 100)):
            with self.subTest(transfer=transfer), self.assertRaises(TransferError):
                execute(self.connection, transfer)
            self.assertEqual(self.balances(), {1: 1000, 2: 0}, transfer)

    def test_a_refused_transfer_changes_nothing_in_autocommit(self):
        self.connection.isolation_level = None
        with self.assertRaises(TransferError):
            execute(self.connection, Transfer(1, 9, 100))
        self.assertEqual(self.balances(), {1: 1000, 2: 0})

    def test_leaves_the_callers_transaction_open(self):
        self.connection.execute("INSERT INTO accounts VALUES (3, 5)")
        execute(self.connection, Transfer(1, 2, 100))
        self.connection.rollback()
        self.assertEqual(self.balances(), {1: 1000, 2: 0})

    def test_refuses_invalid_amounts_and_accounts(self):
        for source, destination, cents in ((1, 2, 0), (1, 2, -5), (1, 2, 1.5), (1, 2, True), (1, 2, 2**63), (1, 1, 5)):
            with self.subTest(cents=cents), self.assertRaises(TransferError):
                Transfer(source, destination, cents)

    def test_a_commit_that_fails_leaves_nothing_pending(self):
        for isolation_level in ("", None):
            with self.subTest(isolation_level=isolation_level), tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "ledger.db"
                with closing(sqlite3.connect(path, timeout=0, isolation_level=isolation_level)) as writer:
                    create_schema(writer)
                    writer.executemany("INSERT INTO accounts VALUES (?, ?)", [(1, 1000), (2, 0)])
                    writer.commit()
                    with closing(sqlite3.connect(path, isolation_level=None)) as reader:
                        reader.execute("BEGIN")
                        reader.execute("SELECT * FROM accounts").fetchall()
                        with self.assertRaisesRegex(sqlite3.OperationalError, "locked"):
                            execute(writer, Transfer(1, 2, 100))
                        self.assertFalse(writer.in_transaction)
                        reader.execute("COMMIT")
                    writer.commit()
                    self.assertEqual(dict(writer.execute("SELECT id, cents FROM accounts")), {1: 1000, 2: 0})
                    execute(writer, Transfer(1, 2, 100))
                    self.assertEqual(dict(writer.execute("SELECT id, cents FROM accounts")), {1: 900, 2: 100})

    def test_a_refused_transfer_keeps_the_callers_changes(self):
        self.connection.execute("INSERT INTO accounts VALUES (3, 5)")
        with self.assertRaises(TransferError):
            execute(self.connection, Transfer(1, 9, 100))
        self.assertTrue(self.connection.in_transaction)
        self.connection.commit()
        self.assertEqual(self.balances(), {1: 1000, 2: 0, 3: 5})

    def test_shows_the_original_error_when_the_database_has_already_rolled_back(self):
        with self.assertRaises(sqlite3.IntegrityError), all_or_nothing(self.connection):
            self.connection.execute("INSERT OR ROLLBACK INTO accounts VALUES (1, 0)")
        self.assertEqual(self.balances(), {1: 1000, 2: 0})


if __name__ == "__main__":
    unittest.main()
