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
  --accent: #2b6cb0;
  --accent-dark: #2c5282;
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
.btn-primary:hover, .btn-primary:focus { background: #3182ce; }
main {
  max-width: 980px;
  margin: 24px auto 48px;
  padding: 0 20px;
}
.card {
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 24px 28px;
  margin-bottom: 24px;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.04);
}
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
figure {
  margin: 18px 0 6px;
  text-align: center;
}
figure img {
  max-width: 100%;
  height: auto;
  border: 1px solid var(--border);
  border-radius: 6px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
}
figcaption {
  margin-top: 8px;
  font-size: 0.88em;
  color: var(--muted);
}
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
  var size = 19;
  var minSize = 16;
  var maxSize = 26;
  function apply() {
    document.documentElement.style.setProperty("--text-size", size + "px");
  }
  document.getElementById("btn-smaller").addEventListener("click", function () {
    size = Math.max(minSize, size - 2);
    apply();
  });
  document.getElementById("btn-reset").addEventListener("click", function () {
    size = 19;
    apply();
  });
  document.getElementById("btn-larger").addEventListener("click", function () {
    size = Math.min(maxSize, size + 2);
    apply();
  });
  document.getElementById("btn-print").addEventListener("click", function () {
    window.print();
  });
})();
"""


def _embed_png(images_dir: Path, filename: str) -> str:
    """Return a Base64 PNG data URI for ``images_dir / filename``."""
    data = (images_dir / filename).read_bytes()
    encoded = base64.b64encode(data).decode("ascii")
    return f"data:image/png;base64,{encoded}"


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
    <p>Diese Anleitung erklärt Schritt für Schritt und in einfacher Sprache,
       wie Sie Ihre Fotos in Ruhe anschauen, nach Datum suchen und eigene
       Fotoalben zusammenstellen.</p>
    <div class="safe-box">
      Keine Sorge: Ihre Originalfotos werden immer nur gelesen.
      Fotoalbum verändert, verschiebt oder löscht niemals eines Ihrer Bilder.
    </div>
    <p><strong>Inhalt dieser Anleitung:</strong></p>
    <ol class="toc">
      <li><a href="#kapitel-1">Bilder-Ordner auswählen und Bilder laden</a></li>
      <li><a href="#kapitel-2">
        Reiter „Bilder“: Übersicht, Größe, Zeitraum &amp; rote Linie
      </a></li>
      <li><a href="#kapitel-3">
        Originalbild groß ansehen und zurück zur Übersicht
      </a></li>
      <li><a href="#kapitel-4">
        Reiter „Alben“: Eigene Fotoalben und „Alben aus Unterordnern“
      </a></li>
      <li><a href="#kapitel-5">
        Speicherort der Datenbank, Sprache und Schriftgröße
      </a></li>
      <li><a href="#kapitel-6">
        Hinweis bei geänderten Bildern und sicher beenden
      </a></li>
    </ol>
  </section>

  <section class="card" id="kapitel-1">
    <h2><span class="badge">1</span>Bilder-Ordner auswählen und Bilder laden</h2>
    <p>Klicken Sie oben auf den Reiter <span class="ui">Einstellungen</span>,
       um festzulegen, wo Ihre Fotos gespeichert sind.</p>
    <ul>
      <li>Klicken Sie auf <span class="ui">Ordner hinzufügen...</span> und wählen Sie
          einen Ordner mit Ihren Fotos aus. Sie können mehrere Ordner hinzufügen.</li>
      <li>Möchten Sie einen Ordner wieder aus der Liste nehmen, klicken Sie ihn an
          und drücken Sie <span class="ui">Ordner entfernen</span>.</li>
      <li>Lassen Sie den Haken bei
          <span class="ui">Auch Unterordner durchsuchen</span> gesetzt, damit auch Fotos
          in Unterordnern gefunden werden.</li>
      <li>Klicken Sie auf den blauen Knopf <span class="ui">Bilder laden</span>.
          Ein gut sichtbarer Fortschrittsbalken zeigt Ihnen den aktuellen Stand.</li>
    </ul>
    <figure>
      <img src="{img_settings}" alt="Reiter Einstellungen in Fotoalbum">
      <figcaption>
        Der Reiter „Einstellungen“ mit Bilder-Ordnern, Speicherort der Datenbank
        sowie Sprache und Schriftgröße.
      </figcaption>
    </figure>
  </section>

  <section class="card" id="kapitel-2">
    <h2><span class="badge">2</span>
      Reiter „Bilder“: Übersicht, Größe, Zeitraum &amp; rote Linie
    </h2>
    <p>Im Reiter <span class="ui">Bilder</span> sehen Sie alle Ihre Fotos in einer
       ordentlichen Übersicht. Die <strong>neuesten Bilder stehen immer oben</strong>.
    </p>
    <ul>
      <li><strong>Bildgröße ändern:</strong> Mit <span class="ui">Kleiner</span>,
          <span class="ui">Größer</span> oder dem Schieberegler wählen Sie eine
          angenehme Größe. Jedes Bild passt vollständig in sein Kärtchen.</li>
      <li><strong>Jahres- und Monatsleiste rechts:</strong> Die
          <strong>dicke rote Linie</strong> zeigt mit dem Datum genau an, an welcher
          Stelle Sie gerade sind. Klicken oder ziehen Sie dort für schnelle Sprünge.
      </li>
      <li><strong>Zeitraum eingrenzen:</strong> Setzen Sie den Haken bei
          <span class="ui">Zeitraum eingrenzen</span> und wählen Sie
          <span class="ui">Von:</span> und <span class="ui">Bis:</span>. Rechts daneben
          sehen Sie sofort, wie viele Bilder ausgewählt sind. Mit
          <span class="ui">Alle zeigen</span> kehren Sie zu allen Fotos zurück.</li>
    </ul>
    <figure>
      <img src="{img_main}" alt="Reiter Bilder mit Übersicht und roter Datums-Linie">
      <figcaption>
        Der Reiter „Bilder“ mit Zeitraum-Filter, aktivem Album, 4:3-Übersicht
        und roter Datums-Linie rechts.
      </figcaption>
    </figure>
  </section>

  <section class="card" id="kapitel-3">
    <h2><span class="badge">3</span>
      Originalbild groß ansehen und zurück zur Übersicht
    </h2>
    <p>Möchten Sie ein Foto ganz groß und gestochen scharf betrachten?</p>
    <ul>
      <li>Klicken Sie einfach auf das gewünschte Bild – oder auf den Knopf
          <span class="ui">Vollbild</span>.</li>
      <li>Mit <span class="ui">← Vorheriges</span> und
          <span class="ui">Nächstes →</span> (oder den Pfeiltasten auf der Tastatur)
          blättern Sie bequem von Bild zu Bild.</li>
      <li>Mit dem großen blauen Knopf
          <span class="ui">← Zurück zur Übersicht</span> (oder der Taste
          <span class="ui">Esc</span>) kommen Sie sofort wieder zur Übersicht.</li>
    </ul>
    <figure>
      <img src="{img_viewer}" alt="Einzelansicht mit Originalbild">
      <figcaption>
        Die Großansicht zeigt das scharfe Originalbild mit Zurück-Knopf
        und einfachem Weiterblättern.
      </figcaption>
    </figure>
  </section>

  <section class="card" id="kapitel-4">
    <h2><span class="badge">4</span>
      Reiter „Alben“: Eigene Fotoalben und „Alben aus Unterordnern“
    </h2>
    <p>Ein Album ist wie eine digitale Mappe: Es speichert <strong>nur Verweise</strong>
       auf Ihre Fotos. Es werden keine doppelten Dateien angelegt.</p>
    <ul>
      <li><strong>Neues Album anlegen:</strong> Klicken Sie auf
          <span class="ui">+ Neues Album...</span> und geben Sie einen Namen ein
          (zum Beispiel „Urlaub“ oder „Familie“). Das neue Album wird sofort als
          aktives Standard-Album ausgewählt.</li>
      <li><strong>Bilder per Klick hinzufügen:</strong> Solange im Reiter „Bilder“
          ein aktives Album gewählt ist, fügt jeder Klick auf ein Bild es mit einem
          <strong>grünen Haken</strong> hinzu. Ein zweiter Klick entfernt es wieder.
          Für die Großansicht klicken Sie auf <span class="ui">Vollbild</span>.</li>
      <li><strong>Alben aus Unterordnern:</strong> Klicken Sie im Reiter
          <span class="ui">Alben</span> links auf
          <span class="ui">Alben aus Unterordnern</span>. Fotoalbum legt automatisch
          für jeden Unterordner ein passendes Album mit dem Ordnernamen an.</li>
      <li><strong>Bilder verwalten:</strong> Rechts öffnen Sie über
          <span class="ui">+ Bilder hinzufügen...</span> ein großes Auswahlfenster
          mit Zeitraum-Filter und Zeitleiste. Zum Entfernen markieren Sie Bilder per
          Klick (<strong>rotes Kreuz</strong>) und drücken
          <span class="ui">Aus Album entfernen</span> oder die Taste
          <span class="ui">Entf</span>. Mit
          <span class="ui">Rückgängig</span> holen Sie das letzte Entfernen
          sofort zurück.</li>
      <li><strong>Standard, Umbenennen und Löschen:</strong> Links können Sie ein Album
          <span class="ui">Als Standard setzen</span>,
          <span class="ui">Umbenennen...</span> oder mit
          <span class="ui">Album löschen</span> entfernen. Ihre Originalfotos auf der
          Festplatte bleiben dabei immer erhalten.</li>
    </ul>
    <figure>
      <img src="{img_albums}" alt="Reiter Alben mit ausgewähltem Fotoalbum">
      <figcaption>
        Der Reiter „Alben“ mit Albumliste links, „Alben aus Unterordnern“
        und Bildübersicht rechts.
      </figcaption>
    </figure>
  </section>

  <section class="card" id="kapitel-5">
    <h2><span class="badge">5</span>
      Speicherort der Datenbank, Sprache und Schriftgröße
    </h2>
    <p>Im Reiter <span class="ui">Einstellungen</span> können Sie das Programm ganz
       nach Ihren Wünschen anpassen:</p>
    <ul>
      <li><strong>Speicherort der Datenbank:</strong> Hier merkt sich Fotoalbum Ihren
          Bild-Index, Ihre Alben und die kleinen Vorschaubilder. Mit
          <span class="ui">Ordner wählen...</span> können Sie einen anderen Speicherort
          festlegen. Mit <span class="ui">Standard</span> kehren Sie jederzeit zum
          ursprünglichen Ordner zurück.</li>
      <li><strong>Sprache:</strong> Wechseln Sie jederzeit zwischen
          <strong>Deutsch</strong> und <strong>English</strong>.</li>
      <li><strong>Schriftgröße:</strong> Stellen Sie mit dem Regler oder den Pfeilen
          eine gut lesbare Schriftgröße zwischen <strong>10 und 16 pt</strong> ein.
          Fotoalbum merkt sich Ihre Einstellung für den nächsten Start.</li>
    </ul>
  </section>

  <section class="card" id="kapitel-6">
    <h2><span class="badge">6</span>
      Hinweis bei geänderten Bildern und sicher beenden
    </h2>
    <p>Wenn Sie später neue Fotos speichern, Ordner umbenennen oder Dateien löschen,
       erkennt Fotoalbum das automatisch und fragt Sie, ob die Datenbank aktualisiert
       werden soll.</p>
    <div class="warn-box">
      Wenn Sie die Aktualisierung ablehnen, erscheint oben ein deutlicher gelber
      Hinweis: Manche Originalbilder sind dann möglicherweise nicht mehr verfügbar und
      lassen sich in der Großansicht nicht öffnen. Über
      <span class="ui">Jetzt aktualisieren</span> können Sie dies jederzeit nachholen.
    </div>
    <ul>
      <li><strong>Statuszeile unten:</strong> Unten am Fensterrand sehen Sie
          jederzeit, was Fotoalbum gerade macht oder wie viele Bilder geladen sind.</li>
      <li><strong>Über &amp; Hilfe im Programm:</strong> Oben rechts zeigt
          <span class="ui">Über</span> Version, Autor und Lizenz, und
          <span class="ui">Hilfe</span> öffnet diese Anleitung direkt in Fotoalbum
          (auf Wunsch auch über <span class="ui">Im Browser öffnen</span>).</li>
      <li><strong>Sicher beenden:</strong> Klicken Sie oben rechts auf
          <span class="ui">Beenden</span>, um Fotoalbum sauber zu schließen.</li>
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
