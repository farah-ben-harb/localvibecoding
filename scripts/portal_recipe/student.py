"""Sonde sans identifiants, uniquement dans le namespace du runner éphémère."""

import os
import socket
import time


def reachable(port):
    with socket.socket() as sock:
        sock.settimeout(1)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def main():
    if os.getuid() != 65534 or {name for _, name in socket.if_nameindex()} != {"lo"}:
        raise SystemExit("Profil étudiant isolé requis")
    for _ in range(300):
        if reachable(443):
            break
        time.sleep(0.5)
    else:
        raise SystemExit("Entrée HTTPS indisponible")
    if any(
        reachable(port)
        for port in (80, 4101, 4102, 4103, 55433, 46379, 8766, 8000, 11434, 11436)
    ):
        raise SystemExit("Port privé accessible")
    print("Student UID permits only HTTPS", flush=True)


if __name__ == "__main__":
    main()
