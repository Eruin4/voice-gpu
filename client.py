#!/usr/bin/python3
"""Dependency-free clients for the resident local speech models."""
import argparse
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import uuid
import wave

ROOT = Path(__file__).resolve().parent


def settings():
    return json.loads((ROOT / 'client.json').read_text())


def request(path, body=None, content_type='application/json', timeout=190):
    config = settings()
    req = urllib.request.Request(config['base_url'].rstrip('/')+path, data=body,
        headers={'Authorization': 'Bearer '+config['api_key'], 'Content-Type': content_type})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return response.read()
    except urllib.error.HTTPError as exc:
        detail = exc.read(2048).decode(errors='replace')
        raise RuntimeError(f'Local speech HTTP {exc.code}: {detail}') from None


def transcribe_chunk(path, language='ko', priority=0):
    boundary = 'voice-'+uuid.uuid4().hex
    parts = []
    for name, value in [('model',settings().get('stt_model','large-v3-turbo')), ('language',language),
                         ('response_format','verbose_json'), ('priority',str(priority))]:
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="audio.wav"\r\nContent-Type: audio/wav\r\n\r\n'.encode())
    parts.extend([Path(path).read_bytes(), f'\r\n--{boundary}--\r\n'.encode()])
    return json.loads(request('/v1/audio/transcriptions', b''.join(parts), 'multipart/form-data; boundary='+boundary))


def transcribe_file(path, language='ko', priority=0):
    # Thirty-second jobs let real-time requests run between lecture chunks.
    with tempfile.TemporaryDirectory(prefix='voice-gpu-') as tmp:
        pattern = str(Path(tmp)/'%05d.wav')
        process = subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-i',str(path),
            '-vn','-ac','1','-ar','16000','-c:a','pcm_s16le','-f','segment','-segment_time','30',
            '-reset_timestamps','1',pattern], capture_output=True, timeout=300)
        if process.returncode:
            raise RuntimeError('Audio conversion failed')
        chunks = sorted(Path(tmp).glob('*.wav'))
        if not chunks:
            raise RuntimeError('Audio contained no samples')
        segments, texts, offset = [], [], 0.0
        for chunk in chunks:
            result = transcribe_chunk(chunk, language, priority)
            texts.append(result['text'])
            for item in result['segments']:
                segments.append({**item, 'start': item['start']+offset, 'end':item['end']+offset})
            with wave.open(str(chunk)) as audio:
                offset += audio.getnframes()/audio.getframerate()
        return {'text':' '.join(t for t in texts if t).strip(), 'segments':segments,
                'duration':offset, 'model':result.get('model','large-v3-turbo'), 'language':language}


def synthesize(text, speed=1.0):
    config=settings()
    return request('/v1/audio/speech', json.dumps({'input':text,'model':config.get('tts_model','melo-ko'),
        'voice':config.get('tts_voice','KR'),
        'response_format':'wav','speed':speed},ensure_ascii=False).encode(), timeout=650)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command',required=True)
    commands.add_parser('health')
    wait = commands.add_parser('wait')
    wait.add_argument('--timeout',type=float,default=180)
    stt = commands.add_parser('stt')
    stt.add_argument('--input', required=True)
    stt.add_argument('--output-dir')
    stt.add_argument('--language', default='ko')
    stt.add_argument('--priority', type=int, default=0)
    stt.add_argument('--json',action='store_true')
    tts = commands.add_parser('tts')
    tts.add_argument('--input',required=True)
    tts.add_argument('--output',required=True)
    tts.add_argument('--speed',type=float,default=1.0)
    args = parser.parse_args()
    if args.command=='health':
        print(request('/health').decode())
    elif args.command=='wait':
        deadline=time.monotonic()+args.timeout
        while True:
            try:
                if json.loads(request('/health'))['ready']:
                    print('Both speech models are ready.');break
            except (OSError,RuntimeError):
                pass
            if time.monotonic()>=deadline:
                raise RuntimeError('Speech models did not become ready')
            time.sleep(1)
    elif args.command=='stt':
        result = transcribe_file(args.input,args.language,args.priority)
        if args.output_dir:
            folder=Path(args.output_dir);folder.mkdir(parents=True,exist_ok=True)
            (folder/(Path(args.input).stem+'.txt')).write_text(result['text'],encoding='utf-8')
        else:
            print(json.dumps(result,ensure_ascii=False) if args.json else result['text'])
    elif args.command=='tts':
        audio=synthesize(Path(args.input).read_text(encoding='utf-8'),args.speed)
        Path(args.output).write_bytes(audio)


if __name__=='__main__':
    main()
