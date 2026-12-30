# Metzgerei Konrad Güntersleben

Statische Website für GitHub Pages. Kein Build nötig, alle Dateien können direkt bearbeitet werden.

## Regelmäßig ändern

| Was | Wo |
| --- | --- |
| Öffnungszeiten, Betriebsurlaub | `assets/js/einstellungen.js` |
| Wochenblatt | PDF in den Hauptordner hochladen |
| Farben und Schriften | `assets/css/stil.css`, oberster Block |

Der Urlaubshinweis erscheint und verschwindet nach Datum von selbst. Ändern sich die Öffnungszeiten,
auch die Tabellen in `index.html` und `kontakt.html` anpassen. Sie gelten für Besucher ohne JavaScript.

## Wochenblatt

1. Das Blatt in Word als PDF speichern. Der Dateiname ist egal.
2. Bei GitHub im Hauptordner **Add file > Upload files** wählen, PDF hineinziehen, **Commit changes**.
3. Der Ablauf „Wochenblatt übernehmen“ (Reiter **Actions**) erzeugt daraus
   `assets/images/wochenblatt.jpg` und `assets/js/wochenblatt.js`.
4. Website öffnen und vor allem die Preise prüfen.

Die Startseite zeigt die laufende Woche und wechselt am Tag nach deren Ende zur zweiten. Danach
steht dort „Das neue Wochenblatt erscheint in Kürze.“, bis ein neues Blatt da ist.

Gelesen wird Seite 1 der gewohnten Word-Tabelle. Das Word-Blatt enthält unsichtbare Reste alter
Ausgaben, darum zählt nur Text, der auch im Bild zu sehen ist. Unklare Felder werden ausgelassen und im
Ablauf als Warnung gemeldet. Andere Blätter (zum Beispiel Feiertagsgrüße) erscheinen als Bild mit
neutralem Satz. Ändert sich die Tabelle, die Maße oben in `.github/scripts/wochenblatt.py` anpassen. Korrekturen sind in
`assets/js/wochenblatt.js` möglich und gelten bis zur nächsten PDF.

Die PDF ist öffentlich abrufbar, auch ihre Dokumenteigenschaften (zum Beispiel der Verfasser).

## Datenschutz

- Keine Cookies, kein localStorage, keine Statistik. Deshalb kein Cookie-Banner.
- Schriften liegen in `assets/fonts` (SIL Open Font License, Lizenztexte daneben).
- Eine Content-Security-Policy in jeder Seite blockiert fremde Server. Wer später etwas Externes
  einbindet, muss sie erweitern und die Datenschutzerklärung ergänzen.
- Der 360°-Rundgang (Google Street View) lädt erst nach Einwilligung per Klick.

## Bilder

Logo: https://pixabay.com/de/vectors/schwein-schweinefleisch-575824/

## Versionen

- v12.0: Neues Design in Beige, Wochenblatt automatisch aus PDF, gemeinsame CSS- und JS-Dateien, Rechtstexte überarbeitet
- v11.0: Heiße Theke statt Olivenöl, Werbung für KW 2/3
- v10.0: wie v7.0 mit Werbung für KW 50/51
- v9.0: Verlinkung auf Instagram
- v8.0: Gewinner der Trikot-Verlosung auf der Startseite
- v7.0: Angebotsflyer Olivenöl und Willkommenstext
