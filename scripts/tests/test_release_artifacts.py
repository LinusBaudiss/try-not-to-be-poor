from pathlib import Path
import importlib.util
import json
import multiprocessing
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import release_artifacts as artifacts


def competing_build(root, marker, ready):
    def build(stage):
        with open(marker, 'a') as output:
            output.write('build\n')
        ready.set()
        time.sleep(.15)
        (stage / 'result').write_text('complete')
    artifacts.cached_artifact(root, 'test', {'source': 'same'}, build)


def interrupted_cache_build(root, ready):
    def build(stage):
        (stage / 'partial').write_text('not published')
        ready.set()
        time.sleep(30)
    try:
        artifacts.cached_artifact(root, 'test', {'source': 'one'}, build)
    except InterruptedError:
        raise SystemExit(17)


class ReleaseArtifactsTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name) / 'cache'
        self.builds = 0

    def build(self, stage):
        self.builds += 1
        (stage / 'result').write_text('built')

    def cached(self, inputs=None, **kwargs):
        return artifacts.cached_artifact(self.root, 'test', inputs or {'source': 'one'}, self.build, **kwargs)

    def test_identical_inputs_reuse_verified_immutable_bytes(self):
        first = self.cached()
        self.assertEqual(self.cached(), first)
        self.assertEqual(self.builds, 1)
        self.assertEqual((first / 'result').stat().st_mode & 0o777, 0o400)
        self.assertEqual(first.stat().st_mode & 0o777, 0o700)
        self.assertNotIn('one', (first / 'manifest.json').read_text())

    def test_each_source_revision_contract_tool_configuration_or_option_change_invalidates(self):
        fields = ('source', 'revision', 'contract', 'java', 'javac', 'configuration', 'options')
        original = {field: 'one' for field in fields}
        paths = {self.cached(original)}
        for field in fields:
            paths.add(self.cached({**original, field: 'two'}))
        self.assertEqual(len(paths), len(fields) + 1)
        self.assertEqual(self.builds, len(fields) + 1)

    def test_modified_missing_extra_or_unsafe_entries_fail_closed(self):
        alterations = ('contents', 'missing', 'extra', 'permissions', 'symlink', 'manifest', 'hardlink')
        for alteration in alterations:
            with self.subTest(alteration=alteration), tempfile.TemporaryDirectory() as temporary:
                self.root = Path(temporary) / 'cache'
                folder = self.cached()
                result = folder / 'result'
                if alteration == 'contents': result.chmod(0o600); result.write_text('changed'); result.chmod(0o400)
                elif alteration == 'missing': result.unlink()
                elif alteration == 'extra': (folder / 'unexpected').touch()
                elif alteration == 'permissions': result.chmod(0o644)
                elif alteration == 'symlink': result.unlink(); result.symlink_to('/etc/passwd')
                elif alteration == 'manifest': (folder / 'manifest.json').chmod(0o600)
                elif alteration == 'hardlink': os.link(result, folder.parent / 'linked')
                with self.assertRaises((RuntimeError, FileNotFoundError)):
                    self.cached()

    def test_unsafe_root_lock_and_symlink_parent_are_rejected(self):
        self.root.mkdir(mode=0o755)
        with self.assertRaises(RuntimeError): self.cached()
        self.root.chmod(0o700)
        first = self.cached()
        lock = next(self.root.glob('*.lock'))
        lock.chmod(0o644)
        with self.assertRaises(RuntimeError): self.cached()
        alias = self.root.parent / 'alias'
        alias.symlink_to(self.root, target_is_directory=True)
        self.root = alias / 'nested'
        with self.assertRaises(RuntimeError): self.cached()

    def test_build_failure_never_publishes_partial_and_retry_rebuilds(self):
        def broken(stage):
            (stage / 'partial').write_text('incomplete')
            raise RuntimeError('synthetic build failure')
        with self.assertRaisesRegex(RuntimeError, 'synthetic'):
            artifacts.cached_artifact(self.root, 'test', {'source': 'one'}, broken)
        self.assertEqual(list(self.root.glob('.building-*')), [])
        self.assertEqual(list(self.root.glob('*/manifest.json')), [])
        self.assertEqual((self.cached() / 'result').read_text(), 'built')

    def test_parallel_callers_publish_one_complete_build(self):
        marker = self.root.parent / 'builds'
        ready = multiprocessing.Event()
        processes = [multiprocessing.Process(target=competing_build, args=(self.root, marker, ready)) for _ in range(3)]
        try:
            processes[0].start()
            self.assertTrue(ready.wait(3))
            for process in processes[1:]: process.start()
            for process in processes:
                process.join(5)
                self.assertEqual(process.exitcode, 0)
            self.assertEqual(marker.read_text(), 'build\n')
            self.assertEqual(list(self.root.glob('.building-*')), [])
        finally:
            for process in processes:
                if process.is_alive(): process.kill(); process.join()

    def test_lock_wait_is_bounded(self):
        marker = self.root.parent / 'builds'
        ready = multiprocessing.Event()
        process = multiprocessing.Process(target=competing_build, args=(self.root, marker, ready))
        process.start()
        try:
            self.assertTrue(ready.wait(3))
            with self.assertRaisesRegex(RuntimeError, 'Timed out'):
                artifacts.cached_artifact(self.root, 'test', {'source': 'same'}, self.build, timeout=.02)
        finally:
            process.join(5)
            if process.is_alive(): process.kill(); process.join()

    def test_real_jdbc_helper_compiles_reuses_and_starts_without_source_launcher(self):
        source = ROOT / 'scripts/ApiReleaseDatabase.java'
        classes = artifacts.jdbc_classes(self.root, source, 'java', 'javac')
        self.assertEqual(artifacts.jdbc_classes(self.root, source, 'java', 'javac'), classes)
        self.assertTrue((classes / 'ApiReleaseDatabase.class').is_file())
        process = subprocess.run(['java', '--class-path', str(classes), 'ApiReleaseDatabase'],
                                 capture_output=True, text=True, timeout=10)
        # Main was loaded and executed; the driver remains supplied by the exact tool release at runtime.
        self.assertNotEqual(process.returncode, 0)
        self.assertIn('ClassNotFoundException: org.postgresql.Driver', process.stderr)
        changed = self.root.parent / source.name
        changed.write_text(source.read_text() + '\n// different source input\n')
        self.assertNotEqual(artifacts.jdbc_classes(self.root, changed, 'java', 'javac'), classes)

    def fake_jdk(self):
        home = self.root.parent / 'jdk'
        (home / 'bin').mkdir(parents=True)
        (home / 'lib').mkdir()
        (home / 'conf').mkdir()
        (home / 'release').write_text('JAVA_VERSION=25')
        (home / 'lib/modules').write_text('compiler and runtime implementation')
        (home / 'conf/security.properties').write_text('configuration')
        java = home / 'bin/java'
        java.write_text('#!/bin/sh\necho unchanged-version\n')
        compiler = home / 'bin/javac'
        compiler.write_text('''#!/usr/bin/env python3
import pathlib,sys
if '--version' in sys.argv: print('unchanged-version')
else:
 output=pathlib.Path(sys.argv[sys.argv.index('-d')+1])
 (output/'ApiReleaseDatabase.class').write_bytes(b'fake compiled bytes')
''')
        java.chmod(0o755); compiler.chmod(0o755)
        source = self.root.parent / 'ApiReleaseDatabase.java'
        source.write_text('class ApiReleaseDatabase {}')
        return home, source, java, compiler

    def test_jdbc_function_invalidates_real_toolchain_configuration_environment_and_options(self):
        from unittest.mock import patch
        home, source, java, compiler = self.fake_jdk()
        def compile(): return artifacts.jdbc_classes(self.root, source, java, compiler)
        previous = compile()
        self.assertEqual(compile(), previous)
        for path in (home / 'lib/modules', home / 'release', home / 'conf/security.properties', java, compiler, source):
            with self.subTest(changed=str(path)):
                path.write_text(path.read_text() + '\n# changed bytes\n')
                current = compile()
                self.assertNotEqual(current, previous)
                self.assertEqual(compile(), current)
                previous = current
        with patch.dict(os.environ, {'JDK_JAVAC_OPTIONS': '-g:none'}):
            self.assertNotEqual(compile(), previous)
        with patch.object(artifacts, 'JDBC_COMPILER_OPTIONS', (*artifacts.JDBC_COMPILER_OPTIONS, '-g:none')):
            self.assertNotEqual(compile(), previous)

    def test_jdbc_failed_compilation_does_not_publish(self):
        home, source, java, compiler = self.fake_jdk()
        compiler.write_text('#!/bin/sh\n[ "$1" = --version ] && { echo same; exit 0; }\nexit 17\n')
        with self.assertRaises(subprocess.CalledProcessError):
            artifacts.jdbc_classes(self.root, source, java, compiler)
        self.assertEqual(list(self.root.glob('*/manifest.json')), [])
        self.assertEqual(list(self.root.glob('.building-*')), [])

    def test_sigterm_cleans_partial_build_and_releases_lock(self):
        ready = multiprocessing.Event()
        process = multiprocessing.Process(target=interrupted_cache_build, args=(self.root, ready))
        process.start()
        try:
            self.assertTrue(ready.wait(3))
            process.terminate()
            process.join(3)
            self.assertEqual(process.exitcode, 17)
            self.assertEqual(list(self.root.glob('.building-*')), [])
            self.assertEqual(list(self.root.glob('*/manifest.json')), [])
            self.assertEqual((self.cached() / 'result').read_text(), 'built')
        finally:
            if process.is_alive(): process.kill(); process.join()

    def test_wrong_owner_and_unsafe_builder_outputs_are_rejected(self):
        from unittest.mock import patch
        self.cached()
        with patch.object(artifacts.os, 'getuid', return_value=os.getuid() + 1):
            with self.assertRaises(RuntimeError): self.cached()
        def symlink(stage): (stage / 'result').symlink_to('/etc/passwd')
        with self.assertRaises(RuntimeError):
            artifacts.cached_artifact(self.root, 'test', {'source': 'symlink-builder'}, symlink)
        with self.assertRaisesRegex(RuntimeError, 'no artifact'):
            artifacts.cached_artifact(self.root, 'test', {'source': 'empty-builder'}, lambda stage: None)

    def test_guard_rejects_ambient_compiler_options_without_exposing_values(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        specification = importlib.util.spec_from_file_location('release_guard_options', ROOT / 'scripts/api-release.py')
        guard = importlib.util.module_from_spec(specification)
        specification.loader.exec_module(guard)
        release = self.root.parent / 'tool.jar'
        release.write_bytes(b'fixture release')
        arguments = SimpleNamespace(state_dir=str(self.root.parent / 'state'), release=str(release), tool_release=None)
        with patch.dict(os.environ, {'JDK_JAVAC_OPTIONS': 'private-compiler-option-value'}):
            with self.assertRaises(RuntimeError) as raised:
                guard.Guard(arguments)
        self.assertIn('JDK_JAVAC_OPTIONS', str(raised.exception))
        self.assertNotIn('private-compiler-option-value', str(raised.exception))
