package de.linus.tnbp.versions;

import static org.assertj.core.api.Assertions.*;
import static de.linus.tnbp.versions.ReleaseTransitionIT.*;
import java.nio.file.*;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

/** Infrastructure only: exercise actual timeout teardown, outside financial scenario counts. */
class ReleaseFixtureCleanupIT {
    @TempDir(cleanup=org.junit.jupiter.api.io.CleanupMode.ON_SUCCESS) Path folder;

    @Test void cleanupBearbeitetWeitereKinderTrotzVorherigerFehler() throws Exception {
        var first = org.mockito.Mockito.mock(Process.class);
        var second = org.mockito.Mockito.mock(Process.class);
        var firstFailure = new IllegalStateException("Erster Bereinigungsfehler");
        var secondFailure = new IllegalStateException("Zweiter Bereinigungsfehler");
        org.mockito.Mockito.when(first.isAlive()).thenReturn(true);
        org.mockito.Mockito.when(second.isAlive()).thenReturn(true);
        org.mockito.Mockito.when(first.descendants()).thenThrow(firstFailure);
        org.mockito.Mockito.when(second.descendants()).thenThrow(secondFailure);
        Path ready = folder.resolve("last-child-ready");
        var last = new ProcessBuilder("python3", "-c",
            "import pathlib,sys,time; pathlib.Path(sys.argv[1]).touch(); time.sleep(60)", ready.toString()).start();
        try {
            await(() -> Files.exists(ready));
            assertThatThrownBy(() -> terminateChildren(java.util.List.of(first, second, last)))
                .isSameAs(firstFailure).satisfies(failure -> assertThat(failure.getSuppressed()).containsExactly(secondFailure));
            assertThat(last.isAlive()).isFalse();
            assertThat(last.waitFor(1, TimeUnit.SECONDS)).isTrue();
        } finally { if (last.isAlive()) terminate(last); }
    }

    @Test void timeoutBeendetUndReaptDasAbsichtlichBlockierteKind() throws Exception {
        Path ready = folder.resolve("ready");
        var child = new ProcessBuilder("python3", "-c",
            "import pathlib,sys,time; pathlib.Path(sys.argv[1]).touch(); time.sleep(60)", ready.toString()).start();
        try {
            await(() -> Files.exists(ready));
            assertThat(child.isAlive()).isTrue();
            assertThat(completed(child, 0)).isFalse();
            assertThat(child.isAlive()).isFalse();
            assertThat(child.waitFor(1, TimeUnit.SECONDS)).isTrue();
            assertThat(child.exitValue()).isNotZero();
        } finally {
            if (child.isAlive()) terminate(child);
        }
    }

    @Test void timeoutBeendetAuchDieTatsaechlicheNachkommenschaft() throws Exception {
        Path ready = folder.resolve("descendant.pid");
        String script = """
            import os,pathlib,signal,subprocess,sys,time
            signal.signal(signal.SIGCHLD, signal.SIG_IGN)
            code="import os,pathlib,signal,sys,time; signal.signal(signal.SIGTERM,signal.SIG_IGN); pathlib.Path(sys.argv[1]).write_text(str(os.getpid())); time.sleep(60)"
            subprocess.Popen([sys.executable,'-c',code,sys.argv[1]])
            time.sleep(60)
            """;
        var child = new ProcessBuilder("python3", "-c", script, ready.toString()).start();
        ProcessHandle descendant = null;
        try {
            await(() -> Files.exists(ready) && fileHasPid(ready));
            descendant = ProcessHandle.of(Long.parseLong(Files.readString(ready))).orElseThrow();
            assertThat(descendant.isAlive()).isTrue();
            assertThat(child.descendants().map(ProcessHandle::pid).toList()).contains(descendant.pid());
            assertThat(completed(child, 0)).isFalse();
            assertThat(child.isAlive()).isFalse();
            assertThat(child.waitFor(1, TimeUnit.SECONDS)).isTrue();
            assertThat(active(descendant)).isFalse();
        } finally {
            if (child.isAlive()) terminate(child);
            if (descendant != null && active(descendant)) descendant.destroyForcibly();
        }
    }

    static boolean fileHasPid(Path path) {
        try { return !Files.readString(path).isBlank(); }
        catch (java.io.IOException failure) { return false; }
    }
    static boolean active(ProcessHandle process) {
        if (!process.isAlive()) return false;
        long pid = process.pid();
        try {
            String stat = Files.readString(Path.of("/proc/" + pid + "/stat"));
            return !stat.substring(stat.lastIndexOf(')') + 2).startsWith("Z ");
        } catch (NoSuchFileException ended) { return false; }
        catch (java.io.IOException failure) { throw new IllegalStateException(failure); }
    }
}
