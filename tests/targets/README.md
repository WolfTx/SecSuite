# Lokale Testziele (Selbsttest)

**Nur für den Selbsttest von SecSuite.** Diese Ziele sind *absichtlich verwundbar*
bzw. enthalten gepflanzte Funde, damit die Scan-Werkzeuge etwas zu melden haben.
Sie binden sich lokal (Docker-Bridge-Gateway bzw. eine Datei) und gehören **nie**
ins LAN oder ins Internet.

Hier liegen nur die **Rezepte** (Python, nur stdlib). Die **Laufzeit-Artefakte**
(gebautes Image, TLS-Zertifikat) sind per `.gitignore` ausgenommen und werden bei
Bedarf gebaut.

## Web-Ziel — `webtarget.py`

Verwundbare Mini-Webseite (alter Server-Banner, fehlende Security-Header,
reflektiertes XSS, offenes `/admin`, Verzeichnislisting, `robots.txt`, exponiertes
`/.git/HEAD`, Backup-Datei, Cookie ohne HttpOnly/Secure; optional HTTPS mit
selbstsigniertem, schwach konfiguriertem TLS).

Web-Scans der Toolbox laufen **ohne** `--network host`; darum an die Bridge-
Gateway-IP binden, nicht an `127.0.0.1`:

```sh
GW=$(docker network inspect bridge -f '{{(index .IPAM.Config 0).Gateway}}')
# optional HTTPS-Zertifikat (selbstsigniert) erzeugen:
openssl req -x509 -newkey rsa:2048 -keyout build/key.pem -out build/cert.pem \
  -days 7 -nodes -subj "/CN=testziel.local" 2>/dev/null
python3 webtarget.py --host "$GW" --http-port 8099 \
  --https-port 8443 --cert build/cert.pem --key build/key.pem
```

Ziel im Web-Panel: `http://<GW>:8099/` bzw. `https://<GW>:8443/`.
Stoppen: den Prozess mit SIGTERM beenden (wer startet, stoppt auch).

## Firmware-Ziel — `make_firmware.py`

Baut ein kleines, deterministisches Image mit gepflanzten Funden (alte Banner,
`etc/passwd`/`etc/shadow` mit schwachem Hash, Hardcoded-Credentials, Test-Private-
Key, eingebettetes gzip-Mitglied; binwalk erkennt zudem den Kernel-String).

```sh
python3 make_firmware.py build/firmware.bin
```

Datei im Firmware-Panel wählen: `tests/targets/build/firmware.bin`.
