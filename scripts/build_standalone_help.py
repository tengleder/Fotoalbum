"""Generate self-contained offline German and English HTML user guides."""

from __future__ import annotations

import base64
import html
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from fotoalbum import __version__  # noqa: E402

_CSS = """
:root {
  --text-size: 19px;
  --bg: #f4f7fb;
  --card: #ffffff;
  --ink: #1a202c;
  --muted: #4a5568;
  --border: #cbd5e0;
  --accent: #1d5fa7;
  --accent-dark: #1e3a8a;
  --album-bg: #fffaf0;
  --album-border: #b45309;
  --people-bg: #f4fdfb;
  --people-border: #0f766e;
  --slideshow-bg: #faf8ff;
  --slideshow-border: #6d28d9;
  --safe-bg: #f0fff4;
  --safe-border: #2f855a;
  --safe-ink: #22543d;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  font-family: "Segoe UI", Arial, sans-serif;
  font-size: var(--text-size);
  line-height: 1.7;
  color: var(--ink);
  background: var(--bg);
}
.toolbar {
  position: sticky;
  top: 0;
  z-index: 10;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  padding: 12px 20px;
  background: #ffffff;
  border-bottom: 2px solid var(--border);
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.06);
}
.toolbar-title {
  font-weight: 700;
  font-size: 1.05em;
  margin-right: auto;
  color: var(--accent-dark);
}
.btn {
  font-family: inherit;
  font-size: 0.92em;
  font-weight: 700;
  padding: 10px 18px;
  border-radius: 6px;
  border: 2px solid var(--accent-dark);
  background: #ffffff;
  color: var(--accent-dark);
  cursor: pointer;
}
.btn:hover, .btn:focus { background: #ebf8ff; outline: none; }
.btn-primary {
  background: var(--accent);
  color: #ffffff;
  border-color: var(--accent-dark);
}
.btn-primary:hover, .btn-primary:focus { background: #2563eb; }
main { max-width: 980px; margin: 24px auto 48px; padding: 0 20px; }
.card {
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 24px 28px;
  margin-bottom: 24px;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.04);
}
.card-album { border-left: 6px solid var(--album-border); background: var(--album-bg); }
.card-people {
  border-left: 6px solid var(--people-border);
  background: var(--people-bg);
}
.card-slideshow {
  border-left: 6px solid var(--slideshow-border);
  background: var(--slideshow-bg);
}
.card-viewer { border-left: 6px solid var(--accent); }
h1 { margin: 0 0 8px; font-size: 1.85em; color: var(--accent-dark); }
h2 {
  display: flex;
  align-items: center;
  gap: 12px;
  margin: 0 0 14px;
  font-size: 1.35em;
  color: var(--accent-dark);
}
h3 {
  margin: 20px 0 8px;
  font-size: 1.12em;
  color: var(--people-border);
}
.help-table {
  width: 100%;
  border-collapse: collapse;
  margin: 12px 0 16px;
  background: #ffffff;
  font-size: 0.94em;
}
.help-table th,
.help-table td {
  border: 1px solid var(--border);
  padding: 9px 12px;
  text-align: left;
  vertical-align: top;
}
.help-table th {
  background: #e6fffa;
  color: #115e59;
  font-weight: 700;
}
.badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 38px;
  height: 38px;
  flex: 0 0 38px;
  border-radius: 50%;
  background: var(--accent);
  color: #ffffff;
  font-weight: 700;
  font-size: 1em;
}
.badge-album { background: var(--album-border); }
.badge-people { background: var(--people-border); }
.badge-slideshow { background: var(--slideshow-border); }
.safe-box {
  background: var(--safe-bg);
  border-left: 6px solid var(--safe-border);
  color: var(--safe-ink);
  padding: 14px 18px;
  border-radius: 6px;
  margin-top: 16px;
  font-weight: 600;
}
.safe-box ul { margin: 8px 0 0; font-weight: 400; }
.toc { padding-left: 22px; margin: 10px 0 0; }
.toc li { margin: 8px 0; }
.toc a { color: var(--accent-dark); font-weight: 600; text-decoration: none; }
.toc a:hover, .toc a:focus { text-decoration: underline; }
ul, ol { padding-left: 24px; margin: 10px 0; }
li { margin-bottom: 10px; }
figure { margin: 18px 0 6px; text-align: center; }
figure img {
  max-width: 100%;
  height: auto;
  border: 1px solid var(--border);
  border-radius: 6px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
}
figcaption { margin-top: 8px; font-size: 0.88em; color: var(--muted); }
.ui {
  display: inline-block;
  padding: 1px 7px;
  border: 1px solid #cbd5e0;
  border-radius: 4px;
  background: #edf2f7;
  font-weight: 700;
  font-size: 0.92em;
}
footer {
  text-align: center;
  color: var(--muted);
  font-size: 0.88em;
  margin-top: 12px;
}
@media print {
  .toolbar { display: none; }
  body { background: #ffffff; font-size: 13pt; }
  main { max-width: none; margin: 0; padding: 0; }
  .card { box-shadow: none; break-inside: avoid; page-break-inside: avoid; }
  figure { break-inside: avoid; page-break-inside: avoid; }
}
"""

_SCRIPT = """
(function () {
  var size = 19, minSize = 16, maxSize = 26;
  function apply() {
    document.documentElement.style.setProperty("--text-size", size + "px");
  }
  document.getElementById("btn-smaller").addEventListener("click", function () {
    size = Math.max(minSize, size - 2); apply();
  });
  document.getElementById("btn-reset").addEventListener("click", function () {
    size = 19; apply();
  });
  document.getElementById("btn-larger").addEventListener("click", function () {
    size = Math.min(maxSize, size + 2); apply();
  });
  document.getElementById("btn-print").addEventListener("click", function () {
    window.print();
  });
})();
"""


def _embed_png(images_dir: Path, filename: str) -> str:
    """Return a Base64 PNG data URI for ``images_dir / filename``."""
    data = (images_dir / filename).read_bytes()
    return f"data:image/png;base64,{base64.b64encode(data).decode('ascii')}"


def _wrap_page(
    *,
    lang: str,
    title: str,
    toolbar_aria: str,
    toolbar_title: str,
    btn_smaller: str,
    btn_reset: str,
    btn_larger: str,
    btn_print: str,
    body_html: str,
    footer_text: str,
) -> str:
    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>{_CSS}</style>
</head>
<body>
<div class="toolbar" role="region" aria-label="{toolbar_aria}">
  <span class="toolbar-title">{toolbar_title}</span>
  <button type="button" class="btn" id="btn-smaller">{btn_smaller}</button>
  <button type="button" class="btn" id="btn-reset">{btn_reset}</button>
  <button type="button" class="btn" id="btn-larger">{btn_larger}</button>
  <button type="button" class="btn btn-primary" id="btn-print">{btn_print}</button>
</div>
<main>
{body_html}
  <footer>{footer_text}</footer>
</main>
<script>{_SCRIPT}</script>
</body>
</html>
"""


def _build_german_html(images_dir: Path, safe_ver: str) -> str:
    img_main = _embed_png(images_dir, "gui-main-de.png")
    img_viewer = _embed_png(images_dir, "gui-viewer-de.png")
    img_albums = _embed_png(images_dir, "gui-albums-de.png")
    img_people = _embed_png(images_dir, "gui-people-de.png")
    img_slideshow = _embed_png(images_dir, "gui-slideshow-de.png")
    img_fullscreen = _embed_png(images_dir, "gui-fullscreen-de.png")
    img_settings = _embed_png(images_dir, "gui-settings-de.png")

    body = f"""  <section class="card">
    <h1>Willkommen bei Fotoalbum</h1>
    <p>Dieses Programm hilft Ihnen, Ihre Fotos in Ruhe anzuschauen und schöne
       Fotoalben zu erstellen – ganz ohne Computer-Fachwissen. Jeder Reiter oben
       hat eine eigene Farbe:</p>
    <ul>
      <li><strong>Blau – „Bildbetrachter“:</strong> Fotos und Alben in Ruhe
          ansehen.</li>
      <li><strong>Gelb/Orange – „Alben“:</strong> Fotoalben anlegen und
          zusammenstellen.</li>
      <li><strong>Türkis – „Personen“:</strong> Fotos mit Gesichtern lokal
          finden und mit Reglern filtern.</li>
      <li><strong>Lila – „Diashow“:</strong> Alben mit sanfter Überblendung
          abspielen (Musik-Auswahl vorbereitet).</li>
      <li><strong>Grau – „Einstellungen“:</strong> Ordner, Schriftgröße,
          Sprache und Sicherheit.</li>
    </ul>
    <div class="safe-box">
      100 % privat – Ihre Fotos bleiben bei Ihnen:
      <ul>
        <li><strong>Keine Registrierung, kein Konto:</strong> Einfach starten
            und loslegen – ohne Anmeldung oder Passwort.</li>
        <li><strong>Keine Cloud, komplett offline:</strong> Alle Bilder, Alben
            und Einstellungen bleiben ausschließlich auf Ihrem Computer.</li>
        <li><strong>Volle Kontrolle über Ihre Daten:</strong> Originalfotos
            werden standardmäßig nur gelesen; vollständige Sicherungen
            (<code>.tar</code>) sind jederzeit möglich.</li>
        <li><strong>Kostenlos &amp; Open Source:</strong> Keine Werbung, kein
            Abo, keine versteckten Kosten (GNU GPL v3.0).</li>
      </ul>
    </div>
    <p><strong>Inhalt dieser Anleitung:</strong></p>
    <ol class="toc">
      <li><a href="#kapitel-1">Bilder-Ordner auswählen und Bilder laden</a></li>
      <li><a href="#kapitel-2">
        Reiter „Bildbetrachter“ (blau): Fotos &amp; Alben ansehen
      </a></li>
      <li><a href="#kapitel-3">Ein Foto ganz groß ansehen</a></li>
      <li><a href="#kapitel-4">
        Reiter „Alben“ (gelb/orange): Eigene Alben erstellen &amp; exportieren
      </a></li>
      <li><a href="#kapitel-5">
        Reiter „Personen“ (türkis): Fotos mit Gesichtern finden
      </a></li>
      <li><a href="#kapitel-6">
        Reiter „Diashow“ (lila): Alben mit sanfter Überblendung ansehen
      </a></li>
      <li><a href="#kapitel-7">
        Datenbank, Schriftgröße, Datensicherung &amp; Gefahrenbereich
      </a></li>
      <li><a href="#kapitel-8">Keine Angst – häufige Fragen</a></li>
    </ol>
  </section>

  <section class="card" id="kapitel-1">
    <h2><span class="badge">1</span>Bilder-Ordner auswählen und Bilder laden</h2>
    <p>Klicken Sie oben auf den grauen Reiter
       <span class="ui">Einstellungen</span>.</p>
    <ul>
      <li>Beim ersten Start trägt Fotoalbum Ihren normalen Windows-Ordner
          <span class="ui">Bilder</span> automatisch ein. Über den Knopf
          <span class="ui">Windows-Ordner „Bilder“</span> können Sie ihn
          jederzeit wieder hinzufügen.</li>
      <li>Mit <span class="ui">Ordner hinzufügen...</span> wählen Sie weitere
          Ordner (z.&nbsp;B. eine externe Festplatte).</li>
      <li>Klicken Sie anschließend auf <span class="ui">Bilder laden</span>. Ein
          Fortschrittsbalken zeigt Ihnen den aktuellen Stand. Bilder, die in
          <strong>OneDrive nur in der Wolke</strong> liegen, werden automatisch
          übersprungen (kein ungefragtes Herunterladen). Mit
          <span class="ui">Abbrechen</span> oder <span class="ui">Beenden</span>
          stoppen Sie das Laden jederzeit sicher. Entfernen Sie alle
          Bilder-Ordner und aktualisieren die Datenbank, fragt Fotoalbum vor dem
          Leeren des Inhaltsverzeichnisses noch einmal nach. Albuminhalte,
          Notizen und Drehungen gehen dabei verloren – Ihre Originalfotos bleiben
          immer erhalten.</li>
      <li>Mit dem Haken bei <span class="ui">Auch Unterordner durchsuchen</span>
          werden auch alle Ordner innerhalb Ihrer Bilder-Ordner berücksichtigt
          (empfohlen).</li>
      <li>Entfernen Sie einen Ordner und klicken auf
          <span class="ui">Bilder laden</span>, verschwinden seine Bilder aus
          Fotoalbum, auch aus Alben und Favoriten, samt Notizen. Die Fotos selbst
          bleiben auf der Festplatte.</li>
      <li><strong>Wichtig:</strong> Wenn Sie Fotos in Windows umbenennen oder
          verschieben, behandelt Fotoalbum sie wie neue Bilder. Notizen,
          Drehungen, Favoriten und Albenzuordnungen dieser Bilder gehen
          verloren.</li>
    </ul>
    <figure>
      <img src="{img_settings}" alt="Reiter Einstellungen in Fotoalbum">
      <figcaption>
        Der graue Reiter „Einstellungen“ mit Bilder-Ordnern, Speicherort der
        Datenbank, Sprache, Schriftgröße und Löschen-Option.
      </figcaption>
    </figure>
  </section>

  <section class="card card-viewer" id="kapitel-2">
    <h2><span class="badge">2</span>
      Reiter „Bildbetrachter“ (blau): Fotos &amp; Alben ansehen
    </h2>
    <p>Im blauen Reiter <span class="ui">Bildbetrachter</span> stehen die
       <strong>neuesten Fotos immer ganz oben</strong>.</p>
    <ul>
      <li><strong>Ansicht umschalten:</strong> Oben im blauen Balken wählen Sie
          <span class="ui">Alle Bilder</span> oder ein einzelnes Album. Mit
          <span class="ui">Alle Bilder anzeigen</span> springen Sie sofort
          zurück zu allen Fotos – mit <span class="ui">♥ Favoriten</span>
          öffnen Sie direkt Ihr automatisches Album
          <strong>Meine Favoriten</strong>.</li>
      <li><strong>Bildgröße ändern:</strong> Mit <span class="ui">Kleiner</span>,
          <span class="ui">Größer</span> oder dem Schieberegler machen Sie die
          Fotos sehr groß oder kleiner – nichts wird abgeschnitten.</li>
      <li><strong>Zeitleiste &amp; rote Linie:</strong> Rechts zeigt die
          <strong>dicke rote Linie</strong> mit dem Datum genau, wo Sie sind.
          Klicken oder ziehen Sie dort für schnelle Sprünge.</li>
      <li><strong>Zeitraum eingrenzen:</strong> Setzen Sie den Haken bei
          <span class="ui">Zeitraum eingrenzen</span> und wählen Sie
          <span class="ui">Von:</span> und <span class="ui">Bis:</span>.</li>
    </ul>
    <figure>
      <img src="{img_main}" alt="Reiter Bildbetrachter mit Übersicht und roter Linie">
      <figcaption>
        Der blaue Reiter „Bildbetrachter“ mit „Alle Bilder anzeigen“,
        Zeitraum-Filter, Übersicht und roter Datums-Linie.
      </figcaption>
    </figure>
  </section>

  <section class="card card-viewer" id="kapitel-3">
    <h2><span class="badge">3</span>Ein Foto ganz groß ansehen</h2>
    <ul>
      <li>Klicken Sie einfach einmal auf ein Bild (oder auf
          <span class="ui">Vollbild</span>), um es groß und scharf zu sehen. Im
          Reiter <span class="ui">Alben</span> öffnen Sie ein Bild mit einem
          <strong>Doppelklick</strong>.</li>
      <li>Mit <span class="ui">← Vorheriges</span> und
          <span class="ui">Nächstes →</span> (oder den Pfeiltasten rechts/links
          auf der Tastatur) blättern Sie bequem weiter.</li>
      <li><strong>Bild drehen (90°):</strong> Liegt ein Foto quer oder steht es
          auf dem Kopf? Klicken Sie auf <span class="ui">90° drehen</span> (oder
          drücken Sie <span class="ui">R</span>; <span class="ui">Umschalt + R</span>
          dreht nach links). Die Drehung gilt sofort in allen Ansichten und in
          der Diashow – <strong>Ihre Originaldatei bleibt völlig
          unverändert</strong>.</li>
      <li><strong>Info &amp; Notiz:</strong> Mit
          <span class="ui">Info &amp; Notiz</span> (Taste
          <span class="ui">I</span>) sehen Sie Ordner, Datum, Größe und Alben
          eines Bildes und können eine eigene Notiz dazu schreiben. Sie wird beim
          Weiterblättern automatisch gespeichert und ist auch in einer
          Datensicherung enthalten.</li>
      <li><strong>Favoriten (♥):</strong> Mit
          <span class="ui">♡ Favorit</span> / <span class="ui">♥ Favorit</span>
          (oder der Taste <span class="ui">F</span>) markieren Sie
          Lieblingsbilder mit einem roten Herz. Fotoalbum legt automatisch das
          Album <strong>Meine Favoriten</strong> an (nutzbar in Bildbetrachter,
          Alben, Export und Personen).</li>
      <li>Mit <span class="ui">← Zurück zur Übersicht</span> (oder der Taste
          <span class="ui">Esc</span> ganz oben links auf der Tastatur) kehren
          Sie sofort zurück.</li>
    </ul>
    <figure>
      <img src="{img_viewer}" alt="Einzelansicht mit Originalbild">
      <figcaption>
        Die Großansicht zeigt das scharfe Originalbild mit einfachem Zurück-Knopf.
      </figcaption>
    </figure>
  </section>

  <section class="card card-album" id="kapitel-4">
    <h2><span class="badge badge-album">4</span>
      Reiter „Alben“ (gelb/orange): Eigene Alben erstellen &amp; exportieren
    </h2>
    <p>Ein Album funktioniert wie ein <strong>Lesezeichen</strong>: Kein Foto
       wird doppelt gespeichert, kopiert oder verändert.</p>
    <ul>
      <li><strong>Neues Album:</strong> Klicken Sie links auf
          <span class="ui">+ Neues Album...</span> und geben Sie einen Namen ein.</li>
      <li><strong>Alben aus Unterordnern:</strong> Mit
          <span class="ui">Alben aus Unterordnern</span> sehen Sie zuerst eine Liste
          und wählen aus, was angelegt wird. Ordner mit einem Namen werden zu eigenen
          Alben, Datumsordner immer zu einem <strong>Album pro Monat</strong> (zum
          Beispiel 2014-05), auch bei nur einem Foto. Mit
          <span class="ui">Alben anlegen</span> geht es los.</li>
      <li><strong>Alben aufräumen:</strong>
          <span class="ui">Alben aufräumen...</span> löscht nach Ihrer Bestätigung
          unveränderte Ordner-Alben, die nicht mehr nötig sind. Die angehakten Alben
          stehen oben; ein Klick auf die Zeile entfernt den Haken. Ihre Fotos, Notizen
          und Favoriten bleiben erhalten; vorher wird die Datenbank gesichert.</li>
      <li><strong>Album finden:</strong> Die Alben sind alphabetisch sortiert. Tippen
          Sie bei <span class="ui">Album suchen...</span> einen Teil des Namens
          ein.</li>
      <li><strong>Bilder hinzufügen oder ändern:</strong> Klicken Sie rechts auf
          <span class="ui">+ Bilder hinzufügen...</span>. Im großen Fenster
          markieren Sie Bilder per Klick (<strong>grüner Haken</strong>).
          Bilder mit braunem Rahmen und <strong>Im Album</strong> sind schon
          enthalten; ein Klick darauf ändert den Hinweis in
          <strong>Wird entfernt</strong>.
          Unten links verwirft <span class="ui">Abbrechen</span> alle Änderungen;
          unten rechts speichert <span class="ui">Übernehmen</span> Ihre Auswahl.</li>
      <li><strong>Bilder entfernen:</strong> Markieren Sie Bilder per Klick
          (<strong>rotes Kreuz</strong>) und drücken Sie
          <span class="ui">Aus Album entfernen</span> oder die Taste
          <span class="ui">Entf (Entfernen)</span>. Mit
          <span class="ui">Rückgängig</span> holen Sie das letzte Entfernen
          sofort zurück.</li>
      <li><strong>Album exportieren:</strong> Mit
          <span class="ui">Album exportieren...</span> wählen Sie einen
          Zielordner (als Ordnername wird automatisch der Albumname
          vorgeschlagen). Fotoalbum kopiert alle Bilder des Albums in diesen
          Ordner; Ihre Originalfotos bleiben unverändert. Anschließend können
          Sie mit <span class="ui">Ordner öffnen</span> direkt hineinschauen.</li>
      <li><strong>Umbenennen / Löschen:</strong> Links können Sie Alben
          <span class="ui">Umbenennen...</span> oder mit
          <span class="ui">Album löschen</span> entfernen. Ihre echten Fotos
          bleiben immer erhalten.</li>
    </ul>
    <figure>
      <img src="{img_albums}" alt="Reiter Alben mit ausgewähltem Fotoalbum">
      <figcaption>
        Der gelb/orange Reiter „Alben“ mit Albumliste links, „Alben aus
        Unterordnern“ und Bildverwaltung rechts.
      </figcaption>
    </figure>
  </section>

  <section class="card card-people" id="kapitel-5">
    <h2><span class="badge badge-people">5</span>
      Reiter „Personen“ (türkis): Fotos mit Gesichtern finden
    </h2>
    <p>Im türkisen Reiter <span class="ui">Personen</span> sucht Fotoalbum
       komplett lokal auf Ihrem Computer nach Fotos mit Gesichtern –
       <strong>ohne Namens-Erkennung und ohne biometrische
       Gesichtsabdrücke</strong>. Gespeichert werden nur Anzahl, relative Größe
       und Erkennungs-Sicherheit der gefundenen Gesichter.</p>

    <h3>Schritt 1: Fotos prüfen („Personen suchen“)</h3>
    <p>Klicken Sie oben rechts auf <span class="ui">Personen suchen</span>. Ein
       Fortschrittsbalken zeigt den Stand; mit
       <span class="ui">Abbrechen</span> stoppen Sie jederzeit sicher.</p>
    <p><strong>Wichtig:</strong> Dieser Knopf prüft immer nur
       <strong>neue, geänderte oder noch nicht geprüfte</strong> Fotos. Sobald
       alle Bilder geprüft sind, startet kein neuer Suchlauf – unten erscheint
       der Hinweis <em>„Alle Bilder sind bereits auf Gesichter geprüft.“</em>
       Wenn Sie nur die Regler verschieben, müssen Sie
       <span class="ui">Personen suchen</span> <strong>nicht</strong> noch
       einmal drücken.</p>

    <h3>Schritt 2: Die Filter-Einstellungen genau erklärt (wirken sofort)</h3>
    <p>Oben sehen Sie <span class="ui">Gefunden: X Bilder (Y von Z geprüft)</span>.
       Sobald Sie einen Regler bewegen oder die Genauigkeit umschalten,
       aktualisiert sich die Auswahl <strong>sofort</strong>. Die
       Standardeinstellung ist <strong>Alle Bilder</strong>,
       <strong>5&nbsp;%</strong>, <strong>Alle</strong> und
       <strong>Normal</strong>.</p>
    <table class="help-table">
      <thead>
        <tr>
          <th>Einstellung</th>
          <th>Nach links / lockerer</th>
          <th>Nach rechts / strenger</th>
          <th>Standard</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><strong>Album</strong></td>
          <td>— (Auswahlliste)</td>
          <td>Bestehendes Album oder <em>Alle Bilder</em></td>
          <td><strong>Alle Bilder</strong></td>
        </tr>
        <tr>
          <td><strong>Mindest-Gesichtsgröße</strong></td>
          <td><strong>Mehr Bilder</strong> – auch kleine Gesichter
              weiter weg (ab 2&nbsp;%)</td>
          <td><strong>Weniger Bilder</strong> – nur große Nahaufnahmen
              (bis 30&nbsp;%)</td>
          <td><strong>5&nbsp;%</strong></td>
        </tr>
        <tr>
          <td><strong>Max. Gesichter</strong></td>
          <td><strong>Weniger Bilder</strong> – Einzelporträts
              (<em>bis&nbsp;1</em>) oder kleine Gruppen</td>
          <td><strong>Mehr Bilder</strong> – bis&nbsp;10 Gesichter oder
              <em>Alle</em> (ohne Limit)</td>
          <td><strong>Alle</strong></td>
        </tr>
        <tr>
          <td><strong>Genauigkeit</strong></td>
          <td><strong>Locker</strong> – mehr Bilder (auch seitliche Gesichter)</td>
          <td><strong>Streng</strong> – weniger Bilder (nur sehr deutliche
              Gesichter)</td>
          <td><strong>Normal</strong></td>
        </tr>
      </tbody>
    </table>
    <ul>
      <li><strong>Album (Auswahlliste – Standard: Alle Bilder):</strong>
          Grenzt die angezeigten Gesichter auf ein bestehendes Album ein. Mit
          <span class="ui">Alle Bilder anzeigen</span> springen Sie sofort
          zur gesamten Fotosammlung zurück.</li>
      <li><strong>Mindest-Gesichtsgröße (2&nbsp;% bis 30&nbsp;%):</strong>
          Legt fest, wie breit ein Gesicht mindestens sein muss – gemessen in
          Prozent der <strong>gesamten Bildbreite</strong>. Zum Vorstellen bei
          einem 10&nbsp;cm breiten Foto: <strong>5&nbsp;%</strong> entspricht
          einem ca. 0,5&nbsp;cm breiten Gesicht, <strong>30&nbsp;%</strong>
          einem ca. 3&nbsp;cm breiten Gesicht (fast ein Drittel der
          Bildbreite!).
          <ul>
            <li><strong>Nach links ziehen</strong> zeigt <strong>mehr</strong>
                Fotos, weil auch kleinere Gesichter aus größerer Entfernung
                mitgezählt werden.</li>
            <li><strong>Nach rechts ziehen</strong> zeigt
                <strong>deutlich weniger</strong> Fotos – nur noch echte
                Nahaufnahmen/Porträts.</li>
            <li>Gesichter, die kleiner als dieser Wert sind, werden auch bei
                <span class="ui">Max. Gesichter</span> nicht mitgezählt.</li>
          </ul>
      </li>
      <li><strong>Max. Gesichter (bis&nbsp;1 … bis&nbsp;10 oder Alle):</strong>
          Begrenzt die <strong>höchste Anzahl erkannter Gesichter pro
          Foto</strong>, um große Menschenmengen auszublenden.
          <ul>
            <li><strong>Nach links ziehen</strong> engt die Auswahl ein:
                <em>bis&nbsp;1</em> zeigt nur Einzelporträts,
                <em>bis&nbsp;2</em> zeigt Einzelpersonen und Paare,
                <em>bis&nbsp;3–4</em> zeigt auch kleine Familiengruppen.</li>
            <li><strong>Nach rechts ziehen</strong> erlaubt größere Gruppen bis
                hin zu <em>Alle</em> (keine Obergrenze).</li>
          </ul>
      </li>
      <li><strong>Genauigkeit (Locker / Normal / Streng):</strong>
          Bestimmt, wie sicher sich Fotoalbum sein muss, dass etwas wirklich ein
          Gesicht ist.
          <ul>
            <li><strong>Locker:</strong> Findet besonders viele Fotos, auch
                bei seitlichen oder leicht unscharfen Gesichtern. Selten können
                aber auch Gesichter auf Plakaten, Statuen oder Bildschirmen
                auftauchen.</li>
            <li><strong>Normal:</strong> Empfohlene Standardeinstellung für die
                meisten Fotosammlungen.</li>
            <li><strong>Streng:</strong> Zeigt nur sehr deutlich und eindeutig
                erkennbare Gesichter – ideal, wenn Sie möglichst wenige
                Fehltreffer möchten.</li>
          </ul>
      </li>
      <li><strong>Wichtiger Unterschied zu „Bildgröße“ darunter:</strong>
          Der Regler <span class="ui">Bildgröße</span>
          (<span class="ui">Kleiner</span> / <span class="ui">Größer</span> /
          <span class="ui">Vollbild</span>) direkt unter dem türkisen Kasten
          verändert <strong>nur die Anzeigegröße auf dem Bildschirm</strong> –
          er hat keinen Einfluss auf die Gesichtersuche.</li>
    </ul>

    <h3>Welche Einstellung wofür?</h3>
    <table class="help-table">
      <thead>
        <tr>
          <th>Was möchten Sie sehen?</th>
          <th>Mindest-Gesichtsgröße</th>
          <th>Max. Gesichter</th>
          <th>Genauigkeit</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td>Alle Fotos mit Menschen</td>
          <td><strong>2&nbsp;% – 4&nbsp;%</strong></td>
          <td><strong>Alle</strong></td>
          <td><strong>Locker</strong></td>
        </tr>
        <tr>
          <td>Normale Familien- &amp; Urlaubsfotos</td>
          <td><strong>5&nbsp;%</strong></td>
          <td><strong>Alle</strong></td>
          <td><strong>Normal</strong></td>
        </tr>
        <tr>
          <td>Nur Einzelporträts &amp; Paare</td>
          <td><strong>8&nbsp;% – 12&nbsp;%</strong></td>
          <td><strong>bis&nbsp;2</strong></td>
          <td><strong>Normal</strong> oder <strong>Streng</strong></td>
        </tr>
        <tr>
          <td>Nur sehr nahe Großaufnahmen</td>
          <td><strong>15&nbsp;% – 25&nbsp;%</strong></td>
          <td><strong>bis&nbsp;3</strong></td>
          <td><strong>Streng</strong></td>
        </tr>
      </tbody>
    </table>

    <h3>Schritt 3: Auswahl als Album speichern („Als Album speichern...“)</h3>
    <p>Mit <span class="ui">Als Album speichern...</span> übernehmen Sie die
       gerade sichtbare Auswahl in ein normales Lesezeichen-Album (Standardname
       <span class="ui">Personen</span>). Falls dieses Album schon existiert,
       können Sie die Bilder <span class="ui">Hinzufügen</span> oder den Inhalt
       <span class="ui">Ersetzen</span>. Ihre Originalfotos bleiben völlig
       unverändert.</p>
    <figure>
      <img src="{img_people}" alt="Reiter Personen mit Schiebereglern">
      <figcaption>
        Der türkise Reiter „Personen“ mit lokalen Schiebereglern, kurzem
        Hinweis und direkter Vorschau.
      </figcaption>
    </figure>
  </section>

  <section class="card card-slideshow" id="kapitel-6">
    <h2><span class="badge badge-slideshow">6</span>
      Reiter „Diashow“ (lila): Alben mit sanfter Überblendung ansehen
    </h2>
    <p>Im lila Reiter <span class="ui">Diashow</span> laufen Ihre Fotoalben
       wie in einem digitalen Bilderrahmen mit sanfter Überblendung ab.</p>
    <ul>
      <li><strong>Album wählen:</strong> Oben links wählen Sie jedes beliebige
          Album (z.&nbsp;B. <strong>Meine Favoriten</strong>).</li>
      <li><strong>Steuerung:</strong> Nutzen Sie
          <span class="ui">← Zurück</span>,
          <span class="ui">► Abspielen / Pause</span> und
          <span class="ui">Weiter →</span> (oder
          <span class="ui">Leertaste</span> und
          <span class="ui">← / →</span>). Beim Verlassen des Reiters pausiert
          die Diashow automatisch.</li>
      <li><strong>Tempo:</strong> Wählen Sie
          <strong>Langsam (8&nbsp;Sek.)</strong>,
          <strong>Normal (5&nbsp;Sek.)</strong> oder
          <strong>Schnell (3&nbsp;Sek.)</strong>.</li>
      <li><strong>Dynamisch:</strong> Mit dem Haken bei
          <span class="ui">Dynamisch</span> zoomen und bewegen sich die Bilder ganz
          langsam.</li>
      <li><strong>Datum:</strong> Mit dem Haken bei
          <span class="ui">Datum anzeigen</span> steht unten links das
          Aufnahmedatum, sofern es bekannt ist.</li>
      <li><strong>Vollbild:</strong> <span class="ui">Vollbild</span> (oder
          <span class="ui">F11</span>) zeigt nur das Bild auf dem ganzen Bildschirm
          und startet die Diashow. Zurück geht es mit
          <span class="ui">Esc</span> oder einem Doppelklick.</li>
      <li><strong>Musik vorbereiten:</strong> Über
          <span class="ui">Musik hinzufügen...</span> können Sie Musikdateien
          (<code>.mp3</code>, <code>.wav</code>, <code>.ogg</code>,
          <code>.flac</code>, <code>.m4a</code>, <code>.aac</code>) vormerken.
          Die eigentliche Audio-Wiedergabe ist vorbereitet und folgt später.</li>
    </ul>
    <figure>
      <img src="{img_slideshow}" alt="Reiter Diashow mit Abspielknöpfen">
      <figcaption>
        Der lila Reiter „Diashow“ mit sanfter Überblendung, großen
        Steuerknöpfen und vorbereiteter Musik-Auswahl.
      </figcaption>
    </figure>
    <figure>
      <img src="{img_fullscreen}" alt="Diashow im Vollbild mit Aufnahmedatum">
      <figcaption>
        Die Diashow im Vollbild, unten links das Aufnahmedatum. Alle Fotos und
        Personen in dieser Anleitung sind mit KI erstellt und frei erfunden.
      </figcaption>
    </figure>
  </section>

  <section class="card" id="kapitel-7">
    <h2><span class="badge">7</span>
      Datenbank, Schriftgröße, Datensicherung &amp; Gefahrenbereich
    </h2>
    <ul>
      <li><strong>Speicherort der Datenbank:</strong> Hier merkt sich Fotoalbum
          sein digitales Inhaltsverzeichnis und die Vorschaubilder. Ihre Fotos
          bleiben unberührt. Bei jedem Programmstart legt Fotoalbum automatisch
          eine Sicherheitskopie Ihrer Bilderliste, Alben und
          Notizen (ohne die Fotos selbst) im Unterordner
          <span class="ui">backups</span> an (die letzten 10 Kopien werden
          aufgehoben).</li>
      <li><strong>Sprache &amp; Schriftgröße:</strong> Wählen Sie
          <strong>Deutsch</strong> oder <strong>English</strong> sowie eine
          angenehme Schriftgröße (bis <strong>16</strong>).</li>
      <li><strong>Bilder löschen (Sicherheit):</strong> Diese Einstellung ist
          <strong>absichtlich ausgeschaltet</strong>. Erst wenn Sie hier einen
          Haken setzen, erscheinen im <span class="ui">Bildbetrachter</span>
          rote Lösch-Knöpfe:
          <span class="ui">Bilder zum Löschen markieren</span>,
          <span class="ui">Ausgewählte löschen</span> und
          <span class="ui">Abbrechen</span> (hebt alle roten Kreuze sofort
          wieder auf). Erst nach ausdrücklicher Bestätigung mit
          <strong>Ja</strong> werden Fotos dauerhaft gelöscht.</li>
      <li><strong>Vollständige Datensicherung (.tar):</strong> Mit
          <span class="ui">Sicherung erstellen...</span> sichern Sie alle Bilder,
          den Bild-Index, alle Alben, Notizen und Drehungen (ohne
          Vorschaubild-Cache) automatisch
          in handliche <strong>3,5-GB-Teile</strong>. Mit
          <span class="ui">Sicherung wiederherstellen...</span> holen Sie Fotos
          und Alben in einen neuen Ordner wieder zurück. <strong>Wichtig:</strong>
          Ihre jetzigen Alben und Notizen werden dabei durch die Sicherung
          ersetzt.</li>
      <li><strong>Gefahrenbereich (Zurücksetzen):</strong> Ganz unten im rot
          umrandeten <span class="ui">Gefahrenbereich</span> leert der Knopf
          <span class="ui">Datenbanken &amp; Cache zurücksetzen...</span> alle
          Datenbanken (auch Alben, Notizen und Drehungen) und den Bild-Cache nach
          <strong>zweifacher Bestätigung</strong>. Automatische Sicherheitskopien
          im Unterordner <strong>backups</strong> bleiben bestehen.
          Es gibt <strong>kein Rückgängig</strong>; Ihre
          Originalfotos auf der Festplatte bleiben unverändert.</li>
    </ul>
  </section>

  <section class="card" id="kapitel-8">
    <h2><span class="badge">8</span>Keine Angst – häufige Fragen</h2>
    <ul>
      <li><strong>„Ich habe mich verklickt – ist ein Foto jetzt weg?“</strong>
          Nein! Solange das Löschen ausgeschaltet ist, kann Fotoalbum kein Bild
          löschen. Und selbst danach fragt das Programm immer ausdrücklich nach
          (<strong>Nein</strong> ist vorausgewählt).</li>
      <li><strong>„Wenn ich ein Album lösche, sind dann meine Fotos weg?“</strong>
          Nein! Es wird nur die Lesezeichen-Liste gelöscht; alle Originalfotos
          bleiben an ihrem Platz.</li>
      <li><strong>„Wie sichere ich alle meine Fotos und Alben?“</strong>
          Nutzen Sie in den <span class="ui">Einstellungen</span> den Knopf
          <span class="ui">Sicherung erstellen...</span> (automatisch in
          <strong>3,5-GB-Teilen</strong> ohne Vorschaubild-Cache). Mit
          <span class="ui">Sicherung wiederherstellen...</span> holen Sie Fotos
          und Alben in einen neuen Ordner zurück.</li>
      <li><strong>„Wenn ich im Gefahrenbereich zurücksetze, sind dann meine
          Fotos weg?“</strong>
          Nein! Nach zweifacher Bestätigung werden nur die Datenbanken (mit
          Alben, Notizen und Drehungen) und der Vorschaubild-Cache
          geleert (kein Rückgängig). Ihre Originalfotos auf
          der Festplatte bleiben unverändert.</li>
      <li><strong>„Geänderte Ordner oder Bilder?“</strong>
          Fotoalbum erkennt Änderungen automatisch und fragt, ob das
          Inhaltsverzeichnis aktualisiert werden soll. Falls Sie ablehnen,
          erscheint oben ein deutlicher gelber Hinweis. Werden
          <strong>nicht mehr gefundene Bilder</strong> gemeldet, wählen Sie zuerst
          <span class="ui">Nicht aktualisieren</span> und prüfen Sie, ob Fotos
          verschoben wurden: Beim Aktualisieren gehen deren Notizen, Favoriten und
          Albenzuordnungen verloren.</li>
      <li><strong>„Welche Bildformate werden angezeigt?“</strong>
          JPG, PNG, TIFF, WebP und HEIC (häufig bei iPhones). Rohdateien von
          Kameras erscheinen in der Übersicht, können aber derzeit nicht angezeigt
          werden.</li>
      <li><strong>„Welches Datum wird verwendet?“</strong>
          Zuerst das Aufnahmedatum, das die Kamera im Foto gespeichert hat, dann
          andere Datumsangaben im Bild, dann ein Datum im Dateinamen (zum Beispiel
          bei WhatsApp) und erst zuletzt das Datum der Datei. Woher es stammt, zeigt
          <span class="ui">Info &amp; Notiz</span>.</li>
      <li><strong>„Warum meldet Version 2.14 einmalig geänderte
          Bilddateien?“</strong>
          Bei iPhone-Fotos und Fotos, für die nur das Datum der Datei bekannt war,
          wird das Aufnahmedatum noch einmal gesucht. Klicken Sie auf
          <span class="ui">Jetzt aktualisieren</span>. Alben und Notizen bleiben
          erhalten.</li>
      <li><strong>„Zurücksetzen oder Wiederherstellen hat nicht geklappt?“</strong>
          Ihre bisherige Datenbank bleibt unverändert. Meist benutzt ein anderes
          Programm die Dateien. Schließen Sie es und versuchen Sie es noch
          einmal.</li>
      <li><strong>„Speichert Fotoalbum biometrische Gesichtsdaten?“</strong>
          Nein! Im Reiter <span class="ui">Personen</span> werden nur Anzahl,
          Größe und Sicherheit der gefundenen Gesichter lokal gespeichert –
          keine Namen, Bildausschnitte oder Gesichtsabdrücke.</li>
      <li><strong>Statuszeile, Über, Hilfe &amp; Beenden:</strong> Unten zeigt
          die Statuszeile in klarem Deutsch, was gerade passiert. Oben rechts
          finden Sie <span class="ui">Über</span>, <span class="ui">Hilfe</span>
          und <span class="ui">Beenden</span>.</li>
    </ul>
  </section>"""

    return _wrap_page(
        lang="de",
        title=f"Fotoalbum Hilfe (Version {safe_ver})",
        toolbar_aria="Lesehilfe",
        toolbar_title=f"Fotoalbum – Benutzerhilfe (Version {safe_ver})",
        btn_smaller="Kleiner (A−)",
        btn_reset="Normal",
        btn_larger="Größer (A+)",
        btn_print="Drucken",
        body_html=body,
        footer_text=(
            f"Fotoalbum Benutzerhilfe · Version {safe_ver} · "
            "Funktioniert vollständig ohne Internetverbindung."
        ),
    )


def _build_english_html(images_dir: Path, safe_ver: str) -> str:
    img_main = _embed_png(images_dir, "gui-main-en.png")
    img_viewer = _embed_png(images_dir, "gui-viewer-en.png")
    img_albums = _embed_png(images_dir, "gui-albums-en.png")
    img_people = _embed_png(images_dir, "gui-people-en.png")
    img_slideshow = _embed_png(images_dir, "gui-slideshow-en.png")
    img_fullscreen = _embed_png(images_dir, "gui-fullscreen-en.png")
    img_settings = _embed_png(images_dir, "gui-settings-en.png")

    body = f"""  <section class="card">
    <h1>Welcome to Fotoalbum</h1>
    <p>This program helps you browse your photos at a relaxed pace and organize
       beautiful photo albums — with no technical knowledge required. Each tab
       at the top has its own calm color:</p>
    <ul>
      <li><strong>Blue — “Viewer”:</strong> Browse photos and albums calmly.</li>
      <li><strong>Warm amber — “Albums”:</strong> Create and organize photo
          albums.</li>
      <li><strong>Teal — “People”:</strong> Find photos with faces locally and
          filter them live with sliders.</li>
      <li><strong>Purple — “Slideshow”:</strong> Play albums with smooth
          crossfade transitions (music queue prepared).</li>
      <li><strong>Slate — “Settings”:</strong> Folders, text size, language,
          and safety options.</li>
    </ul>
    <div class="safe-box">
      100% private — your photos stay yours:
      <ul>
        <li><strong>No registration, no account:</strong> Launch and use
            immediately — no sign-up, login, or subscription required.</li>
        <li><strong>No cloud, fully offline:</strong> All photos, catalogs,
            albums, and thumbnails stay strictly on your own computer.</li>
        <li><strong>Full data control:</strong> Original folders are read-only
            by default; full backups (<code>.tar</code>) are available anytime.</li>
        <li><strong>Free &amp; open source:</strong> No ads, no telemetry, no
            vendor lock-in (GNU GPL v3.0).</li>
      </ul>
    </div>
    <p><strong>Contents:</strong></p>
    <ol class="toc">
      <li><a href="#chapter-1">Choose picture folders and load photos</a></li>
      <li><a href="#chapter-2">
        “Viewer” tab (blue): Browse photos &amp; albums
      </a></li>
      <li><a href="#chapter-3">View a photo full-size</a></li>
      <li><a href="#chapter-4">
        “Albums” tab (warm amber): Create &amp; export albums
      </a></li>
      <li><a href="#chapter-5">
        “People” tab (teal): Find photos with faces locally
      </a></li>
      <li><a href="#chapter-6">
        “Slideshow” tab (purple): Play albums with smooth blending
      </a></li>
      <li><a href="#chapter-7">
        Database, text size, full backup &amp; Danger Zone
      </a></li>
      <li><a href="#chapter-8">Don’t worry — frequently asked questions</a></li>
    </ol>
  </section>

  <section class="card" id="chapter-1">
    <h2><span class="badge">1</span>Choose picture folders and load photos</h2>
    <p>Click the slate <span class="ui">Settings</span> tab at the top.</p>
    <ul>
      <li>On first launch, Fotoalbum automatically adds your default Windows
          <span class="ui">Pictures</span> folder. You can re-add it anytime
          with <span class="ui">Windows Pictures folder</span>.</li>
      <li>Use <span class="ui">Add folder...</span> to include additional
          folders (for example, an external drive).</li>
      <li>Click <span class="ui">Load pictures</span>. A progress bar shows the
          current progress. Files stored in <strong>OneDrive cloud-only</strong>
          mode are skipped automatically (nothing is downloaded unexpectedly).
          Click <span class="ui">Cancel</span> or <span class="ui">Close</span>
          anytime to stop safely. If you remove all folders and update the
          database, Fotoalbum asks for confirmation before clearing the catalog —
          your original photos stay untouched, but album contents, notes, and
          rotations are lost.</li>
      <li>Keep <span class="ui">Also search subfolders</span> checked to include
          all folders inside your picture folders (recommended).</li>
      <li>If you remove a folder and click <span class="ui">Load pictures</span>,
          its pictures disappear from Fotoalbum, including albums, favorites, and
          notes. The photos themselves stay on your disk.</li>
      <li><strong>Important:</strong> If you rename or move photos in Windows,
          Fotoalbum treats them as new pictures. Their notes, rotations,
          favorites, and album links are lost.</li>
    </ul>
    <figure>
      <img src="{img_settings}" alt="Settings tab in Fotoalbum">
      <figcaption>
        The slate Settings tab with picture folders, database location,
        language, text size, and safety options.
      </figcaption>
    </figure>
  </section>

  <section class="card card-viewer" id="chapter-2">
    <h2><span class="badge">2</span>
      “Viewer” tab (blue): Browse photos &amp; albums
    </h2>
    <p>In the blue <span class="ui">Viewer</span> tab, the
       <strong>newest photos always appear at the top</strong>.</p>
    <ul>
      <li><strong>Switch view:</strong> Choose <span class="ui">All pictures</span>
          or any single album in the blue bar. Click
          <span class="ui">Show all pictures</span> to return to all photos, or
          <span class="ui">♥ Favorites</span> to open your automatic
          <strong>Meine Favoriten</strong> album directly.</li>
      <li><strong>Change preview size:</strong> Use
          <span class="ui">Smaller</span>, <span class="ui">Larger</span>, or
          the slider — full 4:3 cards with no cropped heads or edges.</li>
      <li><strong>Timeline &amp; red line:</strong> On the right edge, the
          <strong>thick red line</strong> with its date label shows exactly
          where you are. Click or drag to jump quickly.</li>
      <li><strong>Limit date range:</strong> Check
          <span class="ui">Limit date range</span> and pick
          <span class="ui">From:</span> and <span class="ui">To:</span>.</li>
    </ul>
    <figure>
      <img src="{img_main}" alt="Viewer tab with overview grid and red timeline line">
      <figcaption>
        The blue Viewer tab with “Show all pictures”, date filter, overview
        grid, and red timeline indicator.
      </figcaption>
    </figure>
  </section>

  <section class="card card-viewer" id="chapter-3">
    <h2><span class="badge">3</span>View a photo full-size</h2>
    <ul>
      <li>Click any photo once (or click <span class="ui">Full window</span>)
          to view the sharp original image. In the
          <span class="ui">Albums</span> tab, <strong>double-click</strong> a photo
          instead.</li>
      <li>Step through with <span class="ui">← Previous</span> and
          <span class="ui">Next →</span> (or the left/right arrow keys).</li>
      <li><strong>Rotate sideways photos:</strong> Click
          <span class="ui">Rotate 90°</span> (or press <span class="ui">R</span>;
          <span class="ui">Shift + R</span> rotates left) to straighten a photo
          across all grids, full-size views, and Slideshow — <strong>your
          original file is never modified</strong>.</li>
      <li><strong>Info &amp; Note:</strong> Click
          <span class="ui">Info &amp; Note</span> (or press
          <span class="ui">I</span>) to see the folder, date, size, and albums of
          a picture and write your own note. It is saved automatically when you
          move on and is also included in backups.</li>
      <li><strong>Favorites (♥):</strong> Click
          <span class="ui">♡ Favorite</span> / <span class="ui">♥ Favorite</span>
          (or press <span class="ui">F</span>) to mark favorites with a red
          heart badge. Fotoalbum automatically manages the
          <strong>Meine Favoriten</strong> album across Viewer, Albums, Export,
          and People.</li>
      <li>Click <span class="ui">← Back to overview</span> (or press
          <span class="ui">Esc</span>) to return immediately.</li>
    </ul>
    <figure>
      <img src="{img_viewer}" alt="Single-photo viewer with original image">
      <figcaption>
        The full-size view shows the sharp original photo with a simple Back
        button.
      </figcaption>
    </figure>
  </section>

  <section class="card card-album" id="chapter-4">
    <h2><span class="badge badge-album">4</span>
      “Albums” tab (warm amber): Create &amp; export albums
    </h2>
    <p>An album works like a <strong>bookmark</strong>: no photo is duplicated,
       copied, or modified.</p>
    <ul>
      <li><strong>New album:</strong> Click
          <span class="ui">+ New album...</span> on the left and enter a name.</li>
      <li><strong>Albums from subfolders:</strong>
          <span class="ui">Albums from subfolders</span> first shows a list where you
          choose what is created. Folders with a name become their own albums, date
          folders always become <strong>one album per month</strong> (such as
          2014-05), even for a single photo.
          Click <span class="ui">Create albums</span> to start.</li>
      <li><strong>Tidy up albums:</strong>
          <span class="ui">Tidy up albums...</span> deletes unchanged folder albums
          that are no longer needed after your confirmation. The checked albums are
          listed first; click a row to remove its check mark. Your photos, notes, and
          favorites are kept; the database is backed up first.</li>
      <li><strong>Find an album:</strong> Albums are sorted alphabetically. Type part
          of the name into <span class="ui">Search album...</span>.</li>
      <li><strong>Add or change pictures:</strong> Click
          <span class="ui">+ Add pictures...</span> on the right. Mark photos
          with a click (<strong>green check mark</strong>).
          Photos with a brown frame and <strong>In album</strong> are already
          included; clicking one changes the label to
          <strong>Will be removed</strong>. Bottom left
          <span class="ui">Cancel</span> discards changes; bottom right
          <span class="ui">Apply</span> saves them.</li>
      <li><strong>Remove pictures:</strong> Mark photos with a click
          (<strong>red cross</strong>) and click
          <span class="ui">Remove from album</span> or press
          <span class="ui">Del</span>. Click <span class="ui">Undo</span> to
          restore the last removed batch.</li>
      <li><strong>Export album:</strong> Click
          <span class="ui">Export album...</span> and pick a target folder
          (defaulting the subfolder name to the album name). Fotoalbum copies
          all photos while keeping originals untouched, and offers
          <span class="ui">Open folder</span> when finished.</li>
      <li><strong>Rename / Delete:</strong> Use <span class="ui">Rename...</span>
          or <span class="ui">Delete album</span> on the left. Original photos
          on disk are never deleted.</li>
    </ul>
    <figure>
      <img src="{img_albums}" alt="Albums tab with selected album">
      <figcaption>
        The warm amber Albums tab with album list on the left, “Albums from
        subfolders”, and picture management on the right.
      </figcaption>
    </figure>
  </section>

  <section class="card card-people" id="chapter-5">
    <h2><span class="badge badge-people">5</span>
      “People” tab (teal): Find photos with faces locally
    </h2>
    <p>In the teal <span class="ui">People</span> tab, Fotoalbum searches
       locally on your computer for photos containing faces — <strong>with no
       identity naming and no biometric faceprints stored</strong>. Only the
       count, relative size, and detection confidence of found faces are
       saved.</p>

    <h3>Step 1: Scan photos once (“Find people”)</h3>
    <p>Click <span class="ui">Find people</span> in the top right. A progress
       bar shows progress, and <span class="ui">Cancel</span> stops safely at
       any time.</p>
    <p><strong>Important:</strong> This button only scans
       <strong>new, modified, or not-yet-scanned</strong> photos. Once all
       photos are scanned, clicking it again skips scanning and shows
       <em>“All pictures have already been scanned for faces.”</em> Moving the
       sliders <strong>never</strong> requires clicking
       <span class="ui">Find people</span> again.</p>

    <h3>Step 2: How the filter controls work (instant updates)</h3>
    <p>At the top, <span class="ui">Found: X pictures (Y of Z scanned)</span>
       shows how many scanned photos match right now. Moving any slider or
       changing strictness updates the grid <strong>immediately</strong>.
       Defaults are <strong>All pictures</strong>, <strong>5%</strong>,
       <strong>Any</strong>, and <strong>Normal</strong>.</p>
    <table class="help-table">
      <thead>
        <tr>
          <th>Control</th>
          <th>Left / looser</th>
          <th>Right / stricter</th>
          <th>Default</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td><strong>Album</strong></td>
          <td>— (dropdown)</td>
          <td>Existing album or <em>All pictures</em></td>
          <td><strong>All pictures</strong></td>
        </tr>
        <tr>
          <td><strong>Min. face size</strong></td>
          <td><strong>More pictures</strong> — includes smaller distant faces
              (down to 2%)</td>
          <td><strong>Fewer pictures</strong> — close-ups only (up to 30%)</td>
          <td><strong>5%</strong></td>
        </tr>
        <tr>
          <td><strong>Max faces</strong></td>
          <td><strong>Fewer pictures</strong> — solo portraits
              (<em>up to 1</em>) or small groups</td>
          <td><strong>More pictures</strong> — up to 10 faces or
              <em>Any</em> (no limit)</td>
          <td><strong>Any</strong></td>
        </tr>
        <tr>
          <td><strong>Strictness</strong></td>
          <td><strong>Loose</strong> — more pictures (including angled faces)</td>
          <td><strong>Strict</strong> — fewer pictures (very clear faces only)</td>
          <td><strong>Normal</strong></td>
        </tr>
      </tbody>
    </table>
    <ul>
      <li><strong>Album (dropdown — default: All pictures):</strong>
          Limits face matches to an existing album. Click
          <span class="ui">Show all pictures</span> right next to it to return
          immediately to your entire photo collection.</li>
      <li><strong>Min. face size (2% to 30%):</strong>
          Sets how wide a face must be as a percentage of the
          <strong>entire photo width</strong>. On a 10&nbsp;cm wide print,
          <strong>5%</strong> is about a 0.5&nbsp;cm wide face, while
          <strong>30%</strong> is about 3&nbsp;cm wide (nearly a third of the
          entire photo width!).
          <ul>
            <li><strong>Sliding left</strong> shows <strong>more</strong>
                pictures because smaller, more distant faces are included.</li>
            <li><strong>Sliding right</strong> shows <strong>far fewer</strong>
                pictures — only close-up portraits.</li>
            <li>Faces smaller than this threshold are also excluded from the
                <span class="ui">Max faces</span> count.</li>
          </ul>
      </li>
      <li><strong>Max faces (up to 1 … up to 10 or Any):</strong>
          Caps the <strong>maximum number of detected faces per photo</strong>,
          filtering out large crowds at events or street scenes.
          <ul>
            <li><strong>Sliding left</strong> narrows results:
                <em>up to 1</em> keeps solo portraits, <em>up to 2</em> keeps
                individuals and couples, and <em>up to 3–4</em> keeps small
                family groups.</li>
            <li><strong>Sliding right</strong> allows larger groups all the way
                to <em>Any</em> (no upper limit).</li>
          </ul>
      </li>
      <li><strong>Strictness (Loose / Normal / Strict):</strong>
          Controls how certain Fotoalbum must be that a detected region really
          is a face.
          <ul>
            <li><strong>Loose:</strong> Finds more photos, including angled
                or slightly shadowed faces. Occasionally it may also match
                posters, statues, or screens.</li>
            <li><strong>Normal:</strong> Recommended balanced default for most
                collections.</li>
            <li><strong>Strict:</strong> Keeps only very clear, unmistakable
                faces — ideal when you want the fewest false matches.</li>
          </ul>
      </li>
      <li><strong>Different from “Picture size” directly below:</strong>
          The <span class="ui">Picture size</span> slider
          (<span class="ui">Smaller</span> / <span class="ui">Larger</span> /
          <span class="ui">Full window</span>) underneath the teal panel only
          changes the <strong>on-screen thumbnail size</strong> — it never
          affects face filtering.</li>
    </ul>

    <h3>Practical examples</h3>
    <table class="help-table">
      <thead>
        <tr>
          <th>What do you want to see?</th>
          <th>Min. face size</th>
          <th>Max faces</th>
          <th>Strictness</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td>Every photo with people</td>
          <td><strong>2% – 4%</strong></td>
          <td><strong>Any</strong></td>
          <td><strong>Loose</strong></td>
        </tr>
        <tr>
          <td>Everyday family &amp; vacation shots</td>
          <td><strong>5%</strong></td>
          <td><strong>Any</strong></td>
          <td><strong>Normal</strong></td>
        </tr>
        <tr>
          <td>Solo portraits &amp; couples only</td>
          <td><strong>8% – 12%</strong></td>
          <td><strong>up to 2</strong></td>
          <td><strong>Normal</strong> or <strong>Strict</strong></td>
        </tr>
        <tr>
          <td>Close-ups only</td>
          <td><strong>15% – 25%</strong></td>
          <td><strong>up to 3</strong></td>
          <td><strong>Strict</strong></td>
        </tr>
      </tbody>
    </table>

    <h3>Step 3: Save selection to an album (“Save to album...”)</h3>
    <p>Click <span class="ui">Save to album...</span> to store the currently
       visible photos in a regular bookmark album (default name
       <span class="ui">People</span>). If that album already exists, you can
       choose <span class="ui">Add</span> or <span class="ui">Replace</span>.
       Original photos on disk remain completely untouched.</p>
    <figure>
      <img src="{img_people}" alt="People tab with live face-detection sliders">
      <figcaption>
        The teal People tab with local face-detection sliders, short tip, and
        instant live preview.
      </figcaption>
    </figure>
  </section>

  <section class="card card-slideshow" id="chapter-6">
    <h2><span class="badge badge-slideshow">6</span>
      “Slideshow” tab (purple): Play albums with smooth blending
    </h2>
    <p>In the purple <span class="ui">Slideshow</span> tab, enjoy any album
       with smooth crossfade transitions like a digital photo frame.</p>
    <ul>
      <li><strong>Choose an album:</strong> Pick any album on the top left
          (such as <strong>Meine Favoriten</strong>).</li>
      <li><strong>Controls:</strong> Use <span class="ui">← Previous</span>,
          <span class="ui">► Play / Pause</span>, and
          <span class="ui">Next →</span> (or <span class="ui">Space</span> and
          <span class="ui">← / →</span>). Leaving the tab pauses playback
          automatically.</li>
      <li><strong>Speed:</strong> Choose <strong>Slow (8&nbsp;s)</strong>,
          <strong>Normal (5&nbsp;s)</strong>, or
          <strong>Fast (3&nbsp;s)</strong>.</li>
      <li><strong>Dynamic:</strong> Check <span class="ui">Dynamic</span> to let
          the pictures zoom and move very slowly.</li>
      <li><strong>Date:</strong> Check <span class="ui">Show date</span> to see the
          date taken in the bottom left corner, if it is known.</li>
      <li><strong>Full screen:</strong> <span class="ui">Full screen</span> (or
          <span class="ui">F11</span>) shows only the picture on the whole screen and
          starts the slideshow. Return with <span class="ui">Esc</span> or a
          double-click.</li>
      <li><strong>Prepare music:</strong> Click
          <span class="ui">Add music...</span> to queue audio files
          (<code>.mp3</code>, <code>.wav</code>, <code>.ogg</code>,
          <code>.flac</code>, <code>.m4a</code>, <code>.aac</code>). Actual
          audio playback is prepared for a future update.</li>
    </ul>
    <figure>
      <img src="{img_slideshow}" alt="Slideshow tab with playback controls">
      <figcaption>
        The purple Slideshow tab with smooth crossfading, clear playback
        buttons, and prepared music selection.
      </figcaption>
    </figure>
    <figure>
      <img src="{img_fullscreen}" alt="Full-screen slideshow with the date taken">
      <figcaption>
        The slideshow in full screen with the date taken in the bottom left corner.
        All photos and people in this guide are AI-generated and fictional.
      </figcaption>
    </figure>
  </section>

  <section class="card" id="chapter-7">
    <h2><span class="badge">7</span>
      Database, text size, full backup &amp; Danger Zone
    </h2>
    <ul>
      <li><strong>Database folder:</strong> Stores Fotoalbum’s compact catalog
          and thumbnail cache. Original photos remain untouched. Every startup
          saves an automatic backup of your catalog, albums, and
          notes (without the photos themselves) inside the
          <span class="ui">backups</span> subfolder (retaining the latest 10
          copies).</li>
      <li><strong>Language &amp; text size:</strong> Switch instantly between
          <strong>Deutsch</strong> and <strong>English</strong> and choose a
          comfortable font size (up to <strong>16 pt</strong>).</li>
      <li><strong>Picture deletion (Safety):</strong>
          <strong>Disabled by default.</strong> Only when explicitly enabled
          do red delete buttons appear in the <span class="ui">Viewer</span>:
          <span class="ui">Select pictures to delete</span>,
          <span class="ui">Delete selected</span>, and
          <span class="ui">Cancel</span> (clears all red marks immediately).
          Permanent deletion happens only after confirming <strong>Yes</strong>.</li>
      <li><strong>Full backup (.tar):</strong> Click
          <span class="ui">Create backup...</span> to archive all indexed photos,
          your catalog, all albums, notes, and rotations (excluding the thumbnail
          cache) into
          uncompressed <strong>3.5 GB parts</strong>. Use
          <span class="ui">Restore backup...</span> to extract photos into a new
          folder and restore all albums. <strong>Important:</strong> your present
          albums and notes are replaced by the backup.</li>
      <li><strong>Danger Zone (reset):</strong> At the bottom, the red
          <span class="ui">Danger Zone</span> button
          <span class="ui">Reset databases &amp; cache...</span> wipes all
          databases (including albums, notes, and rotations) and the thumbnail
          cache after <strong>double confirmation</strong> (<strong>no
          undo</strong>; original photos stay untouched). Automatic copies in the
          <strong>backups</strong> subfolder are kept.</li>
    </ul>
  </section>

  <section class="card" id="chapter-8">
    <h2><span class="badge">8</span>Don’t worry — frequently asked questions</h2>
    <ul>
      <li><strong>“I misclicked — did I lose a photo?”</strong>
          No! While deletion is disabled in Settings, Fotoalbum cannot delete a
          single file. Even when enabled, it always asks first (<strong>No</strong>
          is the default).</li>
      <li><strong>“If I delete an album, are my photos gone?”</strong>
          No! Only the bookmark list is deleted; all original photos stay safe
          on disk.</li>
      <li><strong>“How do I back up all my photos and albums?”</strong>
          Click <span class="ui">Create backup...</span> in
          <span class="ui">Settings</span> (automatically split into
          <strong>3.5 GB parts</strong>, excluding the thumbnail cache). Use
          <span class="ui">Restore backup...</span> to bring everything back.</li>
      <li><strong>“If I reset in the Danger Zone, are my photos gone?”</strong>
          No! Only the catalog, album lists, notes, rotations, and thumbnail cache
          are cleared
          after double confirmation (no undo). Original photos stay untouched.</li>
      <li><strong>“Changed folders or pictures?”</strong>
          Fotoalbum detects changes automatically and offers to update the
          catalog. If skipped, a clear amber banner appears at the top. If
          <strong>pictures no longer found</strong> are listed, choose
          <span class="ui">Do not update</span> first and check whether photos were
          moved: updating removes their notes, favorites, and album links.</li>
      <li><strong>“Which image formats are displayed?”</strong>
          JPG, PNG, TIFF, WebP, and HEIC (common on iPhones). Camera raw files
          appear in the overview but currently cannot be displayed.</li>
      <li><strong>“Which date is used?”</strong>
          First the capture date stored in the photo by the camera, then other dates
          inside the picture, then a date in the file name (for example from
          WhatsApp), and only then the file date.
          <span class="ui">Info &amp; Note</span> shows where it comes from.</li>
      <li><strong>“Why does version 2.14 report modified picture files
          once?”</strong>
          For iPhone photos and photos with only a file date, the capture date is
          searched again. Click <span class="ui">Update now</span>. Albums and notes
          are kept.</li>
      <li><strong>“Reset or restore did not work?”</strong>
          Your current database remains unchanged. Usually another program is using
          the files. Close it and try again.</li>
      <li><strong>“Does Fotoalbum store biometric faceprints?”</strong>
          No! The <span class="ui">People</span> tab stores only face count,
          relative box size, and confidence locally — never names, cropped
          faces, or biometric embeddings.</li>
      <li><strong>Status bar, About, Help &amp; Close:</strong> The bottom
          status bar explains what is happening in plain English. Top-right
          buttons open <span class="ui">About</span>, <span class="ui">Help</span>,
          and <span class="ui">Close</span>.</li>
    </ul>
  </section>"""

    return _wrap_page(
        lang="en",
        title=f"Fotoalbum Help (Version {safe_ver})",
        toolbar_aria="Reading controls",
        toolbar_title=f"Fotoalbum – User Guide (Version {safe_ver})",
        btn_smaller="Smaller (A−)",
        btn_reset="Normal",
        btn_larger="Larger (A+)",
        btn_print="Print",
        body_html=body,
        footer_text=(
            f"Fotoalbum User Guide · Version {safe_ver} · "
            "Works completely offline with no internet connection."
        ),
    )


def build_standalone_help_html(
    images_dir: Path,
    *,
    version: str,
    language: str = "de",
) -> str:
    """Build a complete offline HTML guide with embedded screenshots."""
    safe_ver = html.escape(version)
    if language == "de":
        return _build_german_html(images_dir, safe_ver)
    if language == "en":
        return _build_english_html(images_dir, safe_ver)
    raise ValueError(f"Unsupported help language {language!r}; expected 'de' or 'en'.")


def main() -> int:
    """Generate both ``Fotoalbum-Hilfe.html`` (DE) and ``Fotoalbum-Help.html`` (EN)."""
    images_dir = PROJECT_ROOT / "docs" / "images"
    for language, filename in (
        ("de", "Fotoalbum-Hilfe.html"),
        ("en", "Fotoalbum-Help.html"),
    ):
        output_path = PROJECT_ROOT / filename
        html_content = build_standalone_help_html(
            images_dir, version=__version__, language=language
        )
        output_path.write_text(html_content, encoding="utf-8")
        print(
            f"Generated standalone help ({language}): {output_path} "
            f"({output_path.stat().st_size} B)"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
