import sqlite3
import unittest

from ledger.transfers import Transfer, TransferError, create_schema, execute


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


if __name__ == "__main__":
    unittest.main()
