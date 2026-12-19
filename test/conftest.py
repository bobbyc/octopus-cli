"""Pytest harness enforcing offline-only test execution."""

import socket
import pytest


@pytest.fixture(autouse=True)
def block_network_connections(monkeypatch):
    """Block outbound TCP/UDP network connections in tests.

    Tests must read offline fixtures from ``test/fixtures`` or ``test/samples``
    instead of calling live websites.
    """

    def _guard_connect(self, address, *args, **kwargs):
        if self.family in (socket.AF_INET, socket.AF_INET6):
            raise RuntimeError(
                f"Outbound network connection to {address!r} is blocked in offline tests."
            )
        return _orig_connect(self, address, *args, **kwargs)

    def _guard_connect_ex(self, address, *args, **kwargs):
        if self.family in (socket.AF_INET, socket.AF_INET6):
            raise RuntimeError(
                f"Outbound network connection to {address!r} is blocked in offline tests."
            )
        return _orig_connect_ex(self, address, *args, **kwargs)

    def _guard_create_connection(address, *args, **kwargs):
        raise RuntimeError(
            f"Outbound network connection to {address!r} is blocked in offline tests."
        )

    _orig_connect = socket.socket.connect
    _orig_connect_ex = socket.socket.connect_ex
    monkeypatch.setattr(socket.socket, "connect", _guard_connect)
    monkeypatch.setattr(socket.socket, "connect_ex", _guard_connect_ex)
    monkeypatch.setattr(socket, "create_connection", _guard_create_connection)
