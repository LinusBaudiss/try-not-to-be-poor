#!/usr/bin/env python3
"""Private, content-verified immutable build artifacts; never caches runtime state."""
import contextlib
import fcntl
import hashlib
import json
import os
import re
import signal
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
import time
import threading


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_hash(path):
    with Path(path).open('rb') as source:
        return hashlib.file_digest(source, 'sha256').hexdigest()


def tool_identity(command, implementation_hashes=None):
    executable = Path(shutil.which(str(command)) or command).resolve(strict=True)
    version = subprocess.run([str(executable), '--version'], check=True,
                             capture_output=True, timeout=15).stdout
    home = executable.parent.parent
    implementation_hashes = {} if implementation_hashes is None else implementation_hashes
    if home not in implementation_hashes:
        paths = [home / 'release', home / 'lib/modules']
        for directory in (home / 'conf', home / 'lib'):
            paths.extend(path for path in directory.rglob('*')
                         if path.is_file() and (directory.name == 'conf' or path.suffix in ('.so', '.cfg', '.properties', '.jar')))
        implementation_hashes[home] = {str(path.relative_to(home)): file_hash(path)
                                       for path in sorted(set(paths)) if path.is_file()}
    return {'path_sha256': digest(os.fsencode(executable)), 'binary': file_hash(executable),
            'version': digest(version), 'implementation': implementation_hashes[home]}


def _safe(path, mode, directory=False):
    metadata = path.lstat()
    wanted = stat.S_ISDIR if directory else stat.S_ISREG
    if not wanted(metadata.st_mode) or metadata.st_uid != os.getuid() or stat.S_IMODE(metadata.st_mode) != mode:
        raise RuntimeError(f'Unsafe artifact cache entry: {path.name}')
    if not directory and metadata.st_nlink != 1:
        raise RuntimeError(f'Linked artifact cache entry: {path.name}')


def _directory(path):
    # Existing parents may be shared, but must never redirect cache operations.
    for parent in [*reversed(path.parents), path]:
        if parent.is_symlink():
            raise RuntimeError('Symlink in artifact cache path')
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    _safe(path, 0o700, directory=True)


def _validate(folder, inputs):
    _safe(folder, 0o700, directory=True)
    manifest = folder / 'manifest.json'
    _safe(manifest, 0o400)
    document = json.loads(manifest.read_text())
    if document.get('inputs') != inputs or not document.get('files'):
        raise RuntimeError('Artifact inputs or file inventory differ')
    expected = {'manifest.json'}
    for name, checksum in document['files'].items():
        if Path(name).name != name or name == 'manifest.json':
            raise RuntimeError('Invalid artifact inventory')
        path = folder / name
        _safe(path, 0o400)
        if file_hash(path) != checksum:
            raise RuntimeError('Artifact checksum differs')
        expected.add(name)
    if {path.name for path in folder.iterdir()} != expected:
        raise RuntimeError('Unexpected artifact cache contents')
    return folder


@contextlib.contextmanager
def interrupted_build():
    # Honor a caller's own lifecycle handler; make default TERM unwind temporary builds.
    def interrupted(signum, frame):
        raise InterruptedError('Artifact build interrupted')
    previous = None
    if threading.current_thread() is threading.main_thread() and signal.getsignal(signal.SIGTERM) == signal.SIG_DFL:
        previous = signal.signal(signal.SIGTERM, interrupted)
    try:
        yield
    finally:
        if previous is not None:
            signal.signal(signal.SIGTERM, previous)


@contextlib.contextmanager
def cache_lock(root, key, timeout):
    descriptor = os.open(root / (key + '.lock'), os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    try:
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.getuid() or stat.S_IMODE(metadata.st_mode) != 0o600 or metadata.st_nlink != 1:
            raise RuntimeError('Unsafe artifact lock')
        deadline = time.monotonic() + timeout
        while True:
            try:
                fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise RuntimeError('Timed out waiting for artifact build')
                time.sleep(.025)
        yield
    finally:
        os.close(descriptor)


def input_hash(inputs):
    return digest(json.dumps(inputs, sort_keys=True, separators=(',', ':')).encode())


def cached_artifact(root, kind, inputs, build, timeout=120):
    """Publish only complete builds. A builder can return validated final inputs after downloads."""
    if not kind.replace('-', '').isalnum():
        raise ValueError('Invalid artifact kind')
    root = Path(root).absolute()
    _directory(root)
    # Only hashes go into keys/manifests: inputs may include protected configuration.
    initial_hash = input_hash(inputs)
    key = kind + '-' + initial_hash
    with cache_lock(root, key, timeout):
        destination = root / key
        if destination.exists() or destination.is_symlink():
            return _validate(destination, initial_hash)
        with tempfile.TemporaryDirectory(prefix='.building-', dir=root) as temporary, interrupted_build():
            stage = Path(temporary)
            final_inputs = build(stage)
            final_hash = initial_hash if final_inputs is None else input_hash(final_inputs)
            final_key = kind + '-' + final_hash
            # Cold dependency resolution can complete the input set. Lock that final
            # key as well; never overwrite an already published concurrent result.
            final_lock = cache_lock(root, final_key, timeout) if final_key != key else contextlib.nullcontext()
            with final_lock:
                destination = root / final_key
                if destination.exists() or destination.is_symlink():
                    return _validate(destination, final_hash)
                files = {}
                for path in stage.iterdir():
                    metadata = path.lstat()
                    if not stat.S_ISREG(metadata.st_mode) or metadata.st_uid != os.getuid() or metadata.st_nlink != 1 or path.name == 'manifest.json':
                        raise RuntimeError('Builder returned unsafe artifact')
                    path.chmod(0o400)
                    with path.open('rb') as source:
                        os.fsync(source.fileno())
                    files[path.name] = file_hash(path)
                if not files:
                    raise RuntimeError('Builder returned no artifact')
                manifest = stage / 'manifest.json'
                with manifest.open('x') as output:
                    json.dump({'inputs': final_hash, 'files': files}, output, sort_keys=True)
                    output.flush(); os.fsync(output.fileno())
                manifest.chmod(0o400)
                _validate(stage, final_hash)
                stage_descriptor = os.open(stage, os.O_RDONLY | os.O_DIRECTORY)
                try:
                    os.fsync(stage_descriptor)
                finally:
                    os.close(stage_descriptor)
                os.rename(stage, destination)
                directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
                try:
                    os.fsync(directory)
                finally:
                    os.close(directory)
                return destination


JDBC_COMPILER_OPTIONS = ('-proc:none', '--class-path', '')
COMPILER_ENVIRONMENT = ('JDK_JAVAC_OPTIONS', 'JAVA_TOOL_OPTIONS', 'JDK_JAVA_OPTIONS',
                        '_JAVA_OPTIONS', 'CLASSPATH', 'JAVA_HOME', 'JDK_HOME',
                        'LANG', 'LC_ALL', 'LC_CTYPE', 'TZ', 'SOURCE_DATE_EPOCH',
                        'LD_LIBRARY_PATH', 'LD_PRELOAD')


def jdbc_classes(root, source, java, javac):
    source = Path(source)
    implementations = {}
    def identities():
        return {'source': file_hash(source), 'java': tool_identity(java, implementations),
                'javac': tool_identity(javac, implementations),
                'environment': {name: os.environ.get(name) for name in COMPILER_ENVIRONMENT},
                'options': [*JDBC_COMPILER_OPTIONS, '-d', '<stage>']}
    inputs = identities()
    def build(stage):
        process = subprocess.Popen([str(javac), *JDBC_COMPILER_OPTIONS, '-d', str(stage), str(source)],
                                   stdout=subprocess.DEVNULL)
        try:
            code = process.wait(timeout=60)
            if code:
                raise subprocess.CalledProcessError(code, 'javac')
        finally:
            if process.poll() is None:
                process.kill(); process.wait(timeout=10)
        implementations.clear()
        if identities() != inputs:
            raise RuntimeError('JDBC build inputs changed during compilation')
    return cached_artifact(root, 'jdbc-helper', inputs, build)


def _process(command, cwd, timeout, capture=False):
    """Every Maven invocation has its own bounded, reaped process group."""
    process = subprocess.Popen(command, cwd=cwd, start_new_session=True,
                               stdout=subprocess.PIPE if capture else __import__('sys').stderr,
                               stderr=subprocess.STDOUT if capture else __import__('sys').stderr)
    try:
        output, _ = process.communicate(timeout=timeout)
        if process.returncode:
            # Maven debug output may contain credentials from settings/properties.
            raise RuntimeError('Reference Maven context probe failed' if capture else 'Reference release build failed')
        return output
    finally:
        # Also kill descendants if their launcher already exited. The process group
        # is private to this invocation; no subsequent build can inherit it.
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait(timeout=10)


def _tree_bytes(directory, output_names=()):
    if any(path.is_symlink() and path.is_dir() for path in directory.rglob('*')):
        raise RuntimeError('Symlink directory in reference Maven inputs')
    return {str(path.relative_to(directory)): file_hash(path)
            for path in sorted(directory.rglob('*')) if path.is_file() and path.name not in output_names}


def maven_context(command, cwd):
    """Ask the *historical* Maven for effective paths, never infer Java user.home.

    validate has no executions in the pinned project's validate phase. Unlike
    --version it initializes settings, toolchains, and repository selection, with
    MAVEN_ARGS, MAVEN_OPTS and .mvn configuration applied by the real launcher.
    Debug output is captured privately and is never included in logs/manifests.
    """
    output = _process([*command, '-X', 'validate', '-Dmaven.test.skip=true'], cwd, 30, capture=True)
    text = re.sub(r'\x1b\[[0-9;]*m', '', output.decode(errors='replace'))
    def one(pattern):
        values = re.findall(pattern, text, re.MULTILINE)
        if len(values) != 1:
            raise RuntimeError('Cannot identify effective reference Maven context')
        path = Path(values[0])
        return (path if path.is_absolute() else Path(cwd) / path).resolve()
    distribution = one(r'^Maven home: (.+)$')
    repository = one(r'^\[DEBUG\] Using local repository at (.+)$')
    configuration = {}
    toolchains = []
    for scope in ('global', 'user'):
        for kind in ('settings', 'toolchains'):
            path = one(r'^\[DEBUG\] Reading ' + scope + ' ' + kind + r' from (.+)$')
            configuration[scope + '-' + kind] = {'path': str(path), 'bytes': file_hash(path) if path.exists() else None}
            if kind == 'toolchains' and path.exists():
                import xml.etree.ElementTree as ET
                for node in ET.parse(path).getroot().iter():
                    if node.tag.rsplit('}', 1)[-1] == 'jdkHome' and node.text:
                        home = Path(node.text.strip())
                        if not home.is_absolute() or '${' in str(home):
                            raise RuntimeError('Cannot identify configured reference toolchain')
                        toolchains.append(home)
    runtime = one(r'^Java version: .*, runtime: (.+)$')
    implementations = {}
    tools = {str(home): {tool: tool_identity(home / 'bin' / tool, implementations)
                         for tool in ('java', 'javac')}
             for home in {runtime, *toolchains}}
    return {'maven_files': _tree_bytes(distribution), 'maven_home': str(distribution),
            # Maven schreibt diese Retry-Zeitstempel selbst während der Auflösung.
            # Sie sind Ausgaben, keine Abhängigkeits-/Konfigurationseingaben.
            'repository': str(repository), 'dependencies': _tree_bytes(repository, {'resolver-status.properties'}),
            'configuration': configuration, 'tools': tools}


def reference_release(project):
    project = Path(project).resolve()
    reference = '607db4ab33cd83bc90949d5b88a9cfd37aeed42b'
    def git(*args):
        return subprocess.check_output(['git', '-C', str(project), *args]).strip().decode()
    if git('rev-parse', '--verify', reference + '^{commit}') != reference or git('rev-parse', reference + ':backend') != '750ce7764a0e9c997ff9e724f84001d9125b8168':
        raise RuntimeError('Reference release source identity differs')
    options = ['clean', 'package', '-Dmaven.test.skip=true']
    repository = os.environ.get('MAVEN_REPO_LOCAL')
    cache = Path(os.environ.get('RELEASE_ARTIFACT_CACHE', project / '.cache/release-artifacts'))
    _directory(cache)
    # Even a hit runs the pinned wrapper, in its own freshly extracted checkout.
    # Current-checkout wrapper/distribution settings cannot stand in for that one.
    with tempfile.TemporaryDirectory(prefix='reference-build-', dir=cache) as temporary, interrupted_build():
        source = Path(temporary)
        archive = source / 'source.tar'
        subprocess.run(['git', '-C', str(project), 'archive', '--format=tar',
                        '--output=' + str(archive), reference], check=True, timeout=30)
        subprocess.run(['tar', '-xf', str(archive), '-C', str(source)], check=True, timeout=30)
        archive.unlink()
        # Preserve the original script's project-root working directory, including
        # relative settings/toolchain/repository arguments supplied by the caller.
        command = [str(source / 'backend/mvnw'), '-B', '-f', str(source / 'backend/pom.xml')]
        if repository:
            command.append('-Dmaven.repo.local=' + repository)
        def build_inputs():
            return {'reference': reference, 'revision': git('rev-parse', 'HEAD'),
                    'builder': file_hash(__file__),
                    'wrapper': file_hash(source / 'backend/mvnw'),
                    'wrapper_configuration': _tree_bytes(source / 'backend/.mvn'),
                    'context': maven_context(command, project),
                    'environment': dict(os.environ), 'options': ['-B', *options],
                    'contracts': {str(path.relative_to(project)): file_hash(path)
                                  for path in sorted((project / 'api-contract').rglob('*.yaml'))}}
        inputs = build_inputs()
        def build(stage):
            _process([*command, *options], project, 110)
            final_inputs = build_inputs()
            before = {name: value for name, value in inputs.items() if name != 'context'}
            after = {name: value for name, value in final_inputs.items() if name != 'context'}
            before_context = {name: value for name, value in inputs['context'].items() if name != 'dependencies'}
            after_context = {name: value for name, value in final_inputs['context'].items() if name != 'dependencies'}
            if before != after or before_context != after_context or any(
                    final_inputs['context']['dependencies'].get(name) != checksum
                    for name, checksum in inputs['context']['dependencies'].items()):
                raise RuntimeError('Reference build inputs changed during build')
            shutil.copyfile(source / 'backend/target/tnbp-0.1.0-SNAPSHOT.jar', stage / 'reference.jar')
            return final_inputs
        return cached_artifact(cache, 'reference-release', inputs, build) / 'reference.jar'


if __name__ == '__main__':
    import sys
    def interrupted(signum, frame):
        raise KeyboardInterrupt
    for action in (signal.SIGTERM, signal.SIGINT):
        signal.signal(action, interrupted)
    try:
        print(reference_release(Path(sys.argv[1])))
    except KeyboardInterrupt:
        raise SystemExit(130)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as failure:
        print(str(failure), file=sys.stderr)
        raise SystemExit(1)
