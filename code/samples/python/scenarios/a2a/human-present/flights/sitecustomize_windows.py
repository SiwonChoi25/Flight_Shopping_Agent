import socket


_original_listen = socket.socket.listen


def _listen_with_windows_backlog(self, backlog=None):
    return _original_listen(self, 1)


socket.socket.listen = _listen_with_windows_backlog


def _windows_socketpair(family=socket.AF_INET, type=socket.SOCK_STREAM, proto=0):
    if family == socket.AF_INET:
        host = "127.0.0.1"
    elif family == socket.AF_INET6:
        host = "::1"
    else:
        raise ValueError("Only AF_INET and AF_INET6 socket address families are supported")

    if type != socket.SOCK_STREAM:
        raise ValueError("Only SOCK_STREAM socket type is supported")

    if proto != 0:
        raise ValueError("Only protocol zero is supported")

    listener = socket.socket(family, type, proto)
    try:
        listener.bind((host, 0))
        listener.listen(1)
        addr, port = listener.getsockname()[:2]

        client = socket.socket(family, type, proto)
        try:
            client.connect((addr, port))
            server, _ = listener.accept()
        except Exception:
            client.close()
            raise
    finally:
        listener.close()

    return server, client


socket.socketpair = _windows_socketpair
