"""Validate VTuber configuration and exercise both remote speech adapters."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import numpy as np
from loguru import logger

logger.remove()
core=Path('/home/eruin/project/Vtuber/Open-LLM-VTuber')
sys.path.insert(0,str(core))
from src.open_llm_vtuber.config_manager.utils import read_yaml
from src.open_llm_vtuber.config_manager.main import Config
from src.open_llm_vtuber.asr.asr_factory import ASRFactory
from src.open_llm_vtuber.tts.tts_factory import TTSFactory

try:
    config=Config(**read_yaml(str(core/'conf.yaml')))
except Exception as exc:
    raise RuntimeError('VTuber configuration validation failed: '+type(exc).__name__) from None
asr_cfg=config.character_config.asr_config
engine=ASRFactory.get_asr_system(asr_cfg.asr_model,**asr_cfg.shared_gpu_asr.model_dump())
raw=subprocess.check_output(['ffmpeg','-hide_banner','-loglevel','error','-i',
    '/home/eruin/project/voice-gpu/validation/korean-1.wav','-ar','16000','-ac','1','-f','s16le','-'])
text=engine.transcribe_np(np.frombuffer(raw,dtype=np.int16).astype(np.float32)/32768)
if not text:raise RuntimeError('VTuber shared ASR returned no text')
with tempfile.TemporaryDirectory(prefix='voice-gpu-vtuber-e2e-') as tmp:
    os.chdir(tmp)
    cfg=config.character_config.tts_config
    tts=TTSFactory.get_tts_engine(cfg.tts_model,**cfg.openai_tts.model_dump())
    path=tts.generate_audio('안녕하세요. 음성 연결 테스트입니다.')
    if not path or Path(path).stat().st_size<44:raise RuntimeError('VTuber local TTS failed')
    Path('/home/eruin/project/voice-gpu/validation/vtuber.wav').write_bytes(Path(path).read_bytes())
print(json.dumps({'vtuber_asr':'shared_gpu_asr','transcript':text,'vtuber_tts':cfg.openai_tts.model},ensure_ascii=False))
