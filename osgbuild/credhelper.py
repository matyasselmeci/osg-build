import logging
import os
import re
import subprocess
import time
from typing import Optional

from datetime import datetime
from .error import ClientCertError
from . import utils


_log = logging.getLogger(__name__)


class ClientCert(object):
    __slots__ = ['filename', 'first_commonname', 'startdate', 'enddate']

    def __init__(self, filename):
        self.filename = str(filename)

        if not os.path.exists(self.filename):
            raise ClientCertError(self.filename, "file not found")

        self.startdate = None
        self.enddate = None
        self.first_commonname = None
        self.do_openssl_lookup()
        self.assert_not_expired()

    def do_openssl_lookup(self):
        cmd = ["openssl", "x509",
                    "-in", self.filename,
                    "-noout",
                    "-subject", "-nameopt", "multiline",
                    "-dates"]
        output = utils.checked_backtick(cmd)

        self.startdate, self.enddate = self.extract_dates(output)
        self.first_commonname = self.extract_first_commonname(output)

    @staticmethod
    def _parse_date(datestr):
        # Want to match something like "Nov 15 09:49:34 2013 GMT"
        # datetime.strptime is not in Python 2.4, but the 2.6 manual has this
        # equivalent:
        return datetime(*(time.strptime(datestr, "%b %d %H:%M:%S %Y %Z")[0:6]))

    def extract_dates(self, output):
        startdate_match = re.search(r"""(?xms)
                ^ notBefore=([^\n]+) $""", output)
        enddate_match = re.search(r"""(?xms)
                ^ notAfter=([^\n]+) $""", output)
        try:
            startdate = self._parse_date(startdate_match.group(1))
            enddate = self._parse_date(enddate_match.group(1))
        except (ValueError, AttributeError) as err:
            raise ClientCertError(
                self.filename,
                "cannot determine valid dates from openssl output"
                    "\n%s\n"
                    "Error was: %s" % (output, err))

        return startdate, enddate

    def extract_first_commonname(self, output):
        # Get the first commonName using the negative lookbehind assertion to make
        # sure we're capturing the right commonName if there are multiple.
        # Note that the commonName is indented since we're using multiline
        # output format.
        cn_match = re.search(r"""(?xms)
            (?!<commonName)
            ^ \s* commonName \s* = \s* ([^\n]+) $""", output)
        if not cn_match:
            raise ClientCertError(
                self.filename,
                "cannot determine commonName from openssl output\n%s\n" % output)
        return cn_match.group(1)

    def assert_not_expired(self):
        if datetime.utcnow() > self.enddate:
            raise ClientCertError(self.filename, "cert expired")
        elif datetime.utcnow() < self.startdate:
            raise ClientCertError(self.filename, "cert not valid yet")


def krb_get_default_principal() -> Optional[str]:
    """
    Return the default principal if there is one.

    Returns:
        The default principal, as a string, if there is one; otherwise, None.
    """
    try:
        proc = subprocess.run(
            ["klist", "-s"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=30,
            check=True
        )
        for line in proc.stdout.splitlines():
            if not line.startswith(b"Default principal: "):
                continue
            principal = line.split(b": ", 1)[1].decode()
            return principal
        else:
            return None
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return None


def krb_check_principal(principal: str) -> bool:
    """
    Return True if we have a valid ticket for the given Kerberos principal,
    False otherwise.
    """
    try:
        proc = subprocess.run(
            ["klist", "-l"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=30,
            check=True
        )
        for line in proc.stdout.splitlines():
            if b"(Expired)" in line:
                continue
            if principal.encode() in line:
                return True
        else:
            return False
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return False


def krb_kswitch(principal: str) -> bool:
    """
    Run kswitch to switch the default principal to the given one.

    Args:
        principal: The Kerberos principal to switch to

    Returns:
        True if successful, False otherwise.
    """
    try:
        proc = subprocess.run(
            ["kswitch", "-p", principal],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=30,
            check=True
        )
        return True
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        return False


def krb_kinit(principal: str, timeout: int = 180) -> bool:
    """
    Run kinit to get a new token for the principal interactively.
    Return True on success, False on failure.
    """
    try:
        subprocess.check_call(["kinit", principal], timeout=timeout)
    except subprocess.TimeoutExpired:
        subprocess.call(["stty", "sane"])  # Fix the terminal if necessary.
        _log.warning(
            "kinit timed out while trying to get credential for principal %s. "
            "Check your network connectivity; you may need to use a VPN to contact "
            "the Kerberos server.",
            principal,
        )
        return False
    except subprocess.CalledProcessError:
        subprocess.call(["stty", "sane"])  # Fix the terminal if necessary.
        _log.warning("Unable to get new kerberos credential for principal %s", principal)
        return False
    if krb_check_principal(principal):
        return True
    else:
        _log.warning("Unable to validate new kerberos credential for principal %s", principal)
        return False


def krb_kswitch_or_kinit(principal: str, timeout: int = 180) -> bool:
    """
    Run kswitch to switch to the desired principal, and kinit if kswitch didn't
    switch us to the desired principal.
    Return True on success, False on failure.
    """
    if krb_check_principal(principal):
        return True
    if krb_kswitch(principal):
        return True
    return krb_kinit(principal, timeout)
