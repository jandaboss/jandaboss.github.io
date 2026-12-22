"""Gestaltete Fassung der Rechnungsmail (HTML).

E-Mail-Programme verstehen nur einfaches HTML: Aufbau mit Tabellen, Farben und Abstände direkt am
Element. Die Angaben am Element beschreiben das Handy-Layout; der Stilblock im Kopf vergrößert nur für breite
Bildschirme. Manche Dienste entfernen ihn beim Versand – dann bleibt das Handy-Layout übrig, das überall passt.
Bewusst ohne Links und Bilder – eBay leitet die Mail an den Käufer weiter und blockiert Links
teilweise, Bilder zeigen viele Programme erst nach einem Klick an. Die Textfassung geht immer mit.
"""

from __future__ import annotations

from decimal import Decimal
from html import escape

from . import formate
from .konfiguration import Konfiguration
from .modelle import GespeicherteRechnung

DUNKEL = "#1b1f24"
GRAU = "#5a626b"
LINIE = "#d5dade"
SCHRIFT = "font-family:'Helvetica Neue',Helvetica,Arial,sans-serif"
TEXT = f"{SCHRIFT};font-size:16px;line-height:26px;color:{DUNKEL}"

# So viele Tage nach dem Versand heißt es noch „Ihre Bestellung ist unterwegs“
UNTERWEGS_TAGE = 2

_TABELLE = '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="border-collapse:collapse">'


def pdf_name(nummer: str) -> str:
    return f"Rechnung_{formate.dateiname(nummer)}.pdf"


def ist_bezahlt(konfig: Konfiguration) -> bool:
    """Bei eBay werden (mit nur_bezahlte) ausschließlich bezahlte Bestellungen abgerechnet."""
    return konfig.quelle.ebay is not None and konfig.quelle.ebay.nur_bezahlte


def rechnungsmail(konfig: Konfiguration, r: GespeicherteRechnung) -> str:
    symbol = konfig.rechnung.waehrungssymbol
    ebay = konfig.quelle.typ == "ebay"
    anrede = f"Guten Tag {r.kunde_name}," if r.kunde_name else "Guten Tag,"
    if r.versendet and (r.rechnungsdatum - r.leistungsdatum).days <= UNTERWEGS_TAGE:
        einleitung = ("vielen Dank für Ihren Einkauf! Ihre Bestellung ist unterwegs. "
                      "Die Rechnung dazu finden Sie als PDF im Anhang.")
    else:  # Rechnung kommt später als üblich – das Paket kann schon da sein
        einleitung = "vielen Dank für Ihren Einkauf! Die Rechnung zu Ihrer Bestellung finden Sie als PDF im Anhang."

    bestellung = ("eBay-" if ebay else "") + ("Bestellungen" if len(r.bestellnummern) > 1 else "Bestellung")
    angaben = [
        ("Rechnung", r.nummer),
        (bestellung, ", ".join(r.bestellnummern)),
        ("Versendet am" if r.versendet else "Bestellt am", formate.datum(r.leistungsdatum)),
    ]
    unterschrift = [t for t in (konfig.firma.inhaber, konfig.firma.name) if t]

    return f"""<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light">
<title>Rechnung {escape(r.nummer)}</title>
<style>
@media (min-width: 621px) {{
  .rand {{ padding: 40px 16px !important; }}
  .innen {{ padding-left: 44px !important; padding-right: 44px !important; }}
  .titel {{ font-size: 34px !important; line-height: 40px !important; }}
}}
</style>
</head>
<body style="margin:0;padding:0;background:#e6e9ec">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" bgcolor="#e6e9ec"><tr>
<td class="rand" align="center" style="padding:0">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" border="0" bgcolor="#ffffff" style="width:100%;max-width:600px;background:#ffffff">
<tr><td class="innen" bgcolor="{DUNKEL}" style="padding:26px 24px 24px;background:{DUNKEL};{SCHRIFT};font-size:25px;line-height:32px;font-weight:bold;color:#ffffff">{escape(konfig.firma.name)}</td></tr>
<tr><td class="innen" align="left" style="padding:34px 24px 36px;{TEXT}">
<h1 class="titel" style="margin:0 0 26px;{SCHRIFT};font-size:27px;line-height:34px;font-weight:bold;color:{DUNKEL}">Ihre Rechnung</h1>
<p style="margin:0 0 12px">{escape(anrede)}</p>
<p style="margin:0 0 26px">{escape(einleitung)}</p>
{_angaben(angaben)}
{_artikel(r, symbol, ist_bezahlt(konfig))}
{_anhang(pdf_name(r.nummer))}
<p style="margin:0">Viele Grüße<br>{"<br>".join(escape(z) for z in unterschrift)}</p>
</td></tr>
</table>
</td>
</tr></table>
</body>
</html>
"""


def _angaben(zeilen: list[tuple[str, str]]) -> str:
    linie = f"padding:11px 0;border-bottom:1px solid {LINIE};{TEXT}"
    inhalt = "\n".join(
        f'<tr><td align="left" valign="top" style="{linie};color:{GRAU};padding-right:16px">{escape(name)}</td>'
        f'<td align="right" valign="top" style="{linie}">{escape(wert)}</td></tr>'
        for name, wert in zeilen
    )
    return f'<div style="border-top:2px solid {DUNKEL};margin:0 0 26px">{_TABELLE}\n{inhalt}\n</table></div>'


def _menge(menge: Decimal, einheit: str) -> str:
    """Versand, Rabatt usw. haben Menge 1 ohne Einheit – dort bleibt die Spalte leer."""
    if menge == 1 and not einheit:
        return ""
    return formate.zahl(menge) + (f" {einheit}" if einheit and einheit != "Stk." else "")


def _artikel(r: GespeicherteRechnung, symbol: str, bezahlt: bool) -> str:
    kopf = (f"padding:0 0 8px;border-bottom:2px solid {DUNKEL};{SCHRIFT};font-size:14px;line-height:20px;"
            f"font-weight:normal;color:{GRAU}")
    zelle = f"padding:11px 0;border-bottom:1px solid {LINIE};{TEXT}"

    def zeile(name: str, menge: str, preis: str) -> str:
        return (
            f'<tr><td align="left" valign="top" style="{zelle};padding-right:12px">{escape(name)}</td>'
            f'<td align="right" valign="top" style="{zelle}">{escape(menge) or "&nbsp;"}</td>'
            f'<td align="right" valign="top" style="{zelle};padding-left:16px;white-space:nowrap">{escape(preis)}</td></tr>'
        )

    zeilen = [zeile(p.artikel, _menge(p.menge, p.einheit), formate.betrag(p.gesamt, symbol)) for p in r.positionen]
    if r.positionen and sum((p.gesamt for p in r.positionen), Decimal(0)) != r.brutto:  # Nettopreise
        zeilen.append(zeile("zzgl. Umsatzsteuer", "", formate.betrag(r.steuer, symbol)))
    kopfzeile = (
        f'<tr><th align="left" width="58%" style="{kopf}">Artikel</th><th align="right" width="16%" style="{kopf}">Menge</th>'
        f'<th align="right" width="26%" style="{kopf}">Preis</th></tr>\n' if zeilen else ""
    )
    bezahlt_text = f'<br><span style="color:{GRAU}">bereits bezahlt</span>' if bezahlt else ""
    summe = (
        f'<tr><td align="left" valign="top" style="padding:14px 0 0;{TEXT}"><strong>Gesamt</strong>{bezahlt_text}</td>'
        f'<td align="right" valign="top" colspan="2" style="padding:10px 0 0;{SCHRIFT};font-size:26px;line-height:32px;'
        f'font-weight:bold;color:{DUNKEL};white-space:nowrap">{escape(formate.betrag(r.brutto, symbol))}</td></tr>'
    )
    tabelle = _TABELLE.replace(' role="presentation"', "")  # echte Datentabelle, für Vorleseprogramme
    return f'<div style="margin:0 0 26px">{tabelle}\n{kopfzeile}{chr(10).join(zeilen)}\n{summe}\n</table></div>'


def _anhang(name: str) -> str:
    return (
        f'<div style="margin:0 0 26px"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
        f'bgcolor="#fff0dc" style="background:#fff0dc"><tr><td width="45" valign="middle" style="padding:14px 0 14px 16px">'
        f'<table role="presentation" cellpadding="0" cellspacing="0" border="0"><tr><td bgcolor="{DUNKEL}" style="padding:9px 10px;'
        f'background:{DUNKEL};{SCHRIFT};font-size:13px;line-height:18px;font-weight:bold;color:#ffffff">PDF</td></tr></table></td>'
        f'<td align="left" valign="middle" style="padding:14px 16px;{SCHRIFT};font-size:15px;line-height:21px;color:{DUNKEL}">'
        f'<strong>{escape(name)}</strong><br><span style="color:#4d545c">im Anhang dieser E-Mail</span></td></tr></table></div>'
    )
