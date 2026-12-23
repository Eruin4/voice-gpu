#!/home/eruin/project/icampus/run
"""Exercise Hermes's real STT/TTS dispatch with isolated configuration."""
import json
import os
from pathlib import Path
import tempfile
import yaml

root=Path('/home/eruin/project/voice-gpu')
source=yaml.safe_load(Path('/home/eruin/.hermes/config.yaml').read_text())
with tempfile.TemporaryDirectory(prefix='voice-gpu-hermes-e2e-') as tmp:
    os.environ['HERMES_HOME']=tmp
    os.environ['HERMES_LOCAL_STT_COMMAND']='/usr/bin/python3 /home/eruin/project/voice-gpu/client.py stt --input {input_path} --output-dir {output_dir} --language {language}'
    Path(tmp,'config.yaml').write_text(yaml.safe_dump({'stt':source['stt'],'tts':source['tts']}))
    from tools.transcription_tools import transcribe_audio
    from tools.tts_tool import text_to_speech_tool
    stt=transcribe_audio(str(root/'validation/korean-1.wav'))
    if not stt.get('success') or not stt.get('transcript'):raise RuntimeError('Hermes local STT dispatch failed')
    tts=json.loads(text_to_speech_tool('안녕하세요. 공용 음성 서버에 연결되었습니다.',str(root/'validation/hermes.wav')))
    if not tts.get('success') or not tts.get('voice_compatible'):raise RuntimeError('Hermes local TTS/voice conversion failed')
    print(json.dumps({'hermes_stt':stt['provider'],'transcript':stt['transcript'],
                      'hermes_tts':tts['provider'],'voice_compatible':tts['voice_compatible']},ensure_ascii=False))
