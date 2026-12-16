"""Verify the final archive with NVDA's parser and execute its bundled worker."""
import json
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / 'addon/globalPlugins/bookAudio'
sys.path.insert(0, str(PLUGIN))
import worker
archive = ROOT / 'dist/bookAudio-0.1.10.nvda-addon'
with tempfile.TemporaryDirectory(prefix='bookAudio-packed-', dir=os.environ.get('TMPDIR')) as temp:
    temp = Path(temp)
    worker.bootstrap({'nvda': os.environ.get('BOOK_AUDIO_TEST_NVDA', 'C:/Program Files/NVDA'), 'config': str(temp / 'parser'), 'addons': []})
    import addonHandler
    bundle = addonHandler.AddonBundle(str(archive))
    assert bundle.manifest['name'] == 'bookAudio'
    assert bundle.manifest['version'] == '0.1.10'
    assert bundle.manifest.errors is None, bundle.manifest.errors
    unpacked = temp / 'unpacked'
    with zipfile.ZipFile(archive) as package:
        package.extractall(unpacked)
    target = unpacked / 'globalPlugins/bookAudio'
    txt = temp / 'packed.txt'
    txt.write_text('Глава 1\nПроверка пакета без изменения основной NVDA.', encoding='utf-8')
    fb2zip = temp / 'packed.fb2.zip'
    with zipfile.ZipFile(fb2zip, 'w', zipfile.ZIP_DEFLATED) as book:
        book.writestr('nested/book.fb2', '<FictionBook><body><section><title><p>Глава 1</p></title><p>Проверка архивной книги.</p></section></body></FictionBook>'.encode('utf-8'))
    addon_root = Path.home() / 'AppData/Roaming/nvda/addons'
    neural_addons = [str(path) for path in addon_root.glob('NeuralVoices*') if (path / 'manifest.ini').is_file()]
    rh_addons = [str(path) for path in addon_root.glob('RHVoice*') if (path / 'manifest.ini').is_file()]
    cases = [('sapi5', txt, []), ('sapi5_32', txt, []), ('oneCore', txt, []), ('NeuralVoices', fb2zip, neural_addons),
             ('RHVoice', txt, rh_addons)]
    import os
    fixture = os.environ.get('BOOK_AUDIO_NEWFON_FIXTURE')
    if fixture:
        staging = json.loads(Path(fixture).read_text(encoding='utf-8'))
        cases.append(('newfon', txt, [staging['stage']]))
    for driver, source, addons in cases:
        output = temp / ('output-' + driver)
        output.mkdir()
        payload = {'nvda': os.environ.get('BOOK_AUDIO_TEST_NVDA', 'C:/Program Files/NVDA'), 'config': str(temp / ('config-' + driver)), 'addons': addons,
                   'action': 'convert', 'driver': driver, 'voice': '', 'rate': 50, 'volume': 25,
                   'language': 'en' if driver == 'oneCore' else 'ru',
                   'files': [str(source)], 'output': str(output), 'separator': 'Глава'}
        request = temp / (driver + '.json')
        discovery = dict(payload, action='voices')
        request.write_text(json.dumps(discovery), encoding='utf-8')
        process = subprocess.run([str(target / 'runtime/python.exe'), str(target / 'worker.py'), str(request)], capture_output=True, timeout=90)
        assert process.returncode == 0, process.stdout.decode() + process.stderr.decode(errors='replace')
        discovery_events = [json.loads(line) for line in process.stdout.decode().splitlines() if line.startswith('{')]
        supported = discovery_events[-1]['supportsPauses']
        assert type(supported) is bool
        if driver == 'RHVoice':
            assert not supported, 'This negative-path fixture must not advertise BreakCommand'
        payload.update(commaPauseMs=80 if supported else 0, sentencePauseMs=120 if supported else 0)
        request.write_text(json.dumps(payload), encoding='utf-8')
        process = subprocess.run([str(target / 'runtime/python.exe'), str(target / 'worker.py'), str(request)], capture_output=True, timeout=90)
        assert process.returncode == 0, process.stdout.decode() + process.stderr.decode(errors='replace')
        events = [json.loads(line) for line in process.stdout.decode().splitlines() if line.startswith('{')]
        assert events[-1] == {'type': 'done', 'count': 1}, events
        if driver == 'oneCore':
            assert events[0]['message'].startswith('Reading file '), events
        mp3s = list(output.rglob('*.mp3'))
        assert len(mp3s) == 1 and mp3s[0].stat().st_size > 1000
        print(driver + ' + ' + source.suffix + ': extracted runtime MP3 PASS', flush=True)
        payload.update(action='probe', config=str(temp / ('probe-' + driver)))
        request.write_text(json.dumps(payload), encoding='utf-8')
        process = subprocess.run([str(target / 'runtime/python.exe'), str(target / 'worker.py'), str(request)], capture_output=True, timeout=90)
        assert process.returncode == 0, process.stdout.decode() + process.stderr.decode(errors='replace')
        events = [json.loads(line) for line in process.stdout.decode().splitlines() if line.startswith('{')]
        result = events[-1]
        assert result['type'] == 'compatibility' and result['status'] == 'verified', result
        assert result['volume'] == 25, result
        assert result['commaPauseMs'] == payload['commaPauseMs'], result
        assert result['sentencePauseMs'] == payload['sentencePauseMs'], result
        assert all(result[key] > 0 for key in ('frames', 'sampleRate', 'mp3Bytes')), result
        print(driver + ': extracted runtime voice probe PASS', flush=True)
        if not supported:
            payload['commaPauseMs'] = 100
            request.write_text(json.dumps(payload), encoding='utf-8')
            rejected = subprocess.run([str(target / 'runtime/python.exe'), str(target / 'worker.py'), str(request)], capture_output=True, timeout=90)
            assert rejected.returncode != 0, rejected.stdout.decode()
            rejection = [json.loads(line) for line in rejected.stdout.decode().splitlines() if line.startswith('{')][-1]
            assert rejection['type'] == 'error' and 'не поддерживает дополнительные паузы' in rejection['message'], rejection
            print(driver + ': extracted runtime unsupported-pause rejection PASS', flush=True)
    structured = temp / 'structured.fb2.zip'
    with zipfile.ZipFile(structured, 'w', zipfile.ZIP_DEFLATED) as book:
        book.writestr('nested/book.fb2', ('<FictionBook><description><title-info><annotation><p>Текст аннотации книги.</p></annotation>'
            '</title-info></description><body><section><title><p>Начало</p></title><p>Глава поселения встретил гостей.</p>'
            '</section><section><title><p>Продолжение</p></title><p>Вторая настоящая часть.</p></section></body></FictionBook>').encode('utf-8'))
    output = temp / 'output-structure'
    output.mkdir()
    payload = dict(nvda=os.environ.get('BOOK_AUDIO_TEST_NVDA', 'C:/Program Files/NVDA'), config=str(temp / 'config-structure'),
        addons=[], action='convert', driver='espeak', voice='', rate=50, volume=50, bitrate=96, language='ru',
        files=[str(structured)], output=str(output), separator='Глава', splitMode='auto', includeAnnotation=True)
    request = temp / 'structure.json'
    request.write_text(json.dumps(payload), encoding='utf-8')
    process = subprocess.run([str(target / 'runtime/python.exe'), str(target / 'worker.py'), str(request)], capture_output=True, timeout=90)
    assert process.returncode == 0, process.stdout.decode() + process.stderr.decode(errors='replace')
    files = sorted(output.rglob('*.mp3'))
    assert [file.name.split(' - ', 1)[1] for file in files] == ['Аннотация.mp3', 'Начало.mp3', 'Продолжение.mp3'], files
    assert all(file.stat().st_size > 1000 for file in files)
    print('FB2.ZIP structure + annotation + no narrative false boundary: extracted runtime PASS', flush=True)
    print('NVDA AddonBundle manifest + all extracted-runtime checks: PASS', flush=True)
