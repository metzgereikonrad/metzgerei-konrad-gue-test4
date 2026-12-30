/* Wochenblatt hochladen: prüft die PDF im Browser und legt sie über die GitHub-Schnittstelle
   in assets/wochenblatt ab. Der Zugangsschlüssel geht nur an GitHub und wird hier nicht gespeichert. */
(function () {
  "use strict";
  var API = "https://api.github.com/repos/", ORDNER = "assets/wochenblatt", ZIEL = ORDNER + "/wochenblatt.pdf";
  var MAX_MB = 20, PAUSE = 5000, VERSUCHE = 60;
  var datei = null;

  function $(id) { return document.getElementById(id); }
  function neu(art, text, klasse) {
    var x = document.createElement(art);
    if (text) x.textContent = text;
    if (klasse) x.className = klasse;
    return x;
  }
  function melde(text, art) {
    var m = $("meldung");
    m.textContent = text;
    m.className = "meldung " + (art || "");
    m.hidden = !text;
  }
  function warte(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }

  /* ---------- PDF prüfen ---------- */
  function datum(t) {
    var m = /^(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4}|\d{2})$/.exec(t);
    if (!m) return null;
    var j = +m[3] < 100 ? +m[3] + 2000 : +m[3], d = new Date(j, m[2] - 1, +m[1]);
    return d.getMonth() === m[2] - 1 && d.getDate() === +m[1] ? d : null;
  }
  function preis(t) {
    var m = /^(\d{1,3})[.,](\d{2})$/.exec(t.toLowerCase().replace(/€|euro?|\s/g, ""));
    return m ? m[1] + "," + m[2] + " €" : null;
  }
  function lesen(bytes) {
    return PDFLib.PDFDocument.load(bytes, { updateMetadata: false }).then(function (pdf) {
      var werte = {};
      pdf.getForm().getFields().forEach(function (f) {
        var v = f.acroField.dict.lookup(PDFLib.PDFName.of("V"));
        werte[f.getName()] = v && v.decodeText ? v.decodeText().replace(/\s+/g, " ").trim() : "";
      });
      return werte;
    });
  }
  function pruefen(w) {
    var feld = function (n) { return w[n] || ""; }, probleme = [], box = $("inhalt-pdf"), heute = new Date();
    heute.setHours(0, 0, 0, 0);
    box.textContent = "";
    if (!("w1_name1" in w)) {
      probleme.push("Diese PDF hat keine ausfüllbaren Felder. Auf der Website erscheint nur das Bild, ohne Preisliste. Für einen Feiertagsgruß ist das richtig. Ein normales Wochenblatt bitte speichern, nicht drucken.");
    } else {
      var raster = box.appendChild(neu("div", "", "zwei")), enden = [];
      [1, 2].forEach(function (n) {
        var von = datum(feld("von" + n)), bis = datum(feld("bis" + n)), zahl = 0;
        var tab = neu("table", "", "preise");
        tab.appendChild(neu("caption", "Vom " + (feld("von" + n) || "?") + " bis " + (feld("bis" + n) || "?")));
        var tb = tab.appendChild(neu("tbody"));
        for (var i = 1; i < 9; i++) {
          var name = feld("w" + n + "_name" + i), roh = feld("w" + n + "_preis" + i), menge = feld("w" + n + "_menge" + i);
          if (!name && !roh) continue;
          var ok = name && menge && preis(roh);
          if (!ok) probleme.push(n + ". Woche, Angebot " + i + " (" + (name || "ohne Namen") + "): Name, Menge oder Preis fehlt oder ist unklar. Das Angebot fehlt dann auf der Startseite.");
          var tr = tb.appendChild(neu("tr")), th = tr.appendChild(neu("th", name || "ohne Namen"));
          th.scope = "row";
          if (feld("w" + n + "_zusatz" + i)) th.appendChild(neu("small", feld("w" + n + "_zusatz" + i)));
          tr.appendChild(neu("td", menge || "?"));
          tr.appendChild(neu("td", preis(roh) || roh || "?"));
          zahl++;
        }
        if (!zahl) return;
        raster.appendChild(tab);
        var tage = von && bis ? Math.round((bis - von) / 864e5) : -1;
        if (tage < 0 || tage > 14) probleme.push(n + ". Woche: Der Zeitraum fehlt oder ist unklar. Schreibweise: 12.01.2027. Die Woche fehlt sonst auf der Startseite.");
        else {
          if (tage > 6) probleme.push(n + ". Woche: Der Zeitraum ist länger als eine Woche. Ist das gewollt?");
          if (bis < heute) probleme.push(n + ". Woche: Der Zeitraum ist schon vorbei.");
          enden.push([von, bis]);
        }
      });
      if (enden.length === 2 && enden[0][1] >= enden[1][0]) probleme.push("Die beiden Wochen überschneiden sich.");
      if (feld("hinweis")) box.appendChild(neu("p", feld("hinweis"), "wichtig"));
    }
    var liste = $("probleme");
    liste.textContent = "";
    probleme.forEach(function (t) { liste.appendChild(neu("li", t)); });
    $("probleme-box").hidden = !probleme.length;
    $("pruefung").hidden = false;
  }

  function gewaehlt(f) {
    datei = null;
    $("pruefung").hidden = true;
    $("senden").disabled = true;
    melde("");
    if (!f) return;
    if (f.size > MAX_MB * 1048576) return melde("Die Datei ist größer als " + MAX_MB + " MB.", "fehler");
    f.arrayBuffer().then(function (puffer) {
      var b = new Uint8Array(puffer);
      if (String.fromCharCode.apply(null, b.subarray(0, 5)) !== "%PDF-") return melde("Das ist keine PDF-Datei. Bitte wählen Sie das Wochenblatt als PDF.", "fehler");
      return lesen(b).then(function (w) { pruefen(w); }, function () { pruefen({}); }).then(function () {
        datei = b;
        $("senden").disabled = false;
      });
    }).catch(function () { melde("Die Datei ließ sich nicht öffnen. Bitte wählen Sie sie noch einmal aus.", "fehler"); });
  }

  /* ---------- GitHub ---------- */
  function Fehler(text) { this.text = text; }
  function anfrage(repo, schluessel, pfad, optionen) {
    var o = optionen || {};
    o.headers = { Accept: "application/vnd.github+json", Authorization: "Bearer " + schluessel, "X-GitHub-Api-Version": "2022-11-28" };
    o.cache = "no-store";
    o.credentials = "omit";
    return fetch(API + repo + pfad, o).catch(function () {
      throw new Fehler("GitHub ist gerade nicht erreichbar. Prüfen Sie die Internetverbindung und versuchen Sie es noch einmal.");
    });
  }
  function base64(b) {
    var s = "";
    for (var i = 0; i < b.length; i += 32768) s += String.fromCharCode.apply(null, b.subarray(i, i + 32768));
    return btoa(s);
  }
  function gitSha(b) {
    var kopf = new TextEncoder().encode("blob " + b.length + "\0"), alles = new Uint8Array(kopf.length + b.length);
    alles.set(kopf);
    alles.set(b, kopf.length);
    return crypto.subtle.digest("SHA-1", alles).then(function (h) {
      return Array.prototype.map.call(new Uint8Array(h), function (x) { return ("0" + x.toString(16)).slice(-2); }).join("");
    });
  }
  function ablauf(status) {
    if (status === 401) return new Fehler("GitHub kennt diesen Zugangsschlüssel nicht. Er ist falsch eingegeben oder abgelaufen.");
    if (status === 403) return new Fehler("Dem Zugangsschlüssel fehlt die Berechtigung „Contents: Read and write“, oder es gab zu viele Versuche.");
    if (status === 404) return new Fehler("Repository nicht gefunden, oder der Zugangsschlüssel gilt nicht dafür. Schreibweise: name/repository");
    if (status === 409) return new Fehler("Auf GitHub wurde gerade etwas geändert. Bitte versuchen Sie es noch einmal.");
    return new Fehler("GitHub hat das Hochladen abgelehnt (Fehler " + status + "). Bitte versuchen Sie es später noch einmal.");
  }
  function hochladen(repo, schluessel, b) {
    return anfrage(repo, schluessel, "").then(function (r) {
      if (!r.ok) throw ablauf(r.status);
      return anfrage(repo, schluessel, "/contents/" + ORDNER);
    }).then(function (r) {
      if (r.status === 404) return [];
      if (!r.ok) throw ablauf(r.status);
      return r.json();
    }).then(function (liste) {
      var alt = (Array.isArray(liste) ? liste : []).filter(function (x) { return x.path === ZIEL; })[0];
      return gitSha(b).then(function (sha) {
        if (alt && alt.sha === sha) throw new Fehler("Genau diese PDF ist schon hochgeladen. Es wurde nichts geändert.");
        var daten = { message: "Neues Wochenblatt über die Website hochgeladen", content: base64(b) };
        if (alt) daten.sha = alt.sha;
        return anfrage(repo, schluessel, "/contents/" + ZIEL, { method: "PUT", body: JSON.stringify(daten) });
      });
    }).then(function (r) {
      /* 404 beim Schreiben: Repository sichtbar, aber kein Schreibrecht */
      if (!r.ok) throw ablauf(r.status === 404 ? 403 : r.status);
      return r.json();
    }).then(function (j) { return j.commit.sha; });
  }
  function verfolgen(repo, schluessel, commit, n) {
    if (n >= VERSUCHE) return Promise.resolve({ stand: "offen" });
    return warte(PAUSE).then(function () {
      return anfrage(repo, schluessel, "/actions/workflows/wochenblatt.yml/runs?head_sha=" + commit);
    }).then(function (r) {
      return r.ok ? r.json() : null;
    }, function () { return { workflow_runs: [] }; }).then(function (j) {
      if (!j) return { stand: "offen" };
      var lauf = j.workflow_runs[0];
      if (lauf && lauf.status === "completed") return { stand: lauf.conclusion === "success" ? "fertig" : "fehler", link: lauf.html_url };
      return verfolgen(repo, schluessel, commit, n + 1);
    });
  }

  function absenden(e) {
    e.preventDefault();
    var repo = $("repo").value.trim().replace(/^https?:\/\/github\.com\//i, "").replace(/(\.git)?\/*$/, "");
    var schluessel = $("schluessel").value.trim();
    if (!datei) return melde("Bitte wählen Sie zuerst die PDF aus.", "fehler");
    if (!/^[\w.-]+\/[\w.-]+$/.test(repo)) { $("repo").focus(); return melde("Bitte geben Sie das Repository so ein: name/repository", "fehler"); }
    if (!/^[\x21-\x7e]+$/.test(schluessel)) { $("schluessel").focus(); return melde("Bitte geben Sie den Zugangsschlüssel ein.", "fehler"); }
    $("senden").disabled = true;
    melde("Die PDF wird hochgeladen …");
    hochladen(repo, schluessel, datei).then(function (commit) {
      $("schluessel").value = "";
      $("formular").hidden = true;
      melde("Hochgeladen. Bild und Preisliste werden jetzt erzeugt, das dauert etwa ein bis zwei Minuten …");
      return verfolgen(repo, schluessel, commit, 0).then(function (s) {
        if (s.stand === "fertig") melde("Fertig. Das neue Wochenblatt ist in wenigen Minuten auf der Website zu sehen. Bitte prüfen Sie dort noch einmal die Preise.", "gut");
        else if (s.stand === "fehler") melde("Die PDF ist hochgeladen, aber das Umwandeln hat nicht geklappt. Auf der Website steht noch das alte Wochenblatt.", "fehler");
        else melde("Die PDF ist hochgeladen. Ob das Umwandeln geklappt hat, ließ sich nicht abfragen. Bitte sehen Sie in ein paar Minuten auf der Website nach.");
        if (s.stand === "fehler" && /^https:\/\/github\.com\//.test(s.link || "")) {
          var a = neu("a", "Fehlermeldung auf GitHub ansehen");
          a.href = s.link; a.target = "_blank"; a.rel = "noopener noreferrer";
          $("meldung").appendChild(document.createElement("br"));
          $("meldung").appendChild(a);
        }
        $("nochmal").hidden = false;
      });
    }).catch(function (f) {
      melde(f instanceof Fehler ? f.text : "Das hat nicht geklappt. Laden Sie die Seite neu und versuchen Sie es noch einmal.", "fehler");
      $("senden").disabled = false;
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    $("pdf").addEventListener("change", function () { gewaehlt(this.files[0]); });
    $("formular").addEventListener("submit", absenden);
    $("nochmal").addEventListener("click", function () { location.reload(); });
    if ($("pdf").files[0]) gewaehlt($("pdf").files[0]);
  });
})();
