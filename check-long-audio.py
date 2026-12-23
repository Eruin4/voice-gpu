"""Exercise bounded long TTS and foreground priority during lecture STT."""
import importlib.util
import json
from pathlib import Path
import subprocess
import threading
import time
import wave

root=Path('/home/eruin/project/voice-gpu')
spec=importlib.util.spec_from_file_location('voice_client',root/'client.py')
client=importlib.util.module_from_spec(spec);spec.loader.exec_module(client)
text=('안녕하세요. 오늘은 음성 서버의 긴 문장 처리 기능을 확인합니다. '
      '모델을 다시 불러오지 않고 음성을 인식하고 합성합니다. '
      '강의를 처리하는 중에도 대화 요청은 먼저 처리합니다. ')*6
memory=[];stop=threading.Event()
def monitor():
    while not stop.is_set():
        memory.append(float(subprocess.check_output(['nvidia-smi','--query-gpu=memory.used','--format=csv,noheader,nounits'],text=True)))
        stop.wait(0.1)
thread=threading.Thread(target=monitor,daemon=True);thread.start()
result={}
try:
    start=time.monotonic();audio=client.synthesize(text);result['long_tts_seconds']=round(time.monotonic()-start,3)
    path=root/'validation/long-korean.wav';path.write_bytes(audio)
    with wave.open(str(path)) as wav:result['audio_seconds']=round(wav.getnframes()/wav.getframerate(),3)
    result['input_characters']=len(text)
    done=threading.Event();errors=[]
    def batch():
        try:
            start=time.monotonic();data=client.transcribe_file(path,priority=10)
            result['batch_stt_seconds']=round(time.monotonic()-start,3)
            result['batch_segments']=len(data['segments'])
            result['batch_recognized_characters']=len(data['text'])
        except Exception as exc:errors.append(exc)
        finally:done.set()
    background=threading.Thread(target=batch);background.start()
    time.sleep(0.35)
    start=time.monotonic();reply=client.synthesize('다음 일정을 알려 드리겠습니다.')
    result['foreground_tts_seconds_including_wait']=round(time.monotonic()-start,3)
    result['foreground_finished_before_batch']=not done.is_set()
    background.join(120)
    if not done.is_set():raise RuntimeError('Long STT did not finish')
    if errors:raise errors[0]
    if not result['foreground_finished_before_batch']:raise RuntimeError('Foreground did not overtake the batch')
finally:stop.set();thread.join(3)
result['peak_gpu_memory_mib']=max(memory)
result['profile']='quality'
(root/'validation/quality-comparison/long-audio.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(result,ensure_ascii=False))
