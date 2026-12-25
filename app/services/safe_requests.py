"""Keep the robot on the public internet (Member A).

People can ask us to read any address. Without a guard, somebody could make the
robot open http://192.168.1.1/ and read the settings of the router at home. So
every connection is checked at the last moment: when we know the real number of
the computer we are talking to, and before we have asked it for anything.
"""
import ipaddress
import socket
from urllib.parse import urlsplit

import requests
from requests.adapters import HTTPAdapter
from urllib3 import HTTPConnectionPool, HTTPSConnectionPool
from urllib3.connection import HTTPConnection, HTTPSConnection
from urllib3.exceptions import NewConnectionError

from app.config import Config


def is_public(number):
    """Return True for a normal internet address, False for one at home, at work or on this computer."""
    address = ipaddress.ip_address(number.partition("%")[0])
    address = getattr(address, "ipv4_mapped", None) or address  # ::ffff:192.168.1.1 is 192.168.1.1
    return address.is_global and not address.is_multicast


def check_public_address(url):
    """Raise ValueError, with a message to show, if this address is not on the public internet."""
    parts = urlsplit(url)
    try:
        port = parts.port
    except ValueError:
        port = -1
    if parts.username or parts.password or port not in (None, 80, 443):
        raise ValueError("Use a normal web address, such as https://example.com/")
    try:
        found = socket.getaddrinfo(parts.hostname, 443, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError):
        raise ValueError("We could not find this website. Check the address.") from None
    if not all(is_public(entry[4][0]) for entry in found):
        raise ValueError("This address is on a private network, so we cannot read it")


class _PublicOnly:
    """Part of a connection: hang up if the other computer is not public."""

    def _new_conn(self):
        connection = super()._new_conn()
        number = connection.getpeername()[0]
        if not is_public(number):
            connection.close()
            raise NewConnectionError(self, f"{number} is on a private network")
        return connection


class _PublicHTTP(_PublicOnly, HTTPConnection):
    pass


class _PublicHTTPS(_PublicOnly, HTTPSConnection):
    pass


class _PublicHTTPPool(HTTPConnectionPool):
    ConnectionCls = _PublicHTTP


class _PublicHTTPSPool(HTTPSConnectionPool):
    ConnectionCls = _PublicHTTPS


class _PublicAdapter(HTTPAdapter):
    def init_poolmanager(self, *args, **kwargs):
        super().init_poolmanager(*args, **kwargs)
        self.poolmanager.pool_classes_by_scheme = {"http": _PublicHTTPPool, "https": _PublicHTTPSPool}


def make_session():
    """Return a requests session that only talks to public addresses."""
    session = requests.Session()
    if not Config.ALLOW_LOCAL_SITES:
        session.mount("http://", _PublicAdapter())
        session.mount("https://", _PublicAdapter())
    return session
