#!/usr/bin/env python3
"""Baut ein kleines, deterministisches Firmware-Image als LOKALES Testziel.

NUR zum Selbsttest der SecSuite-Firmware-Werkzeuge. Das Image enthält gepflanzte
Funde, die `file`, `binwalk` (Signaturen) und String-/Credential-Extraktion
auslösen — keine echte Firmware, keine echten Geheimnisse:

* alte Versions-Banner (BusyBox 1.00, Dropbear 2012.55, OpenSSL 0.9.8) -> CVE-Bezug
* eingebettetes /etc/passwd + /etc/shadow mit schwachem Hash
* Hardcoded-Credentials in einer Config
* ein (Test-)Private-Key-Block
* eingebettetes gzip-Mitglied -> binwalk-Signatur (plus erkannter Kernel-String)

Aufruf:  make_firmware.py <ausgabedatei.bin>
Deterministisch (fester Inhalt) — derselbe Aufruf liefert dieselbe Datei.
"""
from __future__ import annotations

import gzip
import sys

# Schwacher Hash = MD5-crypt von "admin" (Test), als knackbarer shadow-Eintrag.
_PASSWD = (
    b"root:x:0:0:root:/root:/bin/sh\n"
    b"admin:x:1000:1000:admin:/home/admin:/bin/sh\n"
    b"daemon:x:1:1:daemon:/usr/sbin:/usr/sbin/nologin\n"
)
_SHADOW = (
    b"root:$1$salt$qJH7.N4xYta3aEG/dfqo/0:19000:0:99999:7:::\n"   # Test-Hash
    b"admin:$1$abcd$9Qcg8DyviekV3tDGMZynJ1:19000:0:99999:7:::\n"
)
_CONFIG = (
    b"# /etc/device.conf\n"
    b"HOSTNAME=router\n"
    b"ADMIN_USER=admin\n"
    b"ADMIN_PASSWORD=S3cr3t!Pass\n"           # Hardcoded-Credential
    b"TELNET_ENABLED=1\n"
    b"WPS_PIN=12345670\n"
)
_KEY = (
    b"-----BEGIN RSA PRIVATE KEY-----\n"
    b"MIIBOwIBAAJBAKj34GkxFhD90vcNLYLInFEX6Ppy1tPf9Cnzj4p4WGeKLs1Pt8Qu\n"
    b"KUpRKfFLfRYC9AIKjbJTWit+CqvjWYzvQwECAwEAAQJAIPt8QuKUpRKfFLfRYC9A\n"
    b"IKjbJTWit+CqvjWYzvFhD90vcNLYLInFEX6Ppy1tPf9Cnzj4p4WGeKLs1AQIhANJ\n"
    b"-----END RSA PRIVATE KEY-----\n"
)
_BANNERS = (
    b"BusyBox v1.00 (2008-03-17 11:30:00 UTC) multi-call binary\n"
    b"Dropbear sshd 2012.55\n"
    b"OpenSSL 0.9.8k 25 Mar 2009\n"
    b"Linux version 2.6.31 (gcc version 4.3.3)\n"
)


def build(path: str) -> None:
    gz = gzip.compress(b"GZIP-TESTINHALT: rootfs placeholder\n" * 16)
    parts = [
        b"FIRMWARE_HDR\x00\x00\x01\x00\x00",                   # Pseudo-Header
        _BANNERS,
        b"\n### etc/passwd ###\n", _PASSWD,
        b"\n### etc/shadow ###\n", _SHADOW,
        b"\n### etc/device.conf ###\n", _CONFIG,
        b"\n### dropbear key ###\n", _KEY,
        b"\n### gzip member ###\n", gz,
        b"\nEND_OF_IMAGE\n",
    ]
    data = b"".join(parts)
    with open(path, "wb") as fh:
        fh.write(data)
    print(f"[make_firmware] {path}: {len(data)} Bytes", flush=True)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Aufruf: make_firmware.py <ausgabedatei.bin>")
    build(sys.argv[1])
