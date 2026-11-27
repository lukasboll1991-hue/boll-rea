# Spezifikation: Übergabe ATS → L1 (Mitarbeiteranlage)

Stand: 27.11.2026. Grundlage: Screenshots der L1-Schnellerfassung „Mitarbeiter anlegen" und die Angaben aus dem Gespräch. Nichts davon ist bisher in L1 getestet.

## 1. Ziel und Rahmen

- Bei einer Vermittlung im ATS wird der Bewerber als Mitarbeiter in L1 angelegt, ohne dass jemand die Daten abtippt.
- L1 läuft auf einem Remoteserver bei IT Risch, Zugriff per RDP-Desktop, keine Adminrechte. Deshalb: keine Installation auf dem Server, kein Datenbankzugriff.
- Volumen: 15–20 Anlagen pro Monat.
- AV und Kundenanmeldung bleiben in L1.

## 2. Ablauf

1. **Vermittlung im ATS** löst die Übergabe aus. Der Recruiter wählt dabei Entgeltgruppe und ggf. Befristungsende.
2. **Personalbogen und Dokumente** liefern die fehlenden Angaben. Werte aus Dokumenten werden per KI vorgeschlagen und vom Recruiter bestätigt.
3. **Prüfung im ATS:** Status „bereit für L1" erst, wenn alle Pflichtangaben vorhanden und gültig sind.
4. **Übergabe-Ansicht im ATS** zeigt alle Werte fertig im L1-Format, in Maskenreihenfolge.
5. **Tipp-Helfer** auf dem lokalen PC tippt die Werte blockweise in das offene L1-Fenster (Abschnitt 6).
6. **Mitarbeiter prüft und speichert** in L1 und trägt die L1-Personalnummer im ATS ein. Status „in L1 angelegt".

## 3. Feldregeln Hauptmaske

| L1-Feld | Pflicht | Quelle / Regel |
|---|---|---|
| PersonalNr | – | vergibt L1, nicht tippen |
| Nachname, Vorname | ja | ATS |
| Geschäftsstelle | – | in L1 vorbelegt, nicht tippen |
| Straße, PLZ, Ort | ja | ATS |
| Land | – | in L1 vorbelegt (D) |
| Mobiltelefon | ja | ATS |
| Anrede | ja | ATS |
| E-Mail | nein | ATS, falls vorhanden |
| Staatsangehörigkeit | ja | ATS, als L1-Schlüssel |
| Geburtsdatum | ja | ATS |
| Geschlecht | ja | ATS |
| Familienstand | ja | Personalbogen |
| Kostenstelle | ja | aus Standort (Tabelle 4.1) |
| Bundesland | ja | aus PLZ der Wohnadresse |
| Bezugsquelle | ja | ATS, als L1-Schlüssel |
| Disponent | ja | aus Standort (Tabelle 4.1) |
| Lohnsachbearbeiter | ja | immer Michael Dremsizis |
| Geburtsname, Geburtsort, Geburtsstaat | ja | Personalbogen oder Dokument |
| Aufenthaltserlaubnis bis, Erwerbserlaubnis bis | bedingt | Personalbogen/Dokument; entfällt bei deutscher oder EU-Staatsangehörigkeit |
| Eintritt | ja | Vermittlungszeitpunkt |
| Austritt | nein | Befristungsende, Feld der Vermittlung |
| Eingestellt als | ja | aus Qualifikation, als L1-Berufsschlüssel |
| IBAN, Empfänger | nein | Dokument/Personalbogen |
| Auszahl-Art | ja | Überweisung, wenn IBAN vorhanden, sonst Bar |
| Gefahrentarif | ja | immer 0021 (Zeitarbeit in übrigen Bereichen) |
| BG-Gefahrenklasse | ja | gewerblich oder kaufmännisch, Kennzeichen an der Qualifikation |

## 4. Zuordnungstabellen

### 4.1 Standort

| Standort | Kostenstelle | Disponent |
|---|---|---|
| Wandsbek | 101 | Marian Scheer |
| Harburg | 102 | Lukas Boll |
| Eidelstedt | 103 | Martin Brodatzki |
| Norderstedt | 107 | Christian Wellinghorst |

Kostenstelle 104 wird nicht verwendet. Die Disponenten-Zuordnung muss im ATS änderbar sein.

### 4.2 Leistungsgruppe aus Entgeltgruppe

| Entgeltgruppe | 1 | 2 | 3 | 4 | 5–9 |
|---|---|---|---|---|---|
| Leistungsgruppe | 5 | 4 | 3 | 2 | 1 |

### 4.3 Im ATS zu pflegende Schlüssel

Staatsangehörigkeit, Geburtsstaat, Bundesland, Bezugsquelle, Krankenkasse, Berufsschlüssel für „eingestellt als", Kennzeichen gewerblich/kaufmännisch je Qualifikation, L1-Kürzel der Disponenten.

## 5. Dialoge

### 5.1 Tarif
- Tarifvertrag, Mitarbeitergruppe und Stufe sind in L1 vorbelegt.
- Gruppe = Entgeltgruppe, die der Recruiter bei der Übergabe auswählt.

### 5.2 Arbeitszeiten
- Standard-Wochenstunden. Was der Dialog dafür verlangt, ist offen (Abschnitt 8).

### 5.3 Sozialversicherung
- Einstieg über „Neu mit Vorgaben". Vorgaben: Vollzeitkraft Helfer, Facharbeiter, Staplerfahrer (decken über 90 % ab).
- Das ATS schlägt die Vorgabe aus der Qualifikation vor; alles andere wird als „SV manuell" markiert und von Hand erfasst.
- Danach zu tippen: SV-Nummer, Gültig ab = Eintrittsdatum, Krankenkasse (Personalbogen oder Dokument), Leistungsgruppe nach Tabelle 4.2.

### 5.4 Steuerkarte
- Steuer-Identifikationsnummer aus Personalbogen oder Dokument.
- Erste Zeile: Gültig ab = 01.01. des laufenden Jahres, Steuerklasse 6, Kirchensteuer Arbeitnehmer 0, Kirchensteuer Ehegatte 0.
- Alle übrigen Felder bleiben unverändert.

## 6. Tipp-Helfer

- Läuft auf dem lokalen PC, sendet Tastatureingaben in das RDP-Fenster. Keine Installation auf dem Server.
- Holt den Datensatz mit Status „bereit für L1" aus dem ATS.
- Arbeitet in getrennten Schritten, jeweils per Knopfdruck: Hauptmaske, Tarif, Arbeitszeiten, Sozialversicherung, Steuerkarte.
- Speichert nie selbst. Der Mitarbeiter kontrolliert und speichert.
- Abbruch jederzeit per Taste.

## 7. Prüfungen im ATS vor der Übergabe

- Alle Pflichtfelder aus Abschnitt 3 und 5 vorhanden.
- Prüfziffern: IBAN, SV-Nummer, Steuer-ID.
- Aufenthaltsdaten vorhanden und nicht abgelaufen, wenn Staatsangehörigkeit weder deutsch noch EU.
- Dublettenhinweis: gleicher Name und gleiches Geburtsdatum bereits als „in L1 angelegt".

## 8. Offen

1. Tastaturtest in L1: Folgt Tab der sichtbaren Feldreihenfolge? Nehmen Schlüsselfelder einen getippten Code an?
2. Screenshots der Dialoge Tarif und Arbeitszeiten; was muss bei Standard-Wochenstunden eingegeben werden?
3. Was macht der Knopf „Neu mit Bewerbung"? Möglicher eingebauter Importweg.
4. Wie wird „Neu mit Vorgaben" per Tastatur bedient, und wie heißen die Vorgaben exakt?
5. Gilt die EU-Ausnahme bei den Aufenthaltsfeldern auch für EWR-Staaten und die Schweiz?
6. Sind Zwischenablage und Tastatureingaben in der RDP-Sitzung uneingeschränkt möglich?
7. Anfrage an IT Risch bzw. den L1-Hersteller, ob ein Personalstamm-Import lizenziert ist.
