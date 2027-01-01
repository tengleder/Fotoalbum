"""Generate a self-contained offline German HTML user guide for Fotoalbum."""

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
  --safe-bg: #f0fff4;
  --safe-border: #2f855a;
  --safe-ink: #22543d;
  --warn-bg: #fffbeb;
  --warn-border: #d97706;
  --warn-ink: #78350f;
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
.safe-box {
  background: var(--safe-bg);
  border-left: 6px solid var(--safe-border);
  color: var(--safe-ink);
  padding: 14px 18px;
  border-radius: 6px;
  margin-top: 16px;
  font-weight: 600;
}
.warn-box {
  background: var(--warn-bg);
  border-left: 6px solid var(--warn-border);
  color: var(--warn-ink);
  padding: 14px 18px;
  border-radius: 6px;
  margin-top: 14px;
}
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


def build_standalone_help_html(images_dir: Path, *, version: str) -> str:
    """Build the complete offline German HTML guide with embedded screenshots."""
    safe_ver = html.escape(version)
    img_main = _embed_png(images_dir, "gui-main-de.png")
    img_viewer = _embed_png(images_dir, "gui-viewer-de.png")
    img_albums = _embed_png(images_dir, "gui-albums-de.png")
    img_settings = _embed_png(images_dir, "gui-settings-de.png")

    return f"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Fotoalbum Hilfe (Version {safe_ver})</title>
<style>{_CSS}</style>
</head>
<body>
<div class="toolbar" role="region" aria-label="Lesehilfe">
  <span class="toolbar-title">Fotoalbum – Benutzerhilfe (Version {safe_ver})</span>
  <button type="button" class="btn" id="btn-smaller">Kleiner (A−)</button>
  <button type="button" class="btn" id="btn-reset">Normal</button>
  <button type="button" class="btn" id="btn-larger">Größer (A+)</button>
  <button type="button" class="btn btn-primary" id="btn-print">Drucken</button>
</div>

<main>
  <section class="card">
    <h1>Willkommen bei Fotoalbum</h1>
    <p>Dieses Programm hilft Ihnen, Ihre Fotos in Ruhe anzuschauen und schöne
       Fotoalben zu erstellen – ganz ohne Computer-Fachwissen. Jeder Reiter oben
       hat eine eigene Farbe:</p>
    <ul>
      <li><strong>Blau – „Bildbetrachter“:</strong> Fotos und Alben in Ruhe
          ansehen.</li>
      <li><strong>Gelb/Orange – „Alben“:</strong> Fotoalben anlegen und
          zusammenstellen.</li>
      <li><strong>Grau – „Einstellungen“:</strong> Ordner, Schriftgröße,
          Sprache und Sicherheit.</li>
    </ul>
    <div class="safe-box">
      Keine Sorge: Standardmäßig werden Ihre Fotos nur gelesen. Es wird nichts
      verändert, verschoben oder gelöscht.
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
        Datenbank, Schriftgröße, Datensicherung &amp; Gefahrenbereich
      </a></li>
      <li><a href="#kapitel-6">Keine Angst – häufige Fragen</a></li>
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
          Leeren des Inhaltsverzeichnisses noch einmal nach – Ihre Originalfotos
          bleiben immer erhalten.</li>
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
          <span class="ui">Alle Bilder</span> oder ein einzelnes Album. Mit dem
          Knopf <span class="ui">Alle Bilder anzeigen</span> springen Sie mit
          einem Klick sofort zurück zu allen Fotos.</li>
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
          <span class="ui">Vollbild</span>), um es groß und scharf zu sehen.</li>
      <li>Mit <span class="ui">← Vorheriges</span> und
          <span class="ui">Nächstes →</span> (oder den Pfeiltasten rechts/links
          auf der Tastatur) blättern Sie bequem weiter.</li>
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
          <span class="ui">Alben aus Unterordnern</span> entsteht für jeden
          Unterordner automatisch ein passendes Album.</li>
      <li><strong>Bilder hinzufügen oder ändern:</strong> Klicken Sie rechts auf
          <span class="ui">+ Bilder hinzufügen...</span>. Im großen Fenster
          markieren Sie Bilder per Klick (<strong>grüner Haken</strong>).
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

  <section class="card" id="kapitel-5">
    <h2><span class="badge">5</span>
      Datenbank, Schriftgröße, Datensicherung &amp; Gefahrenbereich
    </h2>
    <ul>
      <li><strong>Speicherort der Datenbank:</strong> Hier merkt sich Fotoalbum
          sein digitales Inhaltsverzeichnis und die Vorschaubilder. Ihre Fotos
          bleiben unberührt. Bei jedem Programmstart legt Fotoalbum automatisch
          eine Sicherheitskopie Ihrer Bilderliste und Alben im Unterordner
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
          den Bild-Index und alle Alben (ohne Vorschaubild-Cache) automatisch
          in handliche <strong>3,5-GB-Teile</strong>. Mit
          <span class="ui">Sicherung wiederherstellen...</span> holen Sie Fotos
          und Alben in einen neuen Ordner wieder zurück.</li>
      <li><strong>Gefahrenbereich (Zurücksetzen):</strong> Ganz unten im rot
          umrandeten <span class="ui">Gefahrenbereich</span> leert der Knopf
          <span class="ui">Datenbanken &amp; Cache zurücksetzen...</span> alle
          Datenbanken und den Bild-Cache nach <strong>zweifacher
          Bestätigung</strong>. Es gibt <strong>kein Rückgängig</strong>; Ihre
          Originalfotos auf der Festplatte bleiben unverändert.</li>
    </ul>
  </section>

  <section class="card" id="kapitel-6">
    <h2><span class="badge">6</span>Keine Angst – häufige Fragen</h2>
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
          Nein! Nach zweifacher Bestätigung werden nur Datenbanken und
          Vorschaubild-Cache geleert (kein Rückgängig). Ihre Originalfotos auf
          der Festplatte bleiben unverändert.</li>
      <li><strong>„Geänderte Ordner oder Bilder?“</strong>
          Fotoalbum erkennt Änderungen automatisch und fragt, ob das
          Inhaltsverzeichnis aktualisiert werden soll. Falls Sie ablehnen,
          erscheint oben ein deutlicher gelber Hinweis.</li>
      <li><strong>Statuszeile, Über, Hilfe &amp; Beenden:</strong> Unten zeigt
          die Statuszeile in klarem Deutsch, was gerade passiert. Oben rechts
          finden Sie <span class="ui">Über</span>, <span class="ui">Hilfe</span>
          und <span class="ui">Beenden</span>.</li>
    </ul>
  </section>

  <footer>
    Fotoalbum Benutzerhilfe · Version {safe_ver} ·
    Funktioniert vollständig ohne Internetverbindung.
  </footer>
</main>
<script>{_SCRIPT}</script>
</body>
</html>
"""


def main() -> int:
    """Generate ``Fotoalbum-Hilfe.html`` in the project root directory."""
    images_dir = PROJECT_ROOT / "docs" / "images"
    output_path = PROJECT_ROOT / "Fotoalbum-Hilfe.html"
    html_content = build_standalone_help_html(images_dir, version=__version__)
    output_path.write_text(html_content, encoding="utf-8")
    print(f"Generated standalone help: {output_path} ({output_path.stat().st_size} B)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
