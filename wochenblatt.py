"""Erzeugt aus wochenblatt.pdf das Bild und die Angebotsdaten für die Website.

Gelesen werden die Formularfelder der ausfüllbaren PDF. Unvollständige oder
unklare Angebote fehlen im Text und werden im Ablauf als Warnung gemeldet.
"""
import datetime
import json
import re
import subprocess

from pypdf import PdfReader

PDF = "wochenblatt.pdf"
BILD = "assets/images/wochenblatt"          # pdftoppm ergänzt .jpg
DATEN = "assets/js/wochenblatt.js"
MONATE = ["januar", "februar", "märz", "april", "mai", "juni", "juli", "august",
          "september", "oktober", "november", "dezember"]


def warnung(text):
    print(f"::warning::{text}")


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


def preis(text):
    m = re.fullmatch(r"(\d{1,3})[.,](\d{2})", re.sub(r"€|euro?|\s", "", text.lower()))
    return f"{m.group(1)},{m.group(2)} €" if m else None


def lesen():
    felder = PdfReader(PDF).get_fields() or {}
    if "w1_name1" not in felder:
        warnung("Keine ausfüllbaren Felder gefunden. Bitte die PDF speichern, nicht als neue PDF drucken. "
                "Die Website zeigt nur das Bild und einen neutralen Satz.")
        return {}

    def wert(name):
        return re.sub(r"\s+", " ", str(felder.get(name, {}).get("/V") or "")).strip()

    wochen = []
    for w in (1, 2):
        angebote = []
        for i in range(1, 9):
            name, betrag = wert(f"w{w}_name{i}"), wert(f"w{w}_preis{i}")
            if not name and not betrag:
                continue
            if not name or not preis(betrag) or not wert(f"w{w}_menge{i}"):
                warnung(f"{w}. Woche, Angebot {i} ({name or 'ohne Name'}): Name, Menge oder Preis fehlt oder ist unklar.")
                continue
            angebote.append({"name": name, "menge": wert(f"w{w}_menge{i}"), "preis": preis(betrag),
                             "zusatz": wert(f"w{w}_zusatz{i}")})
        tage = zeitraum(wert(f"woche{w}"))
        if angebote and not tage:
            warnung(f"Zeitraum der {w}. Woche ist unklar. Die Woche fehlt auf der Website.")
        elif angebote:
            wochen.append({"von": tage[0], "bis": tage[1], "angebote": angebote})
    wochen.sort(key=lambda x: x["von"])
    if len(wochen) == 2 and wochen[0]["bis"] >= wochen[1]["von"]:
        warnung("Die beiden Wochen überschneiden sich. Bitte die Zeiträume prüfen.")
    if not wochen:
        return {}
    immer = [{"wann": wert(f"warm{i}_wann"), "name": wert(f"warm{i}_name"), "vorbestellen": True}
             for i in (1, 2, 3) if wert(f"warm{i}_wann") and wert(f"warm{i}_name")]
    hinweis = wert("hinweis")
    return {"wochen": wochen, "immer": immer, "hinweis": [hinweis] if hinweis else []}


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
