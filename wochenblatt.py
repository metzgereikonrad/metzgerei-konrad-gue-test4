"""Erzeugt aus wochenblatt.pdf das Bild und die Angebotsdaten für die Website.

Das Word-Blatt enthält unsichtbare Textreste früherer Ausgaben, auch alte Preise.
Deshalb wird jedes Feld der Tabelle doppelt gelesen: aus dem Text der PDF und per
Texterkennung aus dem fertigen Bild. Übernommen wird nur, was in beiden steht.
Felder mit Zweifeln fehlen im Text, das Bild des Blattes zeigt sie trotzdem.
"""
import csv
import datetime
import difflib
import io
import json
import os
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from PIL import Image

PDF = "wochenblatt.pdf"
BILD = "assets/images/wochenblatt"          # pdftoppm ergänzt .jpg
DATEN = "assets/js/wochenblatt.js"
DPI = 300

# Lage der Tabellenlinien als Anteil der Seite (Word-Vorlage, A4 quer)
SPALTEN = [0.0684, 0.2791, 0.4915, 0.5040, 0.7164, 0.9282]
ZEILEN = [0.2427, 0.3766, 0.5121, 0.6484, 0.7839]
DATUM_OBEN, FUSS_OBEN, FUSS_UNTEN = 0.198, 0.942, 0.985
TAFEL_UNTEN = 0.9194

PREIS = re.compile(r"^\d{1,3},\d{2}$")
MONATE = ["januar", "februar", "märz", "april", "mai", "juni", "juli", "august",
          "september", "oktober", "november", "dezember"]


def warnung(text):
    print(f"::warning::{text}")


def pdf_woerter():
    with tempfile.TemporaryDirectory() as ordner:
        ziel = os.path.join(ordner, "t.xml")
        subprocess.run(["pdftotext", "-bbox", "-f", "1", "-l", "1", PDF, ziel], check=True)
        with open(ziel, encoding="utf-8") as f:
            roh = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", f.read())
    seite = next(ET.fromstring(roh).iter("{http://www.w3.org/1999/xhtml}page"))
    b, h = float(seite.get("width")), float(seite.get("height"))
    return [{"t": w.text, "x0": float(w.get("xMin")) / b, "x1": float(w.get("xMax")) / b,
             "y0": float(w.get("yMin")) / h, "y1": float(w.get("yMax")) / h}
            for w in seite if w.text and w.text.strip()]


def seitenbild():
    with tempfile.TemporaryDirectory() as ordner:
        ziel = os.path.join(ordner, "s")
        subprocess.run(["pdftoppm", "-f", "1", "-singlefile", "-gray", "-png", "-r", str(DPI), PDF, ziel], check=True)
        return Image.open(ziel + ".png").convert("L").copy()


def linien(bild):
    """Prüft, ob die bekannte Tabelle vorliegt, und liefert ihre genaue Lage."""
    b, h = bild.size
    dunkel = bild.point(lambda v: 255 if v < 128 else 0)

    def suche(anteil, senkrecht, von, bis):
        gross = b if senkrecht else h
        best = (0, 0)
        for p in range(int((anteil - 0.007) * gross), int((anteil + 0.007) * gross)):
            streifen = dunkel.crop((p, von, p + 1, bis) if senkrecht else (von, p, bis, p + 1))
            best = max(best, (streifen.histogram()[255] / (bis - von), p))
        return best[1] / gross if best[0] > 0.85 else None

    oben, unten = int(ZEILEN[0] * h) + 20, int(ZEILEN[4] * h) - 20
    links, rechts = int(SPALTEN[0] * b) + 20, int(SPALTEN[1] * b) - 20
    s = [suche(x, True, oben, unten) for x in SPALTEN]
    z = [suche(y, False, links, rechts) for y in ZEILEN]
    # Die beiden Mittellinien und alle Zeilen müssen da sein, den Rahmen verdeckt die Verzierung
    if s[1] is None or s[4] is None or None in z:
        return None
    return [x or fest for x, fest in zip(s, SPALTEN)], z


def erkannt(bild, x0, y0, x1, y1, modus="6", faktor=1.0):
    """Texterkennung in einem Ausschnitt, Koordinaten als Anteil der Seite."""
    b, h = bild.size
    ecke = (int(x0 * b) + 4, int(y0 * h) + 5)
    feld = bild.crop((*ecke, int(x1 * b) - 16, int(y1 * h) - 5))
    feld = feld.resize((round(feld.width * faktor), round(feld.height * faktor)), Image.LANCZOS)
    rand = Image.new("L", (feld.width + 60, feld.height + 60), 255)
    rand.paste(feld, (30, 30))
    puffer = io.BytesIO()
    rand.save(puffer, "PNG")
    tsv = subprocess.run(["tesseract", "-", "-", "-l", "deu", "--psm", modus, "--dpi", str(DPI), "tsv"],
                         input=puffer.getvalue(), capture_output=True, check=True).stdout.decode("utf-8")
    woerter = []
    for r in csv.DictReader(io.StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE):
        if r["level"] == "5" and r["text"].strip():
            y = (int(r["top"]) - 30) / faktor + ecke[1]
            woerter.append({"t": r["text"].strip(), "y0": y / h, "y1": (y + int(r["height"]) / faktor) / h})
    return woerter


def kern(t):
    return re.sub(r"[^0-9a-zäöüß,]", "", t.lower()).strip(",")


def gleich(a, b):
    a, b = kern(a), kern(b)
    if re.search(r"\d", a + b):
        return a == b                        # Zahlen müssen exakt stimmen
    return bool(a) and difflib.SequenceMatcher(None, a, b).ratio() >= 0.75


def sichtbar(worte, bild, x0, y0, x1, y1, modus="6", faktor=1.0):
    """Text eines Feldes, zeilenweise. None, wenn PDF und Bild nicht zusammenpassen."""
    im_feld = [w for w in worte if x0 - 0.004 < (w["x0"] + w["x1"]) / 2 < x1 and y0 < (w["y0"] + w["y1"]) / 2 < y1]
    gelesen = erkannt(bild, x0, y0, x1, y1, modus, faktor)
    offen, treffer = list(gelesen), []
    for w in im_feld:
        if not kern(w["t"]):
            continue
        passend = [g for g in offen if gleich(w["t"], g["t"]) and min(w["y1"], g["y1"]) > max(w["y0"], g["y0"])]
        if passend:
            offen.remove(passend[0])
            treffer.append(w)
    # Zahl oder Wort im Bild, das die PDF nicht kennt: lieber nichts übernehmen
    if any(re.search(r"\d", g["t"]) or len(kern(g["t"])) > 3 for g in offen):
        return None
    zeilen = []
    for w in sorted(treffer, key=lambda w: (w["y0"] + w["y1"]) / 2):
        mitte = (w["y0"] + w["y1"]) / 2
        if zeilen and mitte - zeilen[-1][0] < 0.012:
            zeilen[-1][1].append(w)
        else:
            zeilen.append((mitte, [w]))
    return [" ".join(w["t"] for w in sorted(z, key=lambda w: w["x0"])) for _, z in zeilen]


def verbinden(zeilen):
    text = ""
    for z in zeilen:
        text = text[:-1] + z if text.endswith("-") and z[:1].islower() else (text + " " + z).strip()
    return text


def angebot(zeilen):
    """Ein Feld mit Name, Menge und genau einem Preis."""
    if not zeilen:
        return None
    zusatz = ""
    if zeilen[0].endswith(":"):
        zusatz, zeilen = zeilen[0][:-1], zeilen[1:]
    name, menge, preise = [], "", []
    for z in zeilen:
        m = re.match(r"^(?:(\d+)\s*(gr?|kg|ml|l)\b\.?|(Stück|Stk\.?|Paar|Packung|Pack\.?|Portion))(?=\s|$)", z, re.I)
        if m:
            einheit = (m.group(2) or "").lower()
            menge = f"{m.group(1)} {'g' if einheit == 'gr' else einheit}" if m.group(1) else m.group(3)
            z = z[m.end():].strip()
        rest = []
        for t in z.replace("€", " ").split():
            (preise if PREIS.match(t) else rest).append(t)
        if rest:
            name.append(" ".join(rest))
    if not name or not menge or len(preise) != 1:
        return None
    return {"name": verbinden(name), "menge": menge, "preis": preise[0] + " €", "zusatz": zusatz}


def zeitraum(text):
    m = re.search(r"(\d{1,2})\.\s*([a-zä]+)?\s*(\d{4})?\s*bis\s*(?:zum\s*)?(\d{1,2})\.\s*([a-zä]+)\s*(\d{4})", text.lower())
    if not m:
        return None
    try:
        jahr, monat = int(m.group(6)), MONATE.index(m.group(5)) + 1
        bis = datetime.date(jahr, monat, int(m.group(4)))
        monat_von = MONATE.index(m.group(2)) + 1 if m.group(2) else monat
        jahr_von = int(m.group(3)) if m.group(3) else jahr - (monat_von > monat)
        von = datetime.date(jahr_von, monat_von, int(m.group(1)))
    except ValueError:
        return None
    return (von.isoformat(), bis.isoformat()) if 0 <= (bis - von).days <= 14 else None


def lesen():
    worte = pdf_woerter()
    if not worte:
        warnung("Kein Text in der PDF. Die Website zeigt nur das Bild und einen neutralen Satz.")
        return {}
    bild = seitenbild()
    lage = linien(bild)
    if not lage:
        warnung("Das Blatt hat nicht die gewohnte Tabelle. Die Website zeigt nur das Bild und einen neutralen Satz.")
        return {}
    s, z = lage
    wochen, immer = [], []
    for nr, (a, m, e) in enumerate(((0, 1, 2), (3, 4, 5)), 1):
        tage = zeitraum(" ".join(sichtbar(worte, bild, s[a], DATUM_OBEN, s[e], z[0]) or []))
        if not tage:
            warnung(f"Zeitraum der {nr}. Woche nicht lesbar. Die Woche fehlt im Text der Website.")
        angebote = []
        for i in range(4):
            for l, r in ((a, m), (m, e)):
                feld = None
                for faktor in (1.0, 0.7, 1.4):   # bei Zweifeln in anderer Größe erneut lesen
                    feld = feld or angebot(sichtbar(worte, bild, s[l], z[i], s[r], z[i + 1], "6", faktor))
                if feld:
                    angebote.append(feld)
                else:
                    warnung(f"{nr}. Woche, Zeile {i + 1}, {'links' if l == a else 'rechts'}: nicht eindeutig lesbar, bitte prüfen.")
        if tage and angebote:
            wochen.append({"von": tage[0], "bis": tage[1], "angebote": angebote})
        for l, r in ((a, m), (m, e)):       # letzte Zeile: Mittagsangebote ohne Preis
            zeilen = sichtbar(worte, bild, s[l], z[4], s[r], TAFEL_UNTEN) or []
            if len(zeilen) > 1 and re.search(r"(montag|dienstag|mittwoch|donnerstag|freitag|samstag)", zeilen[0], re.I):
                text = [x for x in zeilen[1:] if "vorbestellen" not in x.lower()]
                immer.append({"wann": zeilen[0].rstrip(":"), "name": verbinden(text),
                              "vorbestellen": len(text) < len(zeilen) - 1})
    fuss = " ".join(sichtbar(worte, bild, 0.05, FUSS_OBEN, 0.95, FUSS_UNTEN, "7") or [])
    fuss = re.sub(r"!+\s*(?=\S)", "! ", re.sub(r"!+", "!", fuss)).strip()
    return {"wochen": wochen, "immer": immer, "hinweis": [fuss] if fuss else []} if wochen else {}


def main():
    subprocess.run(["pdftoppm", "-f", "1", "-singlefile", "-jpeg", "-jpegopt", "quality=82",
                    "-scale-to", "2200", PDF, BILD], check=True)
    daten = lesen()
    with open(DATEN, "w", encoding="utf-8") as f:
        f.write("/* Wird aus wochenblatt.pdf erzeugt. Korrekturen hier gelten bis zur nächsten PDF. */\n"
                "window.WOCHENBLATT = " + json.dumps(daten, ensure_ascii=False, indent=2) + ";\n")
    print(json.dumps(daten, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
