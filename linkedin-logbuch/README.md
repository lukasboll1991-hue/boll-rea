# Kontakt-Logbuch (LinkedIn)

Persönliches Logbuch: wann welcher LinkedIn-Kontakt zuletzt angeschrieben wurde, wer antworten muss,
Notizen und Wiedervorlagen. Läuft als private claude.ai-Seite:
https://claude.ai/artifact/7fWF8PWBBnLCjPKsZUaw45

## Dateien
- `kontakt-logbuch.html` – Quelle der Seite (mit der Artifact-Funktion veröffentlicht).
- `sync.py` – holt Kontakte, Nachrichten und Einladungen über die offizielle LinkedIn
  „Member Data Portability API (Member)“ (DMA, nur EU/EWR/CH) und schreibt Dokument-Dateien für die
  Datenbank der Seite.

## Datenablage in der Seite
- `sync/meta` und `sync/chunk-<lauf>-<n>` – automatisch geholte Rohdaten. Zugriff nur für den Besitzer
  (Regel `sync: read owner, write owner`).
- `data/users/<id>/…` – manueller Export-Import, Notizen, Status, Wiedervorlagen. Privat pro Person.
- Die Seite zeigt den neueren Stand: automatischer Abgleich oder manueller Import.

## Täglicher Abgleich
Eine geplante Aufgabe startet morgens eine Cloud-Sitzung, die:
1. `sync.py` ausführt – das Skript steht vollständig im Prompt der geplanten Aufgabe, weil die
   Sitzung keinen Zugriff auf dieses private Repo hat. **Nach Änderungen an `sync.py` den Prompt der
   Aufgabe „Kontakt-Logbuch: LinkedIn-Abgleich“ aktualisieren.** Ablauf (der Zugangsschlüssel für `api.linkedin.com` liegt als
   Netzwerk-Secret in der Cloud-Umgebung; das Skript liest ihn nie),
2. die neuen Chunks und `sync/meta` mit dem ArtifactData-Werkzeug schreibt und alte Chunks löscht.

Der Zugangsschlüssel ist bis 12.11.2027 gültig. Danach im LinkedIn Token Generator
(https://www.linkedin.com/developers/tools/oauth, Scope `r_dma_portability_self_serve`) neu erzeugen und
in der Cloud-Umgebung neu hinterlegen.
