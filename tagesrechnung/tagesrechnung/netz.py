"""Gemeinsame Einstellungen für sichere Verbindungen (eBay, Mailserver)."""

from __future__ import annotations

import logging
import socket
import ssl
import time

log = logging.getLogger(__name__)


def ssl_kontext() -> ssl.SSLContext:
    """TLS-Kontext mit den Zertifikaten des Systems und – falls installiert – denen von certifi.

    Das Python von python.org bringt unter macOS keine Systemzertifikate mit; ohne certifi
    schlügen dort alle Verbindungen zu eBay und zum Mailserver mit CERTIFICATE_VERIFY_FAILED fehl.
    """
    kontext = ssl.create_default_context()
    try:
        import certifi

        kontext.load_verify_locations(certifi.where())
    except (ImportError, OSError):
        pass
    return kontext


def _erreichbar(rechner: str, port: int) -> bool:
    try:
        with socket.create_connection((rechner, port), timeout=10):
            return True
    except OSError:  # auch: Name nicht auflösbar, Zeitüberschreitung
        return False


def auf_internet_warten(rechner: str, port: int, minuten: int) -> bool:
    """Wartet, bis ``rechner`` erreichbar ist, höchstens ``minuten`` Minuten; prüft einmal pro Minute.

    Gedacht für den täglichen Lauf: Wacht der Mac zur Startzeit nur kurz auf, ist das WLAN oft noch
    nicht da. Gezählt werden die Versuche, nicht die Uhrzeit – Zeit im Ruhezustand zählt also nicht mit.
    """
    for versuch in range(minuten + 1):
        if _erreichbar(rechner, port):
            if versuch:
                log.info("Internetverbindung ist wieder da")
            return True
        if versuch == 0 and minuten:
            log.warning("Keine Internetverbindung (%s nicht erreichbar) – warte darauf, höchstens %d Minuten",
                        rechner, minuten)
        if versuch < minuten:
            time.sleep(60)
    return False
