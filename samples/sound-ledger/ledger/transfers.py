"""Transfers between accounts. Amounts are integers, in cents."""

import sqlite3
from dataclasses import dataclass


class TransferError(Exception):
    """A transfer that the rules do not allow."""


@dataclass(frozen=True)
class Transfer:
    source: int
    destination: int
    cents: int

    def __post_init__(self) -> None:
        if not isinstance(self.cents, int) or isinstance(self.cents, bool) or self.cents <= 0:
            raise TransferError("The amount must be a positive number of cents.")
        if self.source == self.destination:
            raise TransferError("The accounts must be different.")


def create_schema(connection: sqlite3.Connection) -> None:
    connection.execute(
        "CREATE TABLE IF NOT EXISTS accounts (id INTEGER PRIMARY KEY, cents INTEGER NOT NULL CHECK (cents >= 0))"
    )


def execute(connection: sqlite3.Connection, transfer: Transfer) -> None:
    """Move the money, or change nothing and raise TransferError."""
    with connection:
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
