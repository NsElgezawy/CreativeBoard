"""Ensure only one CreativeBoard runs; a second launch just asks the first to show itself.

The notification is a tiny request/ack exchange over QLocalSocket.  The second
instance only closes its socket after the first has acknowledged the message.
This matters on Windows: closing a named pipe before the peer has accepted the
connection can discard data that is still buffered in the client socket.
"""
from __future__ import annotations

import time

from PySide6.QtCore import QCoreApplication, QEventLoop, QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

_CONNECT_TIMEOUT_MS = 200
_WRITE_TIMEOUT_MS = 500
_ACK_TIMEOUT_MS = 1000
_RETRY_DELAY_MS = 50


class SingleInstance(QObject):
    messageReceived = Signal(str)

    def __init__(self, key: str = "CreativeBoard-single-instance", parent=None):
        super().__init__(parent)
        self.key = key
        self.server: QLocalServer | None = None
        self._socket: QLocalSocket | None = None
        self._buffers: dict[int, bytes] = {}
        self.is_primary = self._claim()

    # ------------------------------------------------------------------ #
    # primary / secondary
    # ------------------------------------------------------------------ #
    def _claim(self) -> bool:
        if self._notify_primary():
            return False
        # No reachable instance: drop a stale endpoint and become the server.
        QLocalServer.removeServer(self.key)
        server = QLocalServer(self)
        server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        if not server.listen(self.key):
            # Another instance won the race between our probe and listen().
            if self._notify_primary():
                return False
            # Could not listen for another reason; avoid running a duplicate
            # primary without an IPC endpoint.
            server.close()
            return False
        self.server = server
        server.newConnection.connect(self._on_connection)
        return True

    def _notify_primary(self) -> bool:
        """Send ``show`` and wait until the primary acknowledges it."""
        sock = QLocalSocket()
        sock.connectToServer(self.key)
        if not sock.waitForConnected(_CONNECT_TIMEOUT_MS):
            # On Windows a just-starting primary can briefly refuse the pipe.
            if sock.error() in (QLocalSocket.LocalSocketError.ConnectionRefusedError,
                                QLocalSocket.LocalSocketError.SocketTimeoutError):
                self._pump(_RETRY_DELAY_MS)
                sock.abort()
                sock = QLocalSocket()
                sock.connectToServer(self.key)
                if not sock.waitForConnected(_CONNECT_TIMEOUT_MS):
                    return False
            else:
                return False
        payload = b"show\n"
        if sock.write(payload) != len(payload):
            sock.abort()
            return False
        sock.flush()
        self._wait_for_bytes_written(sock)
        # Keep the socket alive until it is destroyed with this object.  The
        # ack below already guarantees delivery, but this is cheap insurance
        # against buffered data being discarded by a premature close.
        self._socket = sock
        self._wait_for_ack(sock)
        sock.disconnectFromServer()
        return True

    @staticmethod
    def _pump(ms: int) -> None:
        QCoreApplication.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, ms)

    @classmethod
    def _wait_for_bytes_written(cls, sock: QLocalSocket) -> None:
        deadline = time.monotonic() + _WRITE_TIMEOUT_MS / 1000.0
        while time.monotonic() < deadline:
            if sock.waitForBytesWritten(10) or sock.bytesToWrite() == 0:
                return
            cls._pump(5)

    @classmethod
    def _wait_for_ack(cls, sock: QLocalSocket) -> bool:
        deadline = time.monotonic() + _ACK_TIMEOUT_MS / 1000.0
        while time.monotonic() < deadline:
            if sock.bytesAvailable():
                sock.readAll()
                return True
            if sock.state() == QLocalSocket.LocalSocketState.UnconnectedState:
                return False
            # Pump the event loop so a primary living in this very process
            # (as in the test-suite) can accept the connection and reply.
            cls._pump(10)
            if sock.bytesAvailable():
                sock.readAll()
                return True
        return False

    # ------------------------------------------------------------------ #
    # server side
    # ------------------------------------------------------------------ #
    def _on_connection(self) -> None:
        if self.server is None:
            return
        # newConnection can be emitted once for several queued connections.
        while self.server.hasPendingConnections():
            conn = self.server.nextPendingConnection()
            if conn is None:
                break
            key = id(conn)
            self._buffers[key] = b""
            conn.readyRead.connect(lambda c=conn: self._read_connection(c))
            conn.destroyed.connect(lambda *_, k=key: self._buffers.pop(k, None))
            if conn.bytesAvailable():
                self._read_connection(conn)

    def _read_connection(self, conn: QLocalSocket) -> None:
        data = bytes(conn.readAll())
        if not data:
            return
        buf = self._buffers.get(id(conn), b"") + data
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            message = line.decode("utf-8", "ignore")
            if message:
                self.messageReceived.emit(message)
        self._buffers[id(conn)] = buf
        if conn.state() == QLocalSocket.LocalSocketState.ConnectedState:
            conn.write(b"ok\n")
            conn.flush()
