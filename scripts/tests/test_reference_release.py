from pathlib import Path
import io
import ctypes
import fcntl
import os
import signal
import time
import shutil
import subprocess
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
REFERENCE = '607db4ab33cd83bc90949d5b88a9cfd37aeed42b'
TREE = '750ce7764a0e9c997ff9e724f84001d9125b8168'

class ReferenceReleaseTest(unittest.TestCase):
    def fixture(self, folder):
        (folder / 'scripts').mkdir()
        shutil.copy(ROOT / 'scripts/build-reference-release.sh', folder / 'scripts/build-reference-release.sh')
        shutil.copy(ROOT / 'scripts/release_artifacts.py', folder / 'scripts/release_artifacts.py')
        (folder / 'backend').mkdir()
        wrapper = folder / 'backend/mvnw'
        wrapper.write_text('#!/bin/sh\necho Maven-fixture\n')
        wrapper.chmod(0o755)
        source = folder / 'source.tar'
        with tarfile.open(source, 'w') as archive:
            for name, text, mode in [
                ('backend/pom.xml', '<project/>', 0o644),
                ('backend/mvnw', '''#!/usr/bin/env python3
import os, pathlib, shlex, signal, subprocess, sys, time
args = [*shlex.split(os.environ.get('MAVEN_ARGS', '')), *sys.argv[1:]]
def option(names, default):
 for index, arg in enumerate(args):
  for name in names:
   if arg == name: return args[index+1]
   if arg.startswith(name+'='): return arg[len(name)+1:]
 return default
home = pathlib.Path(os.environ['REFERENCE_MAVEN_HOME'])
settings = pathlib.Path(option(['-s', '--settings'], os.environ['REFERENCE_USER_SETTINGS']))
toolchains = pathlib.Path(option(['-t', '--toolchains'], os.environ['REFERENCE_USER_TOOLCHAINS']))
repository = option(['-Dmaven.repo.local'], os.environ['REFERENCE_EFFECTIVE_REPOSITORY'])
if settings.exists():
 import xml.etree.ElementTree as ET
 try:
  configured = ET.parse(settings).getroot().findtext('localRepository')
  if configured and not any(a.startswith('-Dmaven.repo.local=') for a in args): repository = configured
 except ET.ParseError: pass
if '-X' in args:
 print('Apache Maven fixture')
 print('Maven home: '+str(home))
 print('Java version: fixture, runtime: '+os.environ['REFERENCE_JAVA_HOME'])
 for scope, kind, path in [('global','settings',home/'conf/settings.xml'), ('user','settings',settings),
                           ('global','toolchains',home/'conf/toolchains.xml'), ('user','toolchains',toolchains)]:
  print('[DEBUG] Reading '+scope+' '+kind+' from '+str(path))
 print('[DEBUG] Using local repository at '+repository)
 sys.exit(0)
assert 'clean' in args and 'package' in args
if os.environ.get('REFERENCE_BUILD_FAIL') == '1': sys.exit(17)
with open(os.environ['REFERENCE_BUILD_COUNTER'], 'a') as out: out.write('build\\n')
status = pathlib.Path(repository)/'.meta/resolver-status.properties'
status.parent.mkdir(parents=True, exist_ok=True); status.write_text(str(time.time_ns()))
if os.environ.get('REFERENCE_BUILD_DESCENDANT') == '1':
 signal.signal(signal.SIGTERM, signal.SIG_IGN)
 child = subprocess.Popen([sys.executable, '-c', 'import signal,time; signal.signal(signal.SIGTERM,signal.SIG_IGN); time.sleep(120)'])
 pathlib.Path(os.environ['REFERENCE_DESCENDANT_PID']).write_text(str(child.pid))
 pathlib.Path(os.environ['REFERENCE_PARENT_PID']).write_text(str(os.getpid()))
 while True: time.sleep(1)
if os.environ.get('REFERENCE_BUILD_ADD_DEPENDENCY') == '1':
 dependency = pathlib.Path(repository)/'downloaded/tool.jar'
 dependency.parent.mkdir(parents=True, exist_ok=True); dependency.write_text('downloaded-bytes')
if os.environ.get('REFERENCE_BUILD_MUTATE_CONTRACT'):
 pathlib.Path(os.environ['REFERENCE_BUILD_MUTATE_CONTRACT']).write_text('changed-during-build')
root = pathlib.Path(__file__).parent
(root/'target').mkdir(exist_ok=True)
(root/'target/tnbp-0.1.0-SNAPSHOT.jar').write_text('fresh-reference')
''', 0o755),
            ]:
                data = text.encode(); entry = tarfile.TarInfo(name); entry.mode = mode; entry.size = len(data)
                archive.addfile(entry, io.BytesIO(data))
        binaries = folder / 'bin'; binaries.mkdir()
        git = binaries / 'git'
        git.write_text('''#!/usr/bin/env python3
import os, shutil, sys
sys.argv = [sys.argv[0], *sys.argv[3:]] if sys.argv[1] == '-C' else sys.argv
if sys.argv[1] == 'rev-parse':
 print(os.environ.get("REFERENCE_HEAD", "REFERENCE") if sys.argv[-1] == "HEAD" else "REFERENCE" if sys.argv[-1].endswith('^{commit}') else "TREE")
elif sys.argv[1] == 'archive':
 destination=next(arg.split('=',1)[1] for arg in sys.argv if arg.startswith('--output='))
 shutil.copyfile(os.environ['REFERENCE_SOURCE_TAR'],destination)
else: raise SystemExit(9)
'''.replace('REFERENCE"', REFERENCE+'"').replace('TREE"', TREE+'"'))
        git.chmod(0o755)
        old = folder / '.cache' / ('reference-release-'+REFERENCE) / 'backend/target/tnbp-0.1.0-SNAPSHOT.jar'
        old.parent.mkdir(parents=True); old.write_text('unusable-old-cache')
        environment = os.environ.copy()
        environment.update(PATH=str(binaries)+os.pathsep+environment['PATH'], REFERENCE_SOURCE_TAR=str(source),
                           REFERENCE_BUILD_COUNTER=str(folder / 'build-count'), MAVEN_REPO_LOCAL=str(folder / 'repository'))
        distribution = folder / 'historical-maven'
        (distribution / 'conf').mkdir(parents=True)
        (distribution / 'lib').mkdir()
        (distribution / 'lib/maven.jar').write_bytes(b'historical distribution')
        (distribution / 'conf/settings.xml').write_text('<settings/>')
        (distribution / 'conf/toolchains.xml').write_text('<toolchains/>')
        environment.update(REFERENCE_MAVEN_HOME=str(distribution),
                           REFERENCE_USER_SETTINGS=str(folder / 'java-home/.m2/settings.xml'),
                           REFERENCE_USER_TOOLCHAINS=str(folder / 'java-home/.m2/toolchains.xml'),
                           REFERENCE_EFFECTIVE_REPOSITORY=str(folder / 'repository'),
                           REFERENCE_JAVA_HOME=str(Path(shutil.which('java')).resolve().parent.parent))
        return environment, old

    def test_identical_inputs_reuse_and_manipulated_artifact_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary); environment, old = self.fixture(folder)
            command = ['bash', str(folder / 'scripts/build-reference-release.sh')]
            first = subprocess.run(command, env=environment, text=True, capture_output=True)
            self.assertEqual(first.returncode, 0, first.stderr)
            jar = Path(first.stdout.strip())
            self.assertEqual(jar.read_text(), 'fresh-reference')
            second = subprocess.run(command, env=environment, text=True, capture_output=True)
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertEqual(second.stdout, first.stdout)
            jar.chmod(0o600); jar.write_text('modified-after-build'); jar.chmod(0o400)
            changed = subprocess.run(command, env=environment, text=True, capture_output=True)
            self.assertNotEqual(changed.returncode, 0)
            self.assertIn('checksum differs', changed.stderr)
            self.assertEqual(old.read_text(), 'unusable-old-cache')

    def test_maven_retry_timestamps_are_outputs_and_do_not_poison_cache(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary); environment, _ = self.fixture(folder)
            command = ['bash', str(folder / 'scripts/build-reference-release.sh')]
            first = subprocess.run(command, env=environment, text=True, capture_output=True)
            self.assertEqual(first.returncode, 0, first.stderr)
            status = folder / 'repository/.meta/resolver-status.properties'
            self.assertTrue(status.exists())
            status.write_text('Maven hat einen weiteren Aufloesungsversuch protokolliert')
            second = subprocess.run(command, env=environment, text=True, capture_output=True)
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertEqual(second.stdout, first.stdout)
            self.assertEqual((folder / 'build-count').read_text(), 'build\n')

    def test_failed_clean_build_never_returns_an_existing_cache(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder=Path(temporary); environment, old=self.fixture(folder)
            environment['REFERENCE_BUILD_FAIL']='1'
            result=subprocess.run(['bash',str(folder/'scripts/build-reference-release.sh')],env=environment,text=True,capture_output=True)
            self.assertNotEqual(result.returncode,0)
            self.assertNotIn(str(old),result.stdout)
            self.assertEqual(list((folder/'.cache').glob('reference-release-'+REFERENCE+'-*/backend/target/*.jar')),[])

    def test_cold_dependency_download_is_published_under_final_key_without_rebuild(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary); environment, _ = self.fixture(folder)
            environment['REFERENCE_BUILD_ADD_DEPENDENCY'] = '1'
            command = ['bash', str(folder / 'scripts/build-reference-release.sh')]
            first = subprocess.run(command, env=environment, text=True, capture_output=True)
            self.assertEqual(first.returncode, 0, first.stderr)
            second = subprocess.run(command, env=environment, text=True, capture_output=True)
            self.assertEqual(second.returncode, 0, second.stderr)
            self.assertEqual(first.stdout, second.stdout)
            self.assertEqual((folder / 'build-count').read_text(), 'build\n')
            self.assertTrue((folder / 'repository/downloaded/tool.jar').exists())

    def test_contract_changed_during_build_never_publishes(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary); environment, _ = self.fixture(folder)
            contract = folder / 'api-contract/openapi.yaml'
            contract.parent.mkdir(); contract.write_text('before')
            environment['REFERENCE_BUILD_MUTATE_CONTRACT'] = str(contract)
            result = subprocess.run(['bash', str(folder / 'scripts/build-reference-release.sh')],
                                    env=environment, text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('inputs changed during build', result.stderr)
            self.assertEqual(list((folder / '.cache/release-artifacts').glob('*/manifest.json')), [])
            self.assertEqual(list((folder / '.cache/release-artifacts').glob('.building-*')), [])
            self.assertEqual(list((folder / '.cache/release-artifacts').glob('reference-build-*')), [])

    def test_reference_function_invalidates_changed_revision_contract_configuration_and_dependency(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary); environment, _ = self.fixture(folder)
            contract = folder / 'api-contract/openapi.yaml'
            contract.parent.mkdir(); contract.write_text('contract-one')
            settings = folder / 'java-home/.m2/settings.xml'
            settings.parent.mkdir(parents=True); settings.write_text('<settings/>')
            environment['MAVEN_USER_HOME'] = str(settings.parent)
            dependency = folder / 'repository/tool.jar'
            dependency.parent.mkdir(); dependency.write_bytes(b'first dependency')
            command = ['bash', str(folder / 'scripts/build-reference-release.sh')]
            def artifact():
                result = subprocess.run(command, env=environment, text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                return result.stdout.strip()
            previous = artifact()
            for path in (contract, settings, dependency):
                path.write_bytes(path.read_bytes() + (b'<!--changed-->' if path == settings else b'changed'))
                current = artifact()
                self.assertNotEqual(current, previous)
                self.assertEqual(artifact(), current)
                previous = current
            environment['REFERENCE_HEAD'] = 'another-revision'
            current = artifact(); self.assertNotEqual(current, previous); previous = current
            environment['MAVEN_OPTS'] = '-Xmx128m'
            self.assertNotEqual(artifact(), previous)

    def test_historical_wrapper_and_distribution_are_bound_instead_of_checkout_wrapper(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary); environment, _ = self.fixture(folder)
            command = ['bash', str(folder / 'scripts/build-reference-release.sh')]
            def artifact():
                result = subprocess.run(command, env=environment, text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                return result.stdout.strip()
            original = artifact()
            # This wrapper must never execute: only the pinned archive is authoritative.
            (folder / 'backend/mvnw').write_text('#!/bin/sh\nexit 97\n')
            self.assertEqual(artifact(), original)
            distribution = folder / 'historical-maven/lib/maven.jar'
            distribution.write_bytes(b'changed historical distribution, same version and path')
            changed = artifact()
            self.assertNotEqual(changed, original)
            self.assertEqual(artifact(), changed)
            archive = folder / 'source.tar'
            with tarfile.open(archive) as source:
                entries = [(entry, source.extractfile(entry).read()) for entry in source.getmembers()]
            with tarfile.open(archive, 'w') as output:
                for entry, data in entries:
                    if entry.name == 'backend/mvnw': data += b'\n# changed pinned wrapper bytes\n'
                    entry.size = len(data); output.addfile(entry, io.BytesIO(data))
            self.assertNotEqual(artifact(), changed)

    def test_effective_settings_toolchains_and_repository_bytes_at_unchanged_paths(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary); environment, _ = self.fixture(folder)
            # Wrapper download home differs from the Java user's settings location.
            environment['MAVEN_USER_HOME'] = str(folder / 'wrapper-download-home')
            environment.pop('MAVEN_REPO_LOCAL')
            settings = folder / 'alternate-settings.xml'
            toolchains = folder / 'alternate-toolchains.xml'
            repository = folder / 'actual-repository'
            repository.mkdir()
            dependency = repository / 'artifact.jar'; dependency.write_text('dependency-before')
            settings.write_text('<settings><localRepository>'+str(repository)+'</localRepository></settings>')
            toolchains.write_text('<toolchains/>')
            environment['MAVEN_ARGS'] = '-s '+str(settings)+' -t '+str(toolchains)
            command = ['bash', str(folder / 'scripts/build-reference-release.sh')]
            def artifact():
                result = subprocess.run(command, env=environment, text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                return result.stdout.strip()
            previous = artifact()
            for path in (settings, toolchains, dependency, folder / 'historical-maven/conf/settings.xml'):
                with self.subTest(path=path.name):
                    path.write_text(path.read_text() + ('<!--different content-->' if path.suffix == '.xml' else 'different content'))
                    current = artifact()
                    self.assertNotEqual(current, previous)
                    self.assertEqual(artifact(), current)
                    previous = current
            # Metadata and nonstandard artifact extensions also affect resolution.
            (repository / 'artifact.module').write_text('repository metadata')
            self.assertNotEqual(artifact(), previous)

    def test_interrupted_reference_build_kills_descendants_cleans_staging_and_unlocks(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary); environment, _ = self.fixture(folder)
            parent_pid = folder / 'maven.pid'; descendant_pid = folder / 'descendant.pid'
            environment.update(REFERENCE_BUILD_DESCENDANT='1', REFERENCE_PARENT_PID=str(parent_pid),
                               REFERENCE_DESCENDANT_PID=str(descendant_pid))
            command = ['bash', str(folder / 'scripts/build-reference-release.sh')]
            # Adopt/reap the intentionally orphaned grandchild, including on hosts
            # whose PID 1 does not reap. The build itself still receives real TERM.
            libc = ctypes.CDLL(None, use_errno=True)
            previous = ctypes.c_int()
            self.assertEqual(libc.prctl(37, ctypes.byref(previous), 0, 0, 0), 0)
            self.assertEqual(libc.prctl(36, 1, 0, 0, 0), 0)
            self.addCleanup(lambda: libc.prctl(36, previous.value, 0, 0, 0))
            process = subprocess.Popen(command, env=environment, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            pids = []
            try:
                deadline = time.monotonic() + 15
                while not parent_pid.exists():
                    self.assertIsNone(process.poll())
                    if time.monotonic() > deadline: self.fail('Reference fixture did not start its Maven process tree')
                    time.sleep(.025)
                pids = [int(path.read_text()) for path in (parent_pid, descendant_pid)]
                process.terminate()
                stdout, stderr = process.communicate(timeout=15)
                self.assertEqual(process.returncode, 130, stderr)
                self.assertEqual(stdout, '')
                for pid in pids:
                    deadline = time.monotonic() + 5
                    while Path('/proc/'+str(pid)+'/stat').exists():
                        state = Path('/proc/'+str(pid)+'/stat').read_text().split(') ',1)[1][0]
                        if state == 'Z': break  # terminated; the host's reaper owns this orphan
                        if time.monotonic() > deadline: self.fail('Reference build descendant is still executing')
                        time.sleep(.025)
                cache = folder / '.cache/release-artifacts'
                self.assertEqual(list(cache.glob('*/manifest.json')), [])
                self.assertEqual(list(cache.glob('.building-*')), [])
                self.assertEqual(list(cache.glob('reference-build-*')), [])
                for lock in cache.glob('*.lock'):
                    with lock.open('r+') as descriptor:
                        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                environment['REFERENCE_BUILD_DESCENDANT'] = '0'
                # Same cache and lock identities: a successful rebuild proves lock release.
                result = subprocess.run(command, env=environment, text=True, capture_output=True, timeout=20)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(Path(result.stdout.strip()).read_text(), 'fresh-reference')
            finally:
                if process.poll() is None: process.kill(); process.communicate()
                for pid in pids:
                    try: os.kill(pid, signal.SIGKILL)
                    except ProcessLookupError: pass
                    try: os.waitpid(pid, 0)
                    except ChildProcessError: pass

    def test_real_historical_maven_reports_java_home_configuration_and_effective_repository(self):
        import sys
        from unittest.mock import patch
        sys.path.insert(0, str(ROOT / 'scripts'))
        import release_artifacts as artifacts
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            wrapper = folder / 'backend/mvnw'; wrapper.parent.mkdir()
            wrapper.write_bytes(subprocess.check_output(['git', '-C', str(ROOT), 'show', REFERENCE+':backend/mvnw']))
            wrapper.chmod(0o755)
            properties = wrapper.parent / '.mvn/wrapper/maven-wrapper.properties'
            properties.parent.mkdir(parents=True)
            properties.write_bytes(subprocess.check_output(['git', '-C', str(ROOT), 'show', REFERENCE+':backend/.mvn/wrapper/maven-wrapper.properties']))
            pom = wrapper.parent / 'pom.xml'
            pom.write_text('<project><modelVersion>4.0.0</modelVersion><groupId>fixture</groupId><artifactId>context</artifactId><version>1</version></project>')
            user_home = folder / 'actual-java-home'; (user_home / '.m2').mkdir(parents=True)
            repository = folder / 'effective-repository'; repository.mkdir()
            settings = folder / 'alternative-settings.xml'
            settings.write_text('<settings><localRepository>'+str(repository)+'</localRepository></settings>')
            toolchains = folder / 'alternative-toolchains.xml'; toolchains.write_text('<toolchains/>')
            wrapper_home = os.environ.get('MAVEN_USER_HOME', str(Path.home() / '.m2'))
            environment = {'MAVEN_USER_HOME': wrapper_home, 'MAVEN_ARGS': '-s '+str(settings)+' -t '+str(toolchains),
                           'MAVEN_OPTS': '-Duser.home='+str(user_home)}
            with patch.dict(os.environ, environment):
                command = [str(wrapper), '-B', '--offline', '-f', str(pom)]
                first = artifacts.maven_context(command, folder)
                self.assertEqual(first['repository'], str(repository))
                self.assertEqual(first['configuration']['user-settings']['path'], str(settings))
                self.assertEqual(first['configuration']['user-toolchains']['path'], str(toolchains))
                settings.write_text(settings.read_text()+'<!--same path, different bytes-->')
                toolchains.write_text(toolchains.read_text()+'<!--same path, different bytes-->')
                (repository / 'dependency.jar').write_bytes(b'actual repository dependency')
                second = artifacts.maven_context(command, folder)
                self.assertNotEqual(first['configuration'], second['configuration'])
                self.assertNotEqual(first['dependencies'], second['dependencies'])
                # Without -s/-t the real Java user.home, not MAVEN_USER_HOME, wins.
                with patch.dict(os.environ, {'MAVEN_ARGS': '', 'MAVEN_OPTS': '-Duser.home='+str(user_home)+' -Dmaven.repo.local='+str(repository)}):
                    defaults = artifacts.maven_context(command, folder)
                self.assertEqual(defaults['configuration']['user-settings']['path'], str(user_home / '.m2/settings.xml'))
                self.assertEqual(defaults['configuration']['user-toolchains']['path'], str(user_home / '.m2/toolchains.xml'))
                self.assertEqual(defaults['repository'], str(repository))

    def test_relative_configuration_and_repository_keep_project_working_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary); environment, _ = self.fixture(folder)
            (folder / 'settings.xml').write_text('<settings/>')
            (folder / 'toolchains.xml').write_text('<toolchains/>')
            environment.update(MAVEN_ARGS='-s settings.xml -t toolchains.xml', MAVEN_REPO_LOCAL='relative-repository')
            (folder / 'relative-repository').mkdir()
            dependency = folder / 'relative-repository/artifact.jar'; dependency.write_text('before')
            command = ['bash', str(folder / 'scripts/build-reference-release.sh')]
            def artifact():
                result = subprocess.run(command, env=environment, text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                return result.stdout.strip()
            first = artifact()
            self.assertEqual(artifact(), first)
            for path in (folder / 'settings.xml', folder / 'toolchains.xml', dependency):
                path.write_text(path.read_text()+('<!--changed-->' if path.suffix == '.xml' else 'changed'))
                changed = artifact()
                self.assertNotEqual(changed, first)
                first = changed
