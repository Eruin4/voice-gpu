#!/home/eruin/project/icampus/run
"""Check the existing home voice CLI route and low-priority lecture route."""
import json
from pathlib import Path
import sys

sys.path.insert(0,'/home/eruin/project/home_voice_server/server')
import home_voice_server as home
from plugins.icampus.nb_lectures import Segment,LectureError
from plugins.icampus.shared_stt import SharedGPUSTT

audio=Path('/home/eruin/project/voice-gpu/validation/korean-1.wav')
text,error=home.transcribe_wav(audio,home.DEFAULT_MODEL,
    Path('/home/eruin/project/voice-gpu/whisper-cli-gpu'),60)
if error or not text:raise RuntimeError('Home voice CLI adapter failed')
segments=SharedGPUSTT('ko',Segment,LectureError).transcribe(audio)
if not segments:raise RuntimeError('Shared lecture STT adapter failed')
print(json.dumps({'home_voice_text':text,'lecture_segments':len(segments)},ensure_ascii=False))
