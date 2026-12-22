"""Gestaltete Rechnungsmail, Vorschau an sich selbst und Rechnungen für einzelne Bestellungen."""

import re
import smtplib
import sqlite3
from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest

from tagesrechnung import cli, ebay
from tagesrechnung.ablauf import ausfuehren
from tagesrechnung.rechnungsbuch import Rechnungsbuch

from .conftest import FalscherVersand, zeile
from .test_ebay import RELAIS, FalschesEbay, artikel, bestellung, verbunden

TAG = date(2026, 11, 22)
ABEND = datetime(2026, 11, 22, 23, 55, tzinfo=ZoneInfo("Europe/Berlin"))
CHEF = "chef@test.example"


@pytest.fixture
def server(monkeypatch):
    falsch = FalschesEbay()
    monkeypatch.setattr(ebay, "_http", falsch)
    return falsch


@pytest.fixture
def postausgang(monkeypatch):
    """Fängt alles ab, was über SMTP hinausginge."""
    gesendet = []

    class Smtp:
        def __init__(self, *a, **k): ...
        def starttls(self, context=None): ...
        def login(self, *a): ...
        def quit(self): ...
        def close(self): ...

        def send_message(self, nachricht):
            gesendet.append(nachricht)

    monkeypatch.setattr(smtplib, "SMTP", Smtp)
    return gesendet


def rechnungen(konfig):
    buch = Rechnungsbuch.oeffnen(konfig.speicher.datenbank, nur_kopie=True)
    try:
        return buch.alle()
    finally:
        buch.schliessen()


def html(nachricht) -> str:
    return nachricht.get_body(("html",)).get_content()


# --- Gestaltete Mail ----------------------------------------------------------------------------------


def test_gestaltete_mail_zeigt_die_gekauften_artikel(projekt, server, versand):
    konfig = verbunden(projekt.einstellung("email", "html = true"), server, "erst_nach_versand = false")
    server.bestellungen = [bestellung(positionen=[artikel("Leuchte <Sirius> & Co", "49.95", menge=2)])]
    ausfuehren(konfig, TAG, versand=versand, jetzt=ABEND)
    (nachricht,) = versand.nachrichten
    seite = html(nachricht)

    assert "Leuchte &lt;Sirius&gt; &amp; Co" in seite and "<Sirius>" not in seite
    assert re.search(r">2</td>.*?99,90 €", seite, re.S)
    assert "Versandkosten" in seite and "4,90 €" in seite and "104,80 €" in seite
    assert "bereits bezahlt" in seite and "eBay-Bestellung" in seite
    assert ">Ihre Rechnung</h1>" in seite
    assert "Bestellt am" in seite  # Versandtag nicht bekannt
    assert not re.search(r"<a\b|<img|https?://", seite)  # eBay blockiert Links teilweise
    # Textfassung und PDF sind weiterhin dabei
    assert "Guten Tag Erika Musterfrau" in nachricht.get_body(("plain",)).get_content()
    (pdf,) = nachricht.iter_attachments()
    assert pdf.get_content_type() == "application/pdf" and pdf.get_filename() in seite


def test_passt_aufs_handy_auch_ohne_stilblock(projekt, versand):
    """Mail-Dienste entfernen <style> teilweise – die Ränder am Element müssen für das Handy reichen."""
    konfig = projekt.bestellungen(zeile(1, "22.11.2026")).einstellung("email", "html = true").konfig()
    ausfuehren(konfig, TAG, versand=versand, jetzt=ABEND)
    seite = re.sub(r"<style>.*?</style>", "", html(versand.nachrichten[0]), flags=re.S)
    raender = [int(r) for r in re.findall(r'class="(?:rand|innen)"[^>]*?padding:\d+(?:px)? ?(\d*)', seite) if r]
    assert raender == [24, 24]


def test_ohne_schalter_bleibt_es_bei_text(projekt, versand):
    konfig = projekt.bestellungen(zeile(1, "22.11.2026")).konfig()
    ausfuehren(konfig, TAG, versand=versand, jetzt=ABEND)
    assert versand.nachrichten[0].get_body(("html",)) is None


def test_nettopreise_und_keine_behauptung_ueber_zahlung(projekt, versand):
    konfig = (projekt.bestellungen(zeile(1, "22.11.2026", preis="100,00"))
              .einstellung("rechnung", 'preise_sind = "netto"').einstellung("email", "html = true").konfig())
    ausfuehren(konfig, TAG, versand=versand, jetzt=ABEND)
    seite = html(versand.nachrichten[0])
    assert "zzgl. Umsatzsteuer" in seite and "19,00 €" in seite and "119,00 €" in seite
    assert "bereits bezahlt" not in seite


def test_unterwegs_nur_kurz_nach_dem_versand(projekt, versand):
    from dataclasses import replace
    from datetime import timedelta

    from tagesrechnung.mailhtml import rechnungsmail

    konfig = projekt.bestellungen(zeile(1, "22.11.2026")).konfig()
    ausfuehren(konfig, TAG, versand=versand, jetzt=ABEND)
    (r,) = rechnungen(konfig)
    for tage, unterwegs in [(0, True), (2, True), (3, False), (9, False)]:
        seite = rechnungsmail(konfig, replace(r, versendet=True, leistungsdatum=r.rechnungsdatum - timedelta(days=tage)))
        assert "Versendet am" in seite and ("Ihre Bestellung ist unterwegs." in seite) is unterwegs, tage
    assert "unterwegs" not in rechnungsmail(konfig, r)  # Versand nicht bekannt


def test_rechnungsbuch_aus_aelterer_version(projekt, versand):
    """Das Rechnungsbuch auf dem Mac kennt die neue Spalte noch nicht – alte Einträge bleiben erhalten."""
    konfig = projekt.bestellungen(zeile(1, "21.11.2026")).einstellung("email", "html = true").konfig()
    gestoert = FalscherVersand(fehler_fuer={"erika@example.com"})
    ausfuehren(konfig, date(2026, 11, 21), versand=gestoert, jetzt=ABEND)
    with sqlite3.connect(konfig.speicher.datenbank) as db:
        db.execute("ALTER TABLE rechnungen DROP COLUMN details")
    db.close()

    projekt.bestellungen(zeile(1, "21.11.2026"), zeile(2, "22.11.2026"))
    bericht = ausfuehren(konfig, TAG, versand=versand, jetzt=ABEND)
    assert bericht.versendet == ["RE-2026-00001", "RE-2026-00002"]
    alt, neu = map(html, versand.nachrichten)
    assert "10,00 €" in alt and "Kaffee" not in alt  # ohne Artikelliste, aber mit Betrag
    assert "Kaffee" in neu


# --- Vorschau an sich selbst -----------------------------------------------------------------------------


def test_vorschau_geht_nie_an_den_kaeufer(projekt, server, postausgang):
    konfig = verbunden(projekt.einstellung("email", 'html = true\nbcc = ["buch@test.example"]'), server)
    server.bestellungen = [bestellung("12-00001-00001"), bestellung("12-00002-00002", benutzer="max")]
    c = ["-c", str(projekt.config), "--datum", "22.11.2026"]

    assert cli.main(["ausfuehren", *c, "--vorschau-an", CHEF]) == 0
    assert len(postausgang) == 2
    for nachricht in postausgang:
        assert nachricht["To"] == CHEF
        assert nachricht["Bcc"] is None and nachricht["Cc"] is None
        assert nachricht["Subject"].startswith("[Vorschau] ")
        assert RELAIS not in nachricht.as_string()
    # nichts festgeschrieben: der echte Lauf vergibt dieselbe Nummer
    assert not konfig.speicher.datenbank.exists() and not konfig.speicher.archiv.exists()


def test_vorschau_braucht_adresse(projekt):
    projekt.bestellungen(zeile(1, "22.11.2026")).konfig()
    assert cli.main(["ausfuehren", "-c", str(projekt.config), "--vorschau-an", "ich"]) == 2


# --- Einzelne Bestellung ----------------------------------------------------------------------------------


def test_nur_eine_bestellung_trotz_abrechnen_ab(projekt, server, postausgang):
    projekt.einstellung("rechnung", "abrechnen_ab = 2026-11-22")
    konfig = verbunden(projekt, server)
    server.bestellungen = [
        bestellung("12-00001-00001", "2026-11-14T10:00:00.000Z"),
        bestellung("12-00002-00002", "2026-11-15T10:00:00.000Z", benutzer="max", email="max@members.ebay.com"),
        bestellung("12-00003-00003", "2026-11-15T11:00:00.000Z", benutzer="tim", gesamt="1.00"),  # fehlerhaft
    ]
    c = ["-c", str(projekt.config), "--datum", "22.11.2026"]
    assert cli.main(["ausfuehren", *c, "--bestellung", "12-00002-00002"]) == 0
    (nachricht,) = postausgang
    assert nachricht["To"].addresses[0].addr_spec == "max@members.ebay.com"
    assert [r.bestellnummern for r in rechnungen(konfig)] == [("12-00002-00002",)]

    # Der normale Lauf rührt die alten Bestellungen weiterhin nicht an
    assert cli.main(["ausfuehren", *c, "--nachholen", "13"]) == 0
    assert len(postausgang) == 1
    # Zweites Mal: Hinweis statt doppelter Rechnung
    assert cli.main(["ausfuehren", *c, "--bestellung", "12-00002-00002"]) == 1
    assert len(postausgang) == 1


def test_einzelne_bestellung_stellt_keine_anderen_zu(projekt, versand):
    konfig = projekt.bestellungen(zeile(1, "22.11.2026"), zeile(2, "22.11.2026", kunde="K2", email="max@example.com")).konfig()
    ausfuehren(konfig, TAG, versand=FalscherVersand({"erika@example.com"}), jetzt=ABEND,
               nur_bestellungen=frozenset({"1"}))  # Rechnung an Erika bleibt offen
    ausfuehren(konfig, TAG, versand=versand, jetzt=ABEND, nur_bestellungen=frozenset({"2"}))
    assert [n["To"].addresses[0].addr_spec for n in versand.nachrichten] == ["max@example.com"]


def test_unbekannte_bestellung_wird_gemeldet(projekt, versand):
    konfig = projekt.bestellungen(zeile(1, "22.11.2026")).konfig()
    bericht = ausfuehren(konfig, TAG, versand=versand, jetzt=ABEND, nur_bestellungen=frozenset({"99"}))
    assert not versand.nachrichten and "Bestellung 99 ist nicht abrechenbar" in bericht.datenfehler[0]


def test_bestellung_nach_artikel_suchen(projekt, server, capsys):
    verbunden(projekt, server)
    jetzt = datetime.now(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    server.bestellungen = [
        bestellung("12-00001-00001", jetzt, positionen=[artikel("OSRAM Sirius SIG Leuchte", "20.00")]),
        bestellung("12-00002-00002", jetzt, positionen=[artikel("LED-Röhre", "9.90")], benutzer="max"),
    ]
    assert cli.main(["ebay-pruefen", "-c", str(projekt.config), "--suche", "osram sirius"]) == 0
    ausgabe = capsys.readouterr().out
    assert "12-00001-00001" in ausgabe and "1 × OSRAM Sirius SIG Leuchte" in ausgabe
    assert "12-00002-00002" not in ausgabe
    assert cli.main(["ebay-pruefen", "-c", str(projekt.config), "--suche", "philips"]) == 0
    assert "passt zu „philips“" in capsys.readouterr().out
