# Finanz-Cockpit

Alle Konten, Depots, Krypto-Börsen und das Haus auf einen Blick, mit monatlicher Auswertung,
Spartipps und Investment-Hinweisen. **Nur lesend**: Das Tool kann technisch keine Überweisung,
keinen Trade und keine Auszahlung auslösen.

## Was woher kommt

| Quelle | Weg | Was |
|---|---|---|
| ING, Consorsbank, N26 (Giro, Gemeinschaftskonto, Tagesgeld) | PSD2-Kontoinformation über Enable Banking | Salden + Umsätze |
| ING-Depot, Consorsbank-Depot | FinTS/HBCI (PSD2 deckt keine Depots ab) | Bestände, Kurswerte, Einstand |
| Coinbase, KuCoin, Bitget | API-Schlüssel **nur mit Leserecht** (ccxt) | Guthaben, live in EUR bewertet |
| Bison | keine API vorhanden → Stückzahlen in `config.toml` | live in EUR bewertet |
| Haus, Darlehen | `config.toml` | Marktwert, Restschuld, Zinsbindung |

## So ist „nur lesen“ abgesichert

1. **Bankseitig:** PSD2-Kontoinformation (AIS) ist rechtlich und technisch von Zahlungen getrennt.
   Die Freigabe erlaubt nur Lesen und läuft nach spätestens 180 Tagen ab.
2. **Börsenseitig:** Ihr legt API-Schlüssel ausschließlich mit „View/Read“-Recht an.
3. **Im Code:** Jeder Client steckt in einem Lese-Schutz (`finanzen/readonly.py`), der nur
   Lese-Methoden durchlässt. Alles wie `create_order`, `withdraw`, `transfer` oder `sepa_transfer` wird blockiert.
   Die Tests prüfen das.
4. **PINs** werden nie gespeichert, sondern bei jedem FinTS-Abruf abgefragt.
5. **Daten** liegen nur lokal in `~/.finanzen` (Rechte 700/600). Nichts davon gehört ins Git.

## Installation (auf eurem Rechner)

```bash
git clone <dieses Repo> && cd boll-rea/finanzen
python3 -m pip install -e '.[alle]'     # Python ≥ 3.11
finanzen demo                           # Beispiel-Dashboard ansehen
finanzen einrichten                     # legt ~/.finanzen/config.toml + secrets.toml an
```

## Einmalige Einrichtung (ca. 30 Minuten)

1. **Enable Banking** (für ING, Consorsbank, N26): Konto auf enablebanking.com anlegen und eine
   Anwendung erstellen (für eigene Konten reicht „restricted production“). Die `.pem`-Datei nach
   `~/.finanzen/enablebanking.pem` legen, die Application-ID in `config.toml` eintragen und als
   Redirect `https://localhost/finanzen` angeben. Dann je Bank `finanzen verbinden ING`,
   `finanzen verbinden Consorsbank` und `finanzen verbinden N26` aufrufen und in der Banking-App bestätigen.
2. **FinTS für die Depots:** kostenlose Produkt-Registrierung bei der Deutschen Kreditwirtschaft
   (hbci-zka.de) beantragen, die Nummer als `[fints] produkt_id` eintragen und die Logins in `secrets.toml`.
3. **Krypto-Börsen:** In Coinbase, KuCoin und Bitget je einen API-Schlüssel **nur mit Leserecht**
   anlegen, am besten auf die eigene IP beschränkt, und in `secrets.toml` eintragen.
4. **Bison, Haus und Sparpläne** in `config.toml` eintragen.

## Monatlich

```bash
finanzen abrufen      # alles aktualisieren (fragt ggf. Depot-PIN / App-Freigabe ab)
finanzen dashboard    # öffnet das Dashboard im Browser
finanzen bericht      # Monatsbericht; die JSON-Datei für die Besprechung mit Claude hochladen
```

Der Export für Claude enthält keine IBANs, nur Summen, Kategorien, Abos und Positionen.

## Als App aufs Android-Handy

Die App läuft auf eurem Rechner. Das Handy erreicht sie über Tailscale, ein privates
verschlüsseltes Netz nur zwischen euren eigenen Geräten. Das funktioniert zu Hause und
unterwegs, und Tailscale liefert das HTTPS-Zertifikat, das Android für die Installation verlangt.

1. **Tailscale** auf dem Rechner und auf beiden Handys installieren (tailscale.com/download, Play Store)
   und überall mit demselben Konto anmelden. In der Tailscale-Verwaltung unter *DNS* „MagicDNS“
   und „HTTPS Certificates“ einschalten.
2. Auf dem Rechner:
   ```bash
   pip install -e '.[app]'
   finanzen app                      # läuft, bis Strg+C
   tailscale serve --bg 8765         # in einem zweiten Terminal, nur einmal nötig
   ```
3. Den angezeigten QR-Code mit dem Handy scannen, die Seite in **Chrome** öffnen und
   im Menü (⋮) **„App installieren“** wählen. Danach liegt „Finanzen“ als App auf dem Startbildschirm.

Ausprobieren ohne echte Daten: `finanzen app --demo`.

- Die Adresse enthält einen zufälligen Schlüssel (`~/.finanzen/app-schluessel`). Ohne ihn liefert der Server nichts.
  Zum Sperren alter Links die Datei löschen; beim nächsten Start entsteht ein neuer Schlüssel.
- Der Server nimmt nur Leseanfragen an. Er ruft keine Bank auf, sondern zeigt den Stand des letzten `finanzen abrufen`.
- Ohne Netz zeigt die App den zuletzt geladenen Stand.
- Damit die App immer erreichbar ist, muss der Rechner laufen. Ein Raspberry Pi oder Mini-PC eignet sich als Dauerlösung.
- `finanzen app --heimnetz` macht die App ohne Tailscale im WLAN erreichbar, aber nur per HTTP.
  Chrome legt dann nur eine Verknüpfung an statt einer installierten App.

## Grenzen

- Die Anbindungen an echte Banken sind nach den Schnittstellen-Dokumentationen gebaut.
  Gegen die echten Bankserver sind sie noch ungetestet, beim ersten Abruf also genau hinschauen.
- Staking- und Earn-Guthaben einiger Börsen werden nicht erfasst.
- Die Hinweise sind regelbasiert und allgemein, keine Anlageberatung.
