"""A TCP printer that records every connection and answers the network query."""

import socket
import threading
import time

REPLY = bytes.fromhex("C0A80164 FFFFFF00 C0A80101 001A2B3C4D5E")


class FakePrinter:
    def __init__(self, port=0, reply=REPLY):
        self.reply = reply
        self.received = []
        self.changed = threading.Condition()
        self.server = socket.create_server(("127.0.0.1", port))
        self.port = self.server.getsockname()[1]
        threading.Thread(target=self._serve, daemon=True).start()

    def _serve(self):
        while True:
            try:
                connection, _ = self.server.accept()
            except OSError:
                return
            threading.Thread(target=self._read, args=(connection,), daemon=True).start()

    def _read(self, connection):
        data = b""
        with connection:
            try:
                while True:
                    part = connection.recv(4096)
                    if not part:
                        break
                    data += part
                    if data == b"\x10\x04\x13" and self.reply:
                        connection.sendall(self.reply[:7])  # split, to test partial reads
                        time.sleep(0.02)
                        connection.sendall(self.reply[7:])
            except OSError:
                pass
        with self.changed:
            self.received.append(data)
            self.changed.notify_all()

    def take(self, timeout=5):
        """Returns the data of the next finished connection."""
        with self.changed:
            if not self.changed.wait_for(lambda: self.received, timeout):
                raise AssertionError("The fake printer received nothing")
            return self.received.pop(0)

    def close(self):
        try:
            self.server.shutdown(socket.SHUT_RDWR)  # on Linux, close() alone does not stop accept()
        except OSError:
            pass
        self.server.close()
