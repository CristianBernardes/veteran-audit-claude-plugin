"""Transfers between accounts. Amounts are integers, in cents."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass


LARGEST_AMOUNT = 2**63 - 1  # SQLite stores integers in 64 bits.


class TransferError(Exception):
    """A transfer that the rules do not allow."""


@dataclass(frozen=True)
class Transfer:
    source: int
    destination: int
    cents: int

    def __post_init__(self) -> None:
        if not isinstance(self.cents, int) or isinstance(self.cents, bool):
            raise TransferError("The amount must be an integer number of cents.")
        if not 0 < self.cents <= LARGEST_AMOUNT:
            raise TransferError("The amount must be positive and fit in 64 bits.")
        if self.source == self.destination:
            raise TransferError("The accounts must be different.")


def create_schema(connection: sqlite3.Connection) -> None:
    connection.execute(
        "CREATE TABLE IF NOT EXISTS accounts (id INTEGER PRIMARY KEY, cents INTEGER NOT NULL CHECK (cents >= 0))"
    )


@contextmanager
def all_or_nothing(connection: sqlite3.Connection) -> Iterator[None]:
    """A savepoint works in every connection mode, and inside a transaction that the caller opened."""
    connection.execute("SAVEPOINT transfer")
    try:
        yield
    except BaseException:
        connection.execute("ROLLBACK TO transfer")
        connection.execute("RELEASE transfer")
        raise
    connection.execute("RELEASE transfer")


def execute(connection: sqlite3.Connection, transfer: Transfer) -> None:
    """Move the money, or change nothing and raise TransferError."""
    with all_or_nothing(connection):
        withdrawn = connection.execute(
            "UPDATE accounts SET cents = cents - ? WHERE id = ? AND cents >= ?",
            (transfer.cents, transfer.source, transfer.cents),
        )
        if withdrawn.rowcount != 1:
            raise TransferError("The source account does not exist or has insufficient funds.")
        deposited = connection.execute(
            "UPDATE accounts SET cents = cents + ? WHERE id = ?", (transfer.cents, transfer.destination)
        )
        if deposited.rowcount != 1:
            raise TransferError("The destination account does not exist.")
