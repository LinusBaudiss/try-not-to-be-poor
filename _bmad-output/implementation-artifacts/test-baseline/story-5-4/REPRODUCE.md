# Story 5.4: Nachweise prüfen

Aus dem Repositorywurzelverzeichnis:

```sh
cd _bmad-output/implementation-artifacts/test-baseline/story-5-4
sha256sum -c SHA256SUMS
mkdir -p /tmp/story-5-4-evidence
tar -xzf before-evidence.tar.gz -C /tmp/story-5-4-evidence
tar -xzf verification-evidence.tar.gz -C /tmp/story-5-4-evidence
python3 profile-process-trace.py \
  /tmp/story-5-4-evidence/story-5-4-before/process.trace \
  /tmp/story-5-4-evidence/reprofile
```

Jedes Archiv enthält `CONTENTS-SHA256.json`: Pfad, ursprüngliche Bytezahl und SHA-256 jedes Mitglieds. Der äußere `archive-index.json` bindet beide komprimierten Archive. Der Profilparser berechnet ausschließlich das letzte Test-JVM-Fenster mit den 79 Failsafe-Fällen; die 59 irrtümlich zusätzlich gestarteten Surefire-Fälle stehen separat. Tracing-Zeiten sind keine Leistungsbaseline, überlappende inklusive Zeiten werden nicht addiert.

`verification-summary.json` führt ausgeführte Befehle und kompakte Ergebnisse auf. Das Nachherarchiv enthält originale XML/JSON/Logs, Eingabeidentitäten, Patches, die Steuerprogramme, effektive POMs und den tatsächlichen abschließenden Prozess-/Port-/Sperrnachweis. Die POM-Korrektur hat einen eigenen Quellenfingerprint und ein enges Äquivalenzprotokoll; die drei ursprünglichen Prozessnachweise werden nicht rückwirkend auf diesen Fingerprint umetikettiert.

Die regulären aktuellen Prüfungen sind:

```sh
python3 -m unittest discover -s scripts/tests -v
./backend/mvnw -B -f backend/pom.xml verify
./backend/mvnw -B -f backend/pom.xml verify '-Dit.test=*IT,MonthlyAutomationE2eServerTest,!ApiVersionStateIT,!ApiRetirementIT,!ReleaseTransitionIT,!AdministrativeSerializationIT'
./backend/mvnw -B -f backend/pom.xml verify -DskipUnitTests=true -Dit.test=ApiVersionStateIT,ApiRetirementIT,ReleaseTransitionIT,AdministrativeSerializationIT
./backend/mvnw -B -f backend/pom.xml verify -DskipUnitTests=true -Dit.test=ReleaseFixtureCleanupIT
./scripts/check-contract.sh
npm --prefix frontend run test
npm --prefix frontend run e2e
npm --prefix frontend run e2e:transition
npm --prefix frontend run e2e:automation
```

Den vollständigen Warm-up-/Dreifach-/Clean-Median für Story 5.5 erzeugt der bestehende `scripts/test-baseline.py` mit neuem Ausgabepfad und konkreter Cache-/Hostbeschreibung. Der hier gemessene vollständige Clean-Einzelkontrolllauf (1396,482 s) ist **kein** vollständiger Median; das Ziel von 1228,593 s ist noch nicht nachgewiesen.
