---
title: '5.4 Teure Integrationsprüfungen auf ihren Schutzzweck konzentrieren'
type: 'refactor'
created: '2026-11-15'
status: 'done'
route: 'dispatch'
story_key: '5-4-teure-integrationsprüfungen-auf-ihren-schutzzweck-konzentrie'
review_loop_iteration: 1
baseline_commit: 'b814d5323eb9d64256f18ab0a1ba77d02a1bac00'
context:
  - '_bmad-output/implementation-artifacts/epic-5-context.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

Story 5.4 senkt wiederholte Aufbaukosten der teuren Integrationsprüfungen bei gleicher Absicherung. Zuerst werden die tatsächlichen Kosten des Prozesspaares vermessen, dann unveränderliche Buildartefakte geprüft wiederverwendet und doppelte CI-Ausführung beseitigt. Alle acht Abnahmen der Story in `epics.md` bleiben verbindlich.

## Boundaries & Constraints

**Immer:** Echte PostgreSQL-, RLS-, Migrations-, äußere Commit-/Rollback-, Konkurrenz-, Versions- und Browsernachweise erhalten. Jeder Fall stellt seinen fachlichen Zustand unabhängig her. Bestehende Sicherheitsfristen und kryptografische Parameter erhalten. Erfolge erst nach tatsächlichem Abschluss bestätigen; Ressourcen auch bei Fehler/Timeout bereinigen.

**Ausgeschlossen:** Neue Produktfunktionen, Vertrags-/Schemaänderungen, Framework-Upgrades, Veröffentlichung und GitHub-Abgleich. Keine Wiederverwendung von Konten, Datenbankzustand, Zertifikaten, Nutzungsmarkern, Verbindungen oder laufenden Prozessen. Keine pauschalen Retries, abgeschwächten Assertions oder zusätzliche Parallelisierung als Beschleunigungsnachweis. Fallentfernungen sind nicht vorgesehen; sie erfordern andernfalls einzeln bestandene Ersatz- und Grenznachweise vor Entfernung.

## I/O & Edge-Case Matrix

| Zustand | Erwartung |
| --- | --- |
| Identische gültige Buildinputs | Unverändertes geprüftes Artefakt wiederverwenden; neue Fallzustände und Prozesse |
| Revision, Quelle, Vertrag, Konfiguration, Werkzeug oder Optionen geändert | Cache ungültig; benötigtes Artefakt neu bauen |
| Fehlendes/manipuliertes Artefakt, unsichere Rechte oder Symlink | Kein ungeprüfter Treffer; sicher neu bauen oder mit Diagnose abbrechen |
| Baufehler, Abbruch oder konkurrierender Aufbau | Kein unvollständiges Artefakt veröffentlichen; begrenzte Wartezeit und Cleanup |
| Guard-/JDBC-Neustart | Eigene reale Verbindung und DB-Sperre; kein Reconnect bei Verbindungsverlust |
| Isolierter, wiederholter oder bereinigter Prüflauf | Gleiche Schutzfälle; keine verbliebenen Prozesse, Sperren oder Testdaten |

</frozen-after-approval>

## Code Map

- `scripts/build-reference-release.sh`, `scripts/tests/test_reference_release.py`: bislang stets saubere Extraktion und Neubau des gepinnten Altcommits; bestehender Manipulationsschutz muss erhalten bleiben.
- `scripts/api-release.py` (`Guard.database_channel`, `lock`, `sql`), `scripts/ApiReleaseDatabase.java`: Source-Launch je Guard-Sperrphase, danach persistente JDBC-Verbindung; ausschließlich Kompilataufbau ändern.
- `backend/src/test/java/de/linus/tnbp/versions/{ReleaseTransitionIT,AdministrativeSerializationIT}.java`: `oldRelease`, `Running`, `Child`; reale Lebenszyklen und fehlersichere Bereinigung.
- `backend/src/test/java/de/linus/tnbp/versions/VersionDatabase.java`: frische Datenbank je Fall; erhalten. Finanz-/Monatsfixtures und v1/v2-Matrizen ebenfalls erhalten.
- `backend/pom.xml`, `.github/workflows/ci.yml`: doppelte Surefire-Ausführung; explizit Failsafe zugeordneter `MonthlyAutomationE2eServerTest` fehlt in beiden CI-Filtern.
- `_bmad-output/implementation-artifacts/test-baseline/`: Referenzmedian 1755,133 s, davon Prozesspaar 1145,868 s; stabile Szenariozuordnung und Messwerkzeug `scripts/test-baseline.py` weiterverwenden.

## Tasks & Acceptance

**Ausführung in Abhängigkeitsreihenfolge:**
- [x] `_bmad-output/implementation-artifacts/story-5-4-testnachweise.md`, `backend/src/test/java/de/linus/tnbp/versions/ReleaseTransitionIT.java` — Vorherstand/Quellhashes sichern; tatsächliche Altbuilds, Guard-/JVM-Starts und Wartezeiten getrennt profilieren; inklusive Zeiten nicht additiv umdeuten.
- [x] `scripts/build-reference-release.sh`, neue `scripts/release_artifacts.py`, `scripts/tests/{test_reference_release,test_release_artifacts}.py` — private, inhaltsgeprüfte und atomar veröffentlichte Artefakte mit vollständigem Eingabeschlüssel bereitstellen; Matrix einschließlich Parallelaufbau, Manipulation und Baufehler prüfen. Keine Geheimnisse in Schlüsseln/Logs. Tatsächlich ausgeführten gepinnten Wrapper, effektive Settings/Toolchains (auch alternative Dateien) und tatsächliches Repository einschließlich inhaltlicher Änderung bei gleichen Pfaden explizit binden; bestehende Maven-Optionen erhalten.
- [x] `scripts/api-release.py`, `scripts/tests/test_release_artifacts.py` — denselben unveränderten JDBC-Helfer kompiliert starten; Quelle, tatsächliche Java-/Compilerwerkzeuge und Optionen binden. JDBC-Treiber weiterhin aus exakt geprüftem Werkzeugrelease; Sperr-/SQL-/Parentdeath-Verhalten erhalten.
- [x] `backend/src/test/java/de/linus/tnbp/versions/{ReleaseTransitionIT,AdministrativeSerializationIT}.java` — validiertes Altartefakt nutzen; Kindprozesse nach Timeout beenden und abwarten; erfolgreiche temporäre Extraktionen/Fallverzeichnisse bereinigen, Fehlerdiagnosen erhalten; nach erstem Cleanupfehler alle weiteren registrierten Kinder ebenfalls bearbeiten und Fehler gesammelt melden. Regression in `ReleaseFixtureCleanupIT.java` ergänzen.
- [x] `backend/pom.xml`, `.github/workflows/ci.yml`, `scripts/tests/test_test_baseline.py` — ausschließlich Surefire im zweiten Backendjob auslassen; Cleanup-Test explizit regulär zuordnen. Tatsächliche Discovery beider Jobs und lokaler Standardbefehle vollständig abgleichen.
- [x] `_bmad-output/implementation-artifacts/test-baseline/{reviewed-scenario-manifest.json,source-matrix.csv,semantic-summary.json}`, `README.md`, `scripts/test-baseline.py` — betroffene Quellen/Zuordnungen aktualisieren; Cachegültigkeit und bereinigten Prüfweg dokumentieren; keine IDs/Nenner umdeuten. Messpfad nur bei erforderlicher Anpassung ändern.
- [x] `_bmad-output/implementation-artifacts/story-5-4-testnachweise.md` — aktuelle Rohbelege mit Quellbindung, dreifache Wiederholung, Einzelfälle, Cleanup, gezielte Fehlererkennung und Kostenbilanz konsolidieren.

- [x] `scripts/tests/test_reference_release.py` — laufenden echten Fixture-Build mit hartnäckiger Nachkommenschaft unterbrechen; Beendigung, Abwarten, entfernte Stagingverzeichnisse, fehlende Veröffentlichung und erneut freie Sperre prüfen.

**Abnahme:**
- Angenommen gültige Ersatzaufbauten, wenn alle Pflichtgruppen laufen, dann bleiben sämtliche realen Schutzfälle und eindeutige Ausführungszuordnungen erhalten (AC-1–6).
- Angenommen veränderte Prozessgruppen, wenn sie dreimal sowie kritische Fälle einzeln und nach Bereinigung laufen, dann bestehen sie ohne Retries und Ressourcenreste; kontrollierte Cache-/Cleanupfehler werden erkannt (AC-5/7).
- Angenommen erfolgreiche vergleichbare Messungen, wenn vorher/nachher ausgewertet wird, dann sind eingesparte Builds/Starts/Fälle/Warteeffekte getrennt belegt und der verbleibende Abstand zu höchstens 1228,593 s vollständigem Median ehrlich ausgewiesen (AC-8). Der abschließende Epic-Nachweis bleibt Story 5.5.

## Implementation Notes

2026-11-15: Der begonnene instrumentierte Ausgangslauf ist vollständig erfolgreich: 79 Prozessfälle, keine Fehler/Skips; Rohlog und XML unter `test-baseline/story-5-4-before/`, strace-Rohdaten unter `/tmp/story-5-4-before-process.trace` (33 MB). Gesamtdauer 47:54 Minuten unter strace; ausdrücklich keine uninstrumentierte Leistungsbaseline. Ursprüngliche Quellhashes liegen daneben. Noch keine Implementierungsänderungen. Der ursprüngliche Prozess ist beendet; die alte Tool-Session ist nicht mehr erreichbar.

2026-11-15, Abschluss der Implementierungsphase: Alle lokalen Pflichtgruppen und drei vollständige 79er-Prozessausführungen bestanden. Finale Ergebnisse, Quelldelta der engen Maven-Defaultkorrektur, zwei zusätzliche reale Timeout-/Nachkommenschaftsprüfungen sowie Verlustfreiarchive mit SHA-/Inhaltsmanifesten stehen in `story-5-4-testnachweise.md` und `test-baseline/story-5-4/`. Prozesspaar-Median 802,389 s; vollständiger Clean-Einzelkontrolllauf 1396,482 s, 167,889 s über Ziel. Kein vollständiger Drei-Lauf-Median oder gehosteter CI-Lauf behauptet; diese Nachweispunkte bleiben offen. Der ursprüngliche lose Vorher-Nachweissatz ist nach vollständiger Byte-/Hash-Rückprüfung im Archiv erhalten.

## Spec Change Log

2026-11-15, Reviewloop 1: B1–B4/E1 zeigen, dass die bisherige Aufgabe „vollständiger Eingabeschlüssel“ den tatsächlich ausgeführten historischen Maven-Buildkontext nicht konkret genug abgrenzte. Nicht eingefrorene Aufgaben nachgeschärft: tatsächlichen historischen Wrapper samt Distribution, effektive Settings/Toolchains einschließlich Alternativdateien und das tatsächlich verwendete lokale Repository vor Cacheentscheidung sowie nach Neubau binden. Ein Änderungstest muss bei gleicher Pfadangabe geänderte Dateiinhalte und tatsächliche Repository-/Distributionsbytes erkennen; keine stillen Änderungen bisheriger Buildoptionen. Bekannter Fehlerzustand: gültig erscheinender Treffer aus falschem/ungehashtem Buildkontext.

KEEP: Sämtliche bestehenden 79 realen Prozessfälle, Guard-/JDBC-Verbindungslaufzeit, Rechte-/Hash-/Atomaritätsmodell, Quell-/Toolchainbindung, CI-Partition und Maven-Skip-Alias sowie tatsächliche Abbruchbereinigung erhalten. Gültiger Code-Vorstand liegt verlustfrei unter `/tmp/story54-keep-code.tar` (Dateihashes `/tmp/story54-keep-code-sha256.json`); nach Rücknahme diesen Stand als Ausgangsbasis wiederherstellen und ausschließlich die bestätigten Lücken korrigieren. Tar enthält Code/README, keine Spec/Matrix/Nachweisarchive. Die vorhandenen Laufarchive bleiben historische kandidatbezogene Nachweise; neue Quellen und nachweislich betroffene Prüfungen getrennt binden, alte Fingerprints nicht umetikettieren. Auch B7/E2 und V1/B9 bei der Wiederableitung schließen: alle registrierten Kinder trotz einzelner Cleanupfehler bearbeiten und Referenzbauabbruch mit tatsächlicher Nachkommenschaft prüfen.


## Review Triage Log

| Befund | Urteil | Evidenz / Route |
| --- | --- | --- |
| B1 Maven-Wrapperhome als Settingshome | medium | Wrapperzeilen 145–146 und Maven-Dokumentation unterscheiden `MAVEN_USER_HOME` vom tatsächlichen Java-Userhome. Der aktuelle Schlüssel liest bei abweichendem Wrapperhome falsche Settings. bad_spec. |
| B2 Tatsächliches Repository abweichend | medium | CLI ohne explizites `MAVEN_REPO_LOCAL` kann Settings-/Maven-Optionen verwenden; der Schlüssel hasht dagegen ausschließlich den geratenen Standardpfad. Tatsächlich gelesene Abhängigkeiten bleiben dann ungebunden. bad_spec. |
| B3 Aktueller statt historischer Wrapper | medium | `build_inputs` startet den Checkout-Wrapper, gebaut wird mit dem ausgepackten gepinnten Wrapper. Bei abweichender Wrapperkonfiguration können Distribution und gehashte Implementierung auseinanderfallen. Tatsächlichen historischen Buildkontext binden. bad_spec. |
| B4 Inhalte alternativer Konfigurationsdateien fehlen | medium | Eigene Funktionsreproduktion mit unverändertem `MAVEN_ARGS=-s <Datei>`: nach Inhaltswechsel bleibt Cachepfad gleich und liefert `configuration-before` statt `configuration-after`. bad_spec. |
| B5 Inneres Buildlimit 110 statt äußerer 120 Sekunden | low | Seltene Builds nahe am bisherigen Gesamtlimit können früher scheitern. Die unveränderten äußeren 120 Sekunden umfassen zusätzliche Prüfung und begrenztes Cleanup; Produktionssicherheitsfristen sind unverändert. Eine isolierte Konstantenänderung koordiniert diese Budgets nicht sicher. Als seltene geringe Beeinträchtigung mit nichttrivialer Budgetkoordination verworfen. |
| B6 Bereits beendeter Elternprozess mit lebendem Kind | maybe-false | `completed` übernimmt hier das frühere Verhalten von `waitFor`; reale Guard-Kinder besitzen bereits eigene Containment-Nachweise. Kein konkreter betroffener Aufrufer mit verwaistem aktivem Kind nachgewiesen. Ein solcher Aufrufer/Abbruchpfad wäre zur Klärung nötig; möglicher mittlerer, vorbestehender Befund, defer derzeit wegen Loopback nicht verarbeitet. |
| B7 Erster Cleanupfehler überspringt weitere Kinder | medium | Neue `Running.close`-Schleife verlässt beim ersten von `terminate` vorgesehenen Timeout/InterruptedException die Iteration; weitere registrierte lebende Prozesse werden nicht bearbeitet. Direkte best-effort-Aggregation erforderlich. patch, durch Loopback zunächst überholt. |
| B8 SIGCHLD-Ignore verdeckt normalen Elternprozess | maybe-false | Eigene reale Probe mit gewöhnlichem Python-Elternprozess lief dreimal ohne Signalsonderbehandlung: Eltern und Nachkommen beendet, kein Timeout. Der behauptete Zombie-Timeout bleibt unbestätigt; ein reproduzierbarer betroffener Host-/Reaperpfad würde ihn klären. Möglicher mittlerer Befund, defer derzeit wegen Loopback nicht verarbeitet. |
| B9 Kein unterbrochener Referenzbau mit Nachkommen geprüft | medium | Bestehender TERM-Test enthält nur einen schlafenden Python-Callback, keinen separaten Maven-Prozessbaum. Gleicher bestätigter Verifikationsmangel wie V1. patch, durch Loopback zunächst überholt. |
| B10 Cacheeinträge statt vollständiger Nachher-Prozesszähler | low | Vollständige Nachher-JVM-Zähler fehlen tatsächlich; der Bericht behauptet deren Einsparung aber ausdrücklich nicht. Unveränderte sequenzielle Aufrufer, Fail-fast ohne Retry und geprüfte eindeutige Cacheeinträge binden die belegte Artefaktwiederverwendung. Zusätzliche Telemetrie/Profilserie wäre mehr als eine direkte Korrektur; Verbesserung geringer Tragweite verworfen. |
| E1 Effektives Maven-Repository ungehasht | medium | Bestätigt dieselbe Pfadannahme wie B2. bad_spec. |
| E2 Cleanup stoppt nach erstem Fehler | medium | Bestätigt dieselbe neue Schleife wie B7. patch, durch Loopback zunächst überholt. |
| V1 Abbruch einer realen Referenzbau-Prozessgruppe ungeprüft | medium | Vorverifizierter Gap: Änderung von `killpg` auf `process.kill` würde den aktuellen generischen TERM-/Java-Tests entgehen und Nachkommen überleben lassen. Bestehende Referenzfixture gezielt um Unterbrechung eines echten Prozessbaums ergänzen. patch, durch Loopback zunächst überholt. |


## Verification

Python: `python3 -m unittest discover -s scripts/tests -v`; Backend: `./backend/mvnw -f backend/pom.xml verify`, beide CI-Filter und kritische Einzelfälle. Verändertes Prozesspaar dreimal mit echten PostgreSQL-/Prozesslebenszyklen ausführen. Zusätzlich bereinigter Lauf, `./scripts/check-contract.sh`, Frontend-Tests und alle drei bestehenden E2E-Befehle; Discovery und Matrix anhand tatsächlicher Reports prüfen. Setup-/Cachekosten einschließen; instrumentierte Profilzeiten separat ausweisen. Fehlende Nachweise bleiben offen.

Eigene Diff-/Matrixprüfung 2026-11-15: Gesamtdiff einschließlich neuer Dateien gesichert und Code-/Dokumentänderungen gelesen; generierte CSV unabhängig zellenweise gegen Basis verglichen (1106 identische IDs, ausschließlich Zeilen/CI-Zuordnung und expliziter Werkzeugersatz geändert). Beide Archive vollständig gegen alle 226 Inhaltsprüfsummen geprüft. Tatsächliche XMLs bestätigen dreimal 59+20 Fälle sowie zwei neue Cleanup-Fälle, ohne Fehler/Skips. Alle sechs Matrixzeilen besitzen bestandene direkte Cache-/Fehlerprüfungen oder erhaltene reale Prozess-/DB-Nachweise. Acht effektive POMs unabhängig verglichen; verify und CI unverändert, Standard-Skip korrigiert. Originale Browserreports bestätigen 224/5/91 ohne Skips, Fehler oder Flakiness; aktuelle ausführbare Quellbindungen stimmen. Alle sieben Aufgaben und Story-AC erfüllt; vollständiger Epic-Median und gehostete CI bleiben ausdrücklich offen.

Reviewloop 1 öffnet die zuvor geprüfte Implementierung wegen bestätigter Maven-Kontextbindung und Cleanup-Verifikation erneut. Der eingefrorene Intent bleibt unverändert; bisherige Erfolge sind historische Kandidatennachweise.

2026-11-16: Reviewloop 1: Python-Maven-Kontextbindung und echter Referenzbauabbruch ergänzt (67 Pythonfälle im ersten Nachlauf bestanden). Java-Cleanup bearbeitet nach Fehlern alle Kinder und erhält Primär-/Folgefehler; drei reale Cleanup-IT bestanden. Zusätzlich zuvor nicht reproduzierbaren Inventar-Refresh korrigiert: expliziter Quellalias, 27 ausdrücklich geprüfte neue Infrastrukturquellfälle ohne neue kanonische Zuordnung, aktuelle tatsächliche JUnit-Discovery, CI-Ausführungszuordnung und bewahrter Werkzeugersatzbeleg. Alle drei Inventar-/Semantikbefehle einschließlich 25 Regressionen bestanden; aktueller Bestand 1133 Quellfälle, 1944 Quellgruppen und unveränderte 1635 kanonische Einträge. Die Pipelinehelfer und neue Aliasregression sind nun ebenfalls Teil der Quellbindung. Erneute finale Gesamtnachweise stehen aus; ursprüngliche Kandidatenzeiten bleiben historisch.

2026-11-16: Der erneute Gesamtversuch wurde nach nachgewiesenem vorbestehendem UUID-Fehlalarm in MonthlySelectionIT geordnet abgebrochen; kein Leistungsnachweis. Eine eigene UUID enthielt zufällig 999. Die Prüfung unterscheidet nun strukturiert genau ein eigenes Ziel mit korrekter ID/Name/Fortschritt und fehlender fremder ID; legitimer eigener Text mit 999 erzwingt den vormals falschen Treffer deterministisch. Keine Produktlogik oder fachliche Szenario-ID geändert. Abbruch und Ressourcenfreiheit sind separat protokolliert. Das reale Referenzbuild-Prüfen deckte außerdem Mavens während des Baus veränderte resolver-status.properties auf: ausschließlich diese Retry-Ausgabe wird nicht als Eingabe behandelt, mit gezielter Regression; tatsächliche Abhängigkeits-/Konfigurationsbytes bleiben gebunden.

2026-11-16, Umfang eingefroren: Keine weitere optionale Cachehärtung. Verbleibende nicht geprüfte Maven-Umgebungsvarianten (etwa externe Launcher-/Compilerkonfiguration außerhalb der ermittelten Distribution, Settings/Toolchains und Repositorypfade) bleiben als Einschränkung dokumentiert, ohne zusätzlichen Code. Bestätigte Maven-Kontextkorrektur, Resolver-Status-Ausnahme, Java-Cleanup-Aggregation und zwei Selection-Testkorrekturen bleiben erhalten. Nun einmal 69 Pythonfälle und gezielte betroffene Prüfungen, danach eine neue vollständige quellengebundene Abschlussserie mit den drei erforderlichen Prozesswiederholungen. Weitere Änderungen nur bei tatsächlichem Prüffehler.

2026-11-16: Die gesamten 14 Selection-IT und 18 Sparziel-IT bestehen nach den bestätigten Testkorrekturen. Die Baseline bindet nun auch die ausdrücklich ausgeführten Python-Prüfhelfer im Artefaktverzeichnis; der bestehende Drift-Regressionstest prüft normale Skripte und diesen Helfer. Der enge Python-Nachlauf deckt diese Änderung ab. Keine weiteren optionalen Erweiterungen.

Abschluss am 29.11.2026: Aktualisierte lokale Serie vollständig bestanden und gegen die aktuellen Quellprüfsummen geprüft. B1–B4/E1 durch den tatsächlichen historischen Maven-Kontext korrigiert. B7/E2 durch Fehleraggregation und V1/B9 durch echten Abbruchtest mit Nachkommen geschlossen. Beim abschließenden CI-Abgleich fehlende Voraussetzungen des Python-Jobs (Java 25 und historische Revision) ergänzt. 28 gezielte Python-Prüfungen und semantische Validierung bestanden. Drei vollständige Ausführungen mit je 79 Prozessfällen. Median 848,875 s. Bereinigter Gesamtweg 1463,107 s. Zielabstand 234,514 s. Gehostete CI und vollständiger Vergleichsmedian bleiben offen.
