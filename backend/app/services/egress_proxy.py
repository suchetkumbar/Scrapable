"""A local forward proxy that only connects to public IP addresses.

The URL guard checks a hostname before a request is made, but the browser (or HTTP client) then
resolves that name again when it connects. A hostile DNS server can answer with a public address
the first time and an internal one the second ("DNS rebinding"). Routing all outbound traffic
through this proxy closes that gap: it resolves each name once, rejects non-public addresses, and
connects to exactly the address it checked.

It supports CONNECT tunnels (HTTPS, end-to-end TLS is untouched) and absolute-form HTTP requests.
Blocked requests get a 403 carrying ``X-Scrapable-Egress: blocked`` so callers can tell a policy
refusal from a site's own 403.
"""

from __future__ import annotations

import asyncio
import contextlib
import ipaddress
import logging
import socket
from collections import deque
from collections.abc import Awaitable, Callable
from urllib.parse import urlsplit

from backend.app.services.url_safety import is_public_ip

logger = logging.getLogger(__name__)

BLOCKED_HEADER = "x-scrapable-egress"
MAX_HEADER_BYTES = 64 * 1024
CONNECT_TIMEOUT_SECONDS = 15.0
HEADER_TIMEOUT_SECONDS = 30.0
HOP_BY_HOP = {"proxy-connection", "proxy-authorization", "connection", "keep-alive"}

Resolver = Callable[[str, int], Awaitable[list[str]]]


class EgressBlockedError(Exception):
    pass


async def _system_resolver(host: str, port: int) -> list[str]:
    infos = await asyncio.get_running_loop().getaddrinfo(host, port, type=socket.SOCK_STREAM)
    return sorted({str(info[4][0]) for info in infos})


class EgressProxy:
    def __init__(self, *, allow_private: bool = False, resolver: Resolver | None = None) -> None:
        self.allow_private = allow_private
        self._resolver = resolver or _system_resolver
        self._server: asyncio.Server | None = None
        self._connections: set[asyncio.Task[None]] = set()
        # Recently refused hosts, so callers can explain a failed HTTPS tunnel.
        self.blocked_hosts: deque[str] = deque(maxlen=200)
        self.port: int | None = None

    @property
    def url(self) -> str:
        if self.port is None:
            raise RuntimeError("The egress proxy isn't running.")
        return f"http://127.0.0.1:{self.port}"

    async def start(self) -> str:
        self._server = await asyncio.start_server(self._accept, "127.0.0.1", 0, limit=MAX_HEADER_BYTES)
        self.port = self._server.sockets[0].getsockname()[1]
        return self.url

    async def close(self) -> None:
        if self._server is not None:
            self._server.close()
            for task in list(self._connections):
                task.cancel()
            if self._connections:
                await asyncio.wait(list(self._connections), timeout=5)
            await self._server.wait_closed()
            self._server = None

    def was_blocked(self, host: str) -> bool:
        return host.lower() in self.blocked_hosts

    async def resolve_public(self, host: str, port: int) -> str:
        """Resolve once and return an address that is safe to connect to."""
        literal = host.strip("[]")
        try:
            addresses = [literal] if _is_ip(literal) else await self._resolver(literal, port)
        except (OSError, UnicodeError) as exc:
            raise EgressBlockedError(f"could not resolve {host}") from exc
        if not addresses:
            raise EgressBlockedError(f"could not resolve {host}")
        if not self.allow_private and not all(is_public_ip(address) for address in addresses):
            self.blocked_hosts.append(host.lower())
            raise EgressBlockedError(f"{host} resolves to a private or internal address")
        return addresses[0]

    def _accept(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        task = asyncio.ensure_future(self._handle(reader, writer))
        self._connections.add(task)
        task.add_done_callback(self._connections.discard)

    async def _handle(self, client_reader: asyncio.StreamReader, client_writer: asyncio.StreamWriter) -> None:
        upstream_writer: asyncio.StreamWriter | None = None
        try:
            head = await asyncio.wait_for(client_reader.readuntil(b"\r\n\r\n"), HEADER_TIMEOUT_SECONDS)
            request_line, *header_lines = head.decode("latin-1").split("\r\n")
            method, target, version = request_line.split(" ", 2)

            if method.upper() == "CONNECT":
                host, _, port_text = target.rpartition(":")
                port = int(port_text)
                address = await self.resolve_public(host, port)
                upstream_reader, upstream_writer = await asyncio.wait_for(
                    asyncio.open_connection(address, port), CONNECT_TIMEOUT_SECONDS
                )
                client_writer.write(b"HTTP/1.1 200 Connection Established\r\n\r\n")
            else:
                url = urlsplit(target)
                if url.scheme != "http" or not url.hostname:
                    raise EgressBlockedError("only absolute http:// requests are proxied")
                port = url.port or 80
                address = await self.resolve_public(url.hostname, port)
                upstream_reader, http_upstream = await asyncio.wait_for(
                    asyncio.open_connection(address, port), CONNECT_TIMEOUT_SECONDS
                )
                upstream_writer = http_upstream
                path = (url.path or "/") + (f"?{url.query}" if url.query else "")
                headers = [
                    line for line in header_lines if line and line.split(":", 1)[0].lower() not in HOP_BY_HOP
                ]
                # One request per connection keeps every request on a freshly checked address.
                rebuilt = "\r\n".join([f"{method} {path} {version}", *headers, "Connection: close", "", ""])
                http_upstream.write(rebuilt.encode("latin-1"))

            assert upstream_writer is not None
            await upstream_writer.drain()
            await client_writer.drain()
            await _pipe_both(client_reader, client_writer, upstream_reader, upstream_writer)
        except EgressBlockedError as exc:
            logger.info("Egress refused: %s", exc)
            client_writer.write(
                b"HTTP/1.1 403 Forbidden\r\nX-Scrapable-Egress: blocked\r\n"
                b"Content-Length: 0\r\nConnection: close\r\n\r\n"
            )
            with contextlib.suppress(ConnectionError):
                await client_writer.drain()
        except (
            TimeoutError,
            ConnectionError,
            OSError,
            ValueError,
            asyncio.IncompleteReadError,
            asyncio.LimitOverrunError,
        ):
            with contextlib.suppress(ConnectionError):
                client_writer.write(
                    b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"
                )
        finally:
            for writer in (client_writer, upstream_writer):
                if writer is not None:
                    writer.close()
                    with contextlib.suppress(Exception):
                        await writer.wait_closed()


async def _pipe_both(
    client_reader: asyncio.StreamReader,
    client_writer: asyncio.StreamWriter,
    upstream_reader: asyncio.StreamReader,
    upstream_writer: asyncio.StreamWriter,
) -> None:
    async def pipe(source: asyncio.StreamReader, sink: asyncio.StreamWriter) -> None:
        try:
            while chunk := await source.read(64 * 1024):
                sink.write(chunk)
                await sink.drain()
        except (ConnectionError, OSError):
            pass
        finally:
            with contextlib.suppress(Exception):
                if sink.can_write_eof():
                    sink.write_eof()

    await asyncio.gather(pipe(client_reader, upstream_writer), pipe(upstream_reader, client_writer))


def _is_ip(value: str) -> bool:
    try:
        ipaddress.ip_address(value.split("%", 1)[0])
    except ValueError:
        return False
    return True
