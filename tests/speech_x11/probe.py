"""Observe real speech and a real X connection in a bounded test container."""

import asyncio
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading

from coinline_adsi import audio

REPORT = {'complete': False}

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def expected_digest(expected, path):
    value = expected['spdx_file_sha256'].get(path.lstrip('/'))
    if not isinstance(value, str) or not re.fullmatch('[0-9a-f]{64}', value) or set(value) == {'0'}:
        REPORT['input_failure'] = {'category': 'missing_or_invalid_sha256', 'path': path}
        raise ValueError('Required native file has no usable SHA-256 digest: ' + path)
    return value


def run(expected, observer):
    global REPORT
    assert not os.environ.get('LD_PRELOAD')
    assert not os.environ.get('DISPLAY') and not os.environ.get('XAUTHORITY')
    assert digest(audio.__file__) == expected['audio_source_sha256']
    executable = Path('/usr/bin/espeak-ng')
    resolved = shutil.which('espeak-ng')
    assert resolved and Path(resolved).resolve() == executable.resolve()
    paths = {executable.resolve()}
    dependencies = subprocess.check_output(['ldd', str(executable)], text=True)
    for line in dependencies.splitlines():
        for word in line.split():
            if word.startswith('/'):
                paths.add(Path(word).resolve())
    actual = {str(path): digest(path) for path in sorted(paths)}
    for path, value in actual.items():
        assert expected_digest(expected, path) == value, path

    result = {'complete': False, 'candidate_sha256': expected['candidate_sha256'],
              'collector_image': expected['image'], 'execution_image': expected.get('execution_image'),
              'fixture_image_is_final_candidate': expected.get('execution_image') == expected['image'],
              'observer_sha256': digest(observer), 'actual_dependency_file_sha256': actual,
              'resolved_speech_executable': str(Path(resolved).resolve()),
              'audio_source_sha256': digest(audio.__file__), 'speech': []}
    REPORT = result
    log_root = Path(tempfile.mkdtemp(prefix='coinline-speech-log-'))
    texts = ('Weather information is available.', 'Balance twelve dollars and fifty cents.',
             '--path=/tmp/example <speak>Literal input</speak>')
    for index, text in enumerate(texts):
        plain = asyncio.run(audio.speech(text))
        log = log_root / ('speech-' + str(index) + '.log')
        os.environ['LD_PRELOAD'] = observer
        os.environ['SPEECH_OBSERVER_LOG'] = str(log)
        try:
            observed = asyncio.run(audio.speech(text))
        finally:
            del os.environ['LD_PRELOAD']
            del os.environ['SPEECH_OBSERVER_LOG']
        events = log.read_text().splitlines()
        unix_paths = [bytes.fromhex(item.split(' ', 1)[1]).rstrip(b'\0').decode()
                      for item in events if item.startswith('unix ')]
        assert events[0] == 'loaded 1' and 'lookup_failed 1' not in events
        assert not any(item.startswith('XOpenDisplay ') for item in events), events
        assert all(item == 'connect 1' for item in events if item.startswith('connect ')), events
        assert unix_paths and set(unix_paths) == {'/var/run/pulse/native'}, unix_paths
        assert events.count('connect_result -1') == len(unix_paths)
        assert events.count('connect_errno 2') == len(unix_paths), events
        assert observed == plain and len(plain) % 2 == 0 and len(plain) > 0
        assert any(value[0] for value in struct.iter_unpack('<h', plain))
        objects = {}
        for item in events:
            if item.startswith('object /'):
                path = Path(item.split(' ', 1)[1]).resolve()
                if path == Path(observer).resolve():
                    continue
                objects[str(path)] = digest(path)
                assert expected_digest(expected, str(path)) == objects[str(path)], str(path)
        assert any(Path(path).name.startswith('libX11.so.') for path in objects)
        result['speech'].append({'pcm_bytes': len(plain), 'pcm_sha256': hashlib.sha256(plain).hexdigest(),
                                 'instrumented_pcm_matches_unobserved': True,
                                 'loaded_object_file_sha256': objects,
                                 'unix_paths': unix_paths, 'events': events})

    log = log_root / 'x-positive.log'
    listener = socket.socket()
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(('127.0.0.1', 6093))
    listener.listen(1)
    listener.settimeout(5)
    received, errors = [], []

    def accept():
        try:
            connection, _ = listener.accept()
            with connection:
                connection.settimeout(3)
                received.append(connection.recv(4096))
        except Exception as error:
            errors.append(type(error).__name__)
        finally:
            listener.close()

    thread = threading.Thread(target=accept)
    thread.start()
    environment = {**os.environ, 'LD_PRELOAD': observer, 'SPEECH_OBSERVER_LOG': str(log)}
    control = '''import ctypes
ctypes.CDLL('libX11.so.6', mode=ctypes.RTLD_GLOBAL)
function = ctypes.CDLL(None).XOpenDisplay
function.argtypes = [ctypes.c_char_p]
function.restype = ctypes.c_void_p
assert function(b'127.0.0.1:93') is None
'''
    completed = subprocess.run([sys.executable, '-c', control], env=environment,
                               capture_output=True, timeout=6)
    thread.join(timeout=6)
    assert completed.returncode == 0 and not thread.is_alive() and not errors
    events = log.read_text().splitlines()
    assert events.count('XOpenDisplay 1') == 1 and 'connect 2' in events and not any('lookup_failed' in item for item in events)
    assert len(received) == 1 and len(received[0]) >= 12
    result['positive_x_connection'] = {'events': events, 'setup_bytes_received': len(received[0]),
                                       'real_xlib_and_tcp_connection': True}

    display_log = log_root / 'speech-display.log'
    display_listener = socket.socket()
    display_listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    display_listener.bind(('127.0.0.1', 6094))
    display_listener.listen(1)
    display_listener.settimeout(3)
    display_received, display_errors = [], []

    def accept_display():
        try:
            connection, _ = display_listener.accept()
            with connection:
                connection.settimeout(2)
                display_received.append(connection.recv(4096))
        except TimeoutError:
            pass
        except Exception as error:
            display_errors.append(type(error).__name__)
        finally:
            display_listener.close()

    display_thread = threading.Thread(target=accept_display)
    display_thread.start()
    os.environ.update(DISPLAY='127.0.0.1:94', LD_PRELOAD=observer,
                      SPEECH_OBSERVER_LOG=str(display_log))
    try:
        display_pcm = asyncio.run(audio.speech(texts[0]))
    finally:
        for name in ('DISPLAY', 'LD_PRELOAD', 'SPEECH_OBSERVER_LOG'):
            del os.environ[name]
    display_thread.join(timeout=4)
    assert not display_thread.is_alive() and not display_errors
    display_events = display_log.read_text().splitlines()
    assert display_events[0] == 'loaded 1' and 'lookup_failed 1' not in display_events
    assert len(display_pcm) > 0 and any(value[0] for value in struct.iter_unpack('<h', display_pcm))
    result['changed_display_speech'] = {'events': display_events,
                                        'setup_bytes_received': [len(item) for item in display_received],
                                        'pcm_bytes': len(display_pcm),
                                        'pcm_sha256': hashlib.sha256(display_pcm).hexdigest(),
                                        'changed_profile_only': True}
    result['complete'] = True
    scope = ('Actual running candidate caller observation; unreviewed overlays are not covered.'
             if result['fixture_image_is_final_candidate'] else
             'Matched speech/dependency fixture only; final candidate profile is not asserted.')
    result['limitations'] = [scope,
                             'Bounded caller observations and positive instrumentation control, not a CVE repair or general libX11 absence.',
                             'No native, physical, audibility or distribution approval.']
    return result


if __name__ == '__main__':
    try:
        result = run(json.loads(Path(sys.argv[1]).read_text()), sys.argv[2])
    except Exception as error:
        REPORT['error_type'] = type(error).__name__
        print(json.dumps(REPORT, indent=2))
        raise
    print(json.dumps(result, indent=2))
