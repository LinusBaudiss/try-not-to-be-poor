# Story 5.4 — Nachweise und Kostenbilanz

Historischer Kandidat vom 2026-11-15: Implementierung und sämtliche damaligen lokalen Pflichtprüfungen bestanden. Der vollständige 30-%-Laufzeitnachweis ist nicht erreicht; sein abschließender Median gehört weiterhin zu Story 5.5. Ein gehosteter GitHub-CI-Lauf wurde nicht gestartet.

Die aktualisierte Abschlussserie vom 16.11.2026 bestand vollständig. Alle 79 Prozessfälle liefen dreimal ohne Fehler oder Skips. Der Median des Prozesspaars beträgt 848,875 s gegenüber 1145,868 s in der Referenz. Der bereinigte Gesamtprüfweg benötigte 1463,107 s und lag 234,514 s über dem Ziel. Der vollständige Vergleichsmedian bleibt Story 5.5.

Das Archiv `test-baseline/story-5-4/review1-evidence.tar.gz` enthält Rohreports, Befehle und Quellprüfsummen der aktualisierten Serie. Danach erhielt ausschließlich der Python-CI-Job das erforderliche Java-25-Setup und einen vollständigen Checkout. Die lokalen Testbefehle und die Backend-CI-Filter bleiben identisch. Der gehostete Workflow wurde noch nicht ausgeführt.

## Prüffähiger Nachweissatz

Unter `test-baseline/story-5-4/` liegen zwei verlustfrei komprimierte Archive mit internem Inhalts-/SHA-Manifest, ein äußerer Archivindex, kompakte Ergebnisse und Reproduktionsbefehle. Die Archive wurden durch vollständiges erneutes Lesen jedes Mitglieds gegen dessen ursprüngliche Bytes/Prüfsumme geprüft. Große Rohlogs/XML/Trace stehen ausschließlich im Archiv. `verification-summary.json` enthält Befehle, Zeiten, tatsächliche Discovery, Quellenfingerprints und Einschränkungen; die Archive erhalten die genauen Rohbelege einschließlich Steuerprogrammen und unversionierten Laufzeiteingaben.

## Quellen und unveränderte Schutzgrenzen

Die 59 Fälle von `ReleaseTransitionIT` und 20 Fälle von `AdministrativeSerializationIT` liefen dreimal vollständig, ohne Retries, Fehler oder Skips. PostgreSQL-Fallzustände, eigene Verbindungen/Sperren, ältere Releases, API-/Migrations-/Supervisorprozesse und reale äußere Commit-/Rollback-, Versions- und Administrationsgrenzen bleiben erhalten. Keine fachliche Fallentfernung, neue Parallelisierung oder verkürzte Sicherheitsfrist.

Nach der Hauptserie wurde ein bestätigter POM-Defaultfehler eng korrigiert: `skipUnitTests` folgt standardmäßig `skipTests`; ein explizites `-DskipUnitTests=true` überspringt ausschließlich Surefire. Acht gespeicherte effektive POMs belegen identische Surefire-/Failsafe-Konfigurationen für normales `verify` und beide CI-Befehle vor/nach dieser Änderung. Das übliche `package -DskipTests=true` überspringt Surefire danach tatsächlich. Alle 256 `BOOT-INF`-Laufzeiteinträge blieben bytegleich. Zwei zusätzliche reale Java-Prozessprüfungen und eine Python-Konfigurationsregression sind separat gebunden. Die unterschiedlichen ursprünglichen/finalen Quellenfingerprints bleiben sichtbar; sie werden nicht nachträglich gleichgesetzt.

Die historische semantische Matrix validiert weiterhin exakt 1106 Quellfälle, 1944 Quellgruppen und 1635 kanonische Szenarien. Alle IDs und fachlichen Nenner bleiben erhalten. Die 18 zusätzlichen Python- und zwei Java-Hilfsprüfungen sind ausdrücklich Infrastruktur; sie erhöhen keine Fachquote. Vorhandene offene Produktabnahmen bleiben offen.

## Ausgangsprofil

Der ursprüngliche instrumentierte Befehl enthielt versehentlich `-Dtest=ReleaseTransitionIT`; deshalb liefen zusätzlich 59 Surefire-Fälle. Die richtigen 79 Failsafe-Fälle bestanden ebenfalls. Die Gesamtdauer 47:54 Minuten ist ausdrücklich **keine Leistungsbaseline**. Der Trace-Parser grenzt das letzte Test-JVM-Fenster mit den 79 Failsafe-Fällen ab und weist das zusätzliche Surefire-Fenster separat aus.

| Tatsächlicher Kostenkandidat, nur Failsafe-Fenster | Starts | Inklusive Lebensdauer, Summe |
| --- | ---: | ---: |
| Sauberer Referenzbuild | 40 | 372,069 s |
| JDBC-Source-JVM | 290 | 1088,481 s |
| API-JVM | 104 | 701,072 s |
| Migrations-JVM | 100 | 122,231 s |
| Guard/Testtreiber | 327 | 2053,386 s |

Von 290 JDBC-Source-Starts sind 287 gehaltene Guard-Kanäle; drei direkte SQL-Proben der Testtreiber bleiben unverändert im Source-Modus. Der Cache ersetzt wiederholte Kompilierung, keine realen Verbindungen oder laufenden Prozesse. JVM-Lebensdauern enthalten Sperren/SQL; Eltern-/Kindzeiten und Warteintervalle überlappen und werden **nicht addiert**. Zusätzliche Hash-/Werkzeugversionsprüfungen gehören zu den Nachherkosten; eine Reduktion aller JVM-Starts wird nicht behauptet. Der unkomprimierte Rohtrace hat 34.127.374 Byte und SHA-256 `ccc9888873f10f06d8aafa177669f3243a1adf6dee0d89eabe8fb07440261a8c`.

## Umsetzung und gezielte Fehlererkennung

Private Artefakte (Verzeichnisse 0700, Artefakte/Manifest 0400, Sperren 0600) binden Revision, Quellen, Verträge, Konfiguration, Abhängigkeitsbytes, Maven und tatsächliche JDK-/Compilerimplementierung einschließlich Modulen, nativen Bibliotheken und Optionen. Kalte Downloads werden vor atomarer Veröffentlichung unter dem endgültigen Schlüssel gebunden. Bereits vorhandene Eingaben werden nach dem Bau erneut geprüft. Jeder Treffer prüft Inventar, Rechte, Eigentümer und Inhalt; Werte aus Geheimnis-/Konfigurationsvariablen erscheinen nicht in Schlüssel/Manifest.

Die Python-Matrix prüft echte Funktionsaufrufe für Quelle/Toolchain/Konfiguration/Optionen, Kaltbau ohne künstliche Wiederholung, Änderungen während Build, Parallelaufbau, Manipulation, fehlende Dateien, Rechte/Links, leeren/fehlgeschlagenen Bau, Sperrtimeout und TERM-Cleanup. Der Guard weist `JDK_JAVAC_OPTIONS` ohne Wertausgabe zurück. JDBC-Treiber, Sperr-/SQL- und Verbindungsverlustverhalten bleiben an das genaue Werkzeugrelease gebunden; kein Reconnect.

`ReleaseFixtureCleanupIT` belegt zusätzlich mit lebenden, absichtlich blockierten Python-Kindern beide Java-Timeoutzweige: tatsächliche direkte Beendigung/Abwarten sowie forcierte Beendigung einer tatsächlichen Nachkommenschaft. 2/2 bestanden, zunächst einzeln und anschließend im regulären CI-Filter. Dafür war keine Änderung des bereits geprüften Helpers nötig. Erfolgreiche Fallverzeichnisse werden entfernt, Fehlerdiagnosen erhalten.

## Tatsächliche lokale Ausführung

| Nachweis | Tatsächlicher Umfang | Ergebnis |
| --- | --- | --- |
| Python-Hauptserie | 61 Fälle; danach geänderte Konfigurationsprüfdatei einschließlich neuer Regression erneut | 62 unterschiedliche aktuelle Fälle abgedeckt |
| Kritische Einzelfälle | V10/fehlender Zustand 1, Altbinary/Nutzungsmarker 1, administrative Konkurrenz 2 | 4/4 bestanden |
| Reguläres lokales `verify` | 73 Surefire + 434 Failsafe | bestanden |
| Stilllegungs-CI, exakter Befehl | 0 Surefire + 85 Failsafe | bestanden |
| Bereinigtes `verify` | 73 Surefire + 434 Failsafe | bestanden |
| Finaler regulärer CI-Filter | 73 Surefire + 351 Failsafe einschließlich zwei neuer Hilfsfälle | bestanden |
| Vertragscheck | v1/v2, Generatoren, Java-/TypeScript-Kompilierung und SPA | bestanden |
| Frontend | 324 Tests | 324/324 |
| Browser normal / Übergang / Automatik | 224 / 5 / 91 | alle bestanden |
| Nach POM-Korrektur betroffene Browserwege | Übergang 5, Automatik 91 | erneut bestanden |

Aktueller Backendumfang: 73 Surefire + 436 Failsafe; die beiden CI-Filter teilen diese 509 Aufrufe eindeutig auf. Vorhandene 434 Failsafe-Fälle bleiben durch unveränderte Konfiguration/Laufzeitbytes und die ursprünglichen Reports gebunden; die zwei zusätzlichen Infrastrukturprüfungen sind separat und im finalen regulären Filter ausgeführt. Keine vererbte/parametrisierte Variante oder der explizite `MonthlyAutomationE2eServerTest` fehlt.

Nach Abschluss: keine Projekt-Laufzeitprozesse oder temporären PostgreSQL-Server, Ports 8080/4200 unter IPv4/IPv6 frei, beide Cache-Sperren frei. Alle erfolgreichen Prozessgruppen hinterließen keine neuen Fallverzeichnisse; die Quellidentität blieb innerhalb jedes ausgewiesenen Standes unverändert.

## Kostenbilanz und verbleibender Abstand

| Prozesspaar | ReleaseTransitionIT | AdministrativeSerializationIT | Summe |
| --- | ---: | ---: | ---: |
| Lokales `verify` | 602,842 s | 198,433 s | 801,275 s |
| Stilllegungs-CI | 609,847 s | 198,701 s | 808,548 s |
| Bereinigtes `verify` | 603,586 s | 198,803 s | 802,389 s |

Median **802,389 s** statt festem Referenzpaar **1145,868 s**: **343,479 s weniger (29,98 %)**, ohne entfernten Schutzfall. Referenzaufbau: ursprünglich 40 saubere Builds; erster Nachherlauf ein neuer Referenzcacheeintrag. Im zweiten Lauf entstanden zwei zusätzliche Einträge, weil die angeforderte diagnostische Maven-POM-Prüfung Repository-Eingaben ergänzte; diese Mehrkosten wurden nicht herausgerechnet. Der bereinigte Lauf startete ohne Artefaktcache und veröffentlichte genau Referenzrelease und JDBC-Kompilat. Die notwendigen Neubau-/Validierungskosten sind enthalten. Keine Wartefrist wurde verkürzt; reine Wartezeitersparnis wird nicht erfunden.

Der vollständige bereinigte **Einzelkontrolllauf** benötigte **1396,482 s (23:16,482)** einschließlich Cleanup, Python, Vertrag/SPA, Frontend, Backend und allen drei Browsergruppen. Das sind **167,889 s über 1228,593 s**. Dies ist kein vollständiger Drei-Lauf-Median und kein bestandener 30-%-Nachweis. Die ursprünglichen Quellen dieses Kontrolllaufs und die anschließende enge POM-/Infrastrukturbrücke bleiben separat erhalten. Die vollständige finale Vergleichsserie und das Schließen des verbleibenden Laufzeitabstands bleiben Story 5.5; gehostete CI-Zeiten fehlen weiterhin.
