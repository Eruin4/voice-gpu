# 공용 GPU 음성 서버 — 품질 우선

RTX 3070 8GB / 100W에서 다음 두 모델을 한 프로세스에 상주시킵니다.

| 용도 | 현재 모델 | GPU 실행 방식 |
|---|---|---|
| STT | Whisper **large-v3 전체 모델** | CTranslate2 INT8 + FP16, 디코더 32층 |
| TTS | **Qwen3-TTS 12Hz 1.7B CustomVoice 미쿠 튜닝** | BF16, 공용 기본 **Sohee**, VTuber **miku_space** |

2026-11-01에 turbo + MeloTTS 구성에서 전환했습니다. 화면 출력용 2GB 예약이나 기존 6GiB 테스트 예산은 적용하지 않습니다. 모델 가중치와 추론 작업 공간을 합친 실제 최대 사용량으로 8GB 적합성을 확인했습니다.

## 실제 측정

- 두 모델을 준비한 후 CUDA 보고 사용량 약 **6.2GB**.
- 588자 긴 음성 및 강의 전사·실시간 요청 테스트에서 최대 **7,519MiB (약 7.3GiB)**. 메모리 부족 없이 완료했습니다.
- 짧은 한국어 TTS 4개: 약 **2.5~5.9초**에 **3.5~8.7초** 오디오 생성.
- 긴 TTS: **588자 → 88.5초 오디오**, 생성 **58.5초**.
- 긴 오디오 STT: 실시간 TTS 작업을 함께 처리하면서 약 **23.9초**.
- 강의 전사 중 짧은 TTS는 배치 완료 전에 처리됐고, 대기 포함 약 **3.4초**였습니다.

품질을 우선하면서 이전 MeloTTS의 0.2초 수준 생성 속도보다 느려졌습니다. 음색·말투는 `validation/quality-comparison/qwen-sohee-1.wav`에서 확인할 수 있습니다. TTS에는 또렷하고 차분한 한국어 안내 말투를 지시합니다.

**STT 정확도에 관한 한계:** 공개 FLEURS 한국어 테스트의 첫 8개 샘플에서 turbo와 전체 large-v3의 결과는 거의 같았습니다. 공백·구두점 제외 346자 중 기존 8자, 전체 모델 9자의 편집 오류가 있었습니다. 이 작은 진단 표본은 정확도 향상을 입증하지 않으며, 실제 마이크·잡음·화자별 평가를 대신하지 않습니다. 모델 크기만으로 모든 입력의 정확도가 올라간다고 보지 않습니다. 전체 디코더와 기존 강의 타임스탬프 호환성을 유지하는 품질 우선 기본값으로 large-v3를 사용합니다.

위 수치는 2026-11-01 당시 측정 기록이다. 일회성 JSON과 생성 음성은 정리했으며, 재검증에는 `benchmark.py`, `check-long-audio.py`, `quality/probe.py`를 사용한다. 공개 비교 입력과 대표 음색 샘플은 유지한다.

공개 비교 데이터: [Google FLEURS](https://huggingface.co/datasets/google/fleurs), `ko_kr/test`, 첫 8개, CC-BY-4.0. 모델 자료: [Whisper turbo의 디코더 축약 설명](https://huggingface.co/openai/whisper-large-v3-turbo), [Qwen3-TTS 한국어 Sohee 및 생성 API](https://github.com/QwenLM/Qwen3-TTS).

## 처리 정책

- 모델은 요청 사이에도 GPU에 남습니다. 요청마다 교체하지 않습니다.
- 모든 GPU 추론은 하나의 우선순위 큐에서 순서대로 실행합니다.
- 강의는 30초 오디오 구간으로 처리하고 대화 요청에 우선권을 줍니다.
- TTS는 최대 2,000자를 받되 최대 120자 단위로 합성합니다. 긴 답변의 구간 사이에도 다른 대화 요청을 처리합니다.
- 이미 실행 중인 한 구간은 중간에 중단하지 않습니다. 따라서 큰 모델의 현재 구간이 끝날 때까지 대기할 수 있습니다.
- 파형 생성 후 임시 작업 공간을 반환하지만 모델을 내리지는 않습니다.
- 전력 한도 100W와 GPU LED OFF 설정을 유지합니다.

## 연결된 프로젝트

- **Hermes:** STT `local_command`, TTS `voice-gpu`. 실제 호출 경로와 음성 메시지용 Opus 변환을 검증했습니다. 외부 메시지는 테스트로 전송하지 않았습니다.
- **iCampus:** Hermes에서 `ICAMPUS_SHARED_STT=1`로 공유 모델을 사용합니다. 자막 우선 정책은 유지합니다. 수동 배치는 `./lectures-gpu`를 사용합니다.
- **VTuber:** `shared_gpu_asr` 및 기존 OpenAI-compatible TTS 연결을 사용합니다. 모델은 `qwen3-tts-1.7b`, 선택 음성은 `miku_space`이며 서비스가 실행 중입니다.
- **home_voice_server:** `WHISPER_EXE`의 `whisper-cli-gpu` 어댑터가 공유 STT를 사용합니다. 기존대로 서비스는 꺼져 있습니다. Android TTS는 기기에서 실행합니다.

서버 API·클라이언트 인터페이스와 인증은 유지했습니다. 이전 TTS 라벨 `melo-ko` 및 `KR`도 호환 별칭으로 받아 실제 Qwen/Sohee 모델을 실행합니다. 오래된 모델 라벨 때문에 모델을 중복 로드하지 않습니다.

## 운영

```bash
systemctl --user status voice-gpu.service
python3 /home/eruin/project/voice-gpu/client.py health
journalctl --user -u voice-gpu.service -n 50 --no-pager
```

부팅 시 자동 시작하며, 음성을 사용하는 서비스는 모델 준비 완료 후 시작합니다. 주소는 `127.0.0.1:17860`이고 비공개 `client.json`의 키로 인증합니다. 키를 Git이나 공개 문서에 넣지 않습니다. 준비된 모델 캐시를 사용하며 실행 시 Hugging Face 오프라인 모드를 켭니다.

```bash
python3 client.py tts --input input.txt --output output.wav
python3 client.py stt --input recording.wav --language ko
python3 client.py stt --input lecture.mp3 --language ko --priority 10 --json
```

OpenAI-compatible `/v1/audio/transcriptions`와 `/v1/audio/speech`를 제공합니다. TTS는 `model=qwen3-tts-1.7b`, `voice=Sohee`, `response_format=wav`를 사용합니다. 긴 TTS를 위해 클라이언트와 Hermes 명령 제공자의 타임아웃을 650초로 설정했습니다.

## 실행 환경 및 원복 자료

활성 환경: **`.venv-quality`**, Python 3.11, CUDA 12.4용 PyTorch 2.6, Qwen TTS 0.1.1. `start.sh`가 `VOICE_GPU_PROFILE=quality`를 지정합니다. 정확한 패키지는 `quality/installed-requirements.txt`, 활성 모델의 고정 캐시 경로는 `quality/models.json`에 있습니다. 선택 후보는 모두 로컬에서 검증했고, 사용하지 않는 모델은 디스크 캐시에만 있습니다.

사용하지 않는 기존 MeloTTS용 `.venv`는 제거했습니다. 모델 원본·라이브러리 소스와 패키지 목록은 보존했으므로 이전 구성을 복원하려면 가상환경을 다시 만들어야 합니다. 이전 구성 설명은 `quality/balanced-README.md`에 있습니다.

전환 전 코드·설정 백업:

`/home/eruin/.local/state/voice-gpu/quality-20261101T182305`

`files.json`에 복원 대상과 기존 파일 존재 여부가 기록되어 있습니다. 초기 소비자 연결 전 백업도 `/home/eruin/.local/state/voice-gpu/20261101T175241`에 유지합니다. 설치 후 별도로 바뀐 설정이 있으면 백업과 비교하여 보존해야 합니다.

## 내장 음성 선택 (2026-11-03)

`/health`의 `tts_voices`에서 현재 체크포인트에 설치된 음성 목록을 확인할 수 있습니다. `/v1/audio/speech`의 `voice`에 `Ono_Anna`, `Vivian`, `Serena` 등 설치된 이름을 지정하면 같은 모델로 한국어를 합성합니다. 이름의 대소문자는 구분하지 않습니다. 공용 기본값과 기존 `KR` 별칭은 계속 Sohee를 사용합니다. VTuber에서만 다른 음성을 쓰려면 `conf.yaml`의 `openai_tts.voice`에 음성 이름을 직접 지정합니다.

## 미쿠 네이티브 모델과 튜닝 자료

현재 TTS 체크포인트는 `miku-native/merged-1.7b-miku-expanded-20261104/`입니다.
기존 1.7B 크기를 유지하며 RVC나 LoRA 어댑터 없이 실행합니다.
공용 기본 음성은 Sohee, VTuber의 선택 음성은 miku_space입니다.
`quality/models.json`에 실행 모델 경로를, 모델 폴더의 `voice_profiles.json`에
미쿠 생성 설정을 보관합니다. 위의 기존 성능 측정은 2026-11-01 Sohee 구성 기록입니다.

| 자료 | 프로젝트 루트 기준 위치 |
|---|---|
| 실행 중인 네이티브 모델 | `miku-native/merged-1.7b-miku-expanded-20261104/` |
| 원본 사전학습 모델 | `miku-native/base-1.7b/`, `models/huggingface/hub/` |
| 학습 데이터 | `miku-native/data/`, `miku-native/data-expanded-20261104/` |
| 학습 로그·중간 모델 설정 | `miku-native/training*/report.json`, `miku-native/training-history/` |
| 오프라인 교사용 RVC 모델 | `miku-rvc/` |
| 튜닝 도구와 실험 기록 | `experiments/miku-20261104/` |
| 최종 음성·실제 VTuber 출력 | `experiments/miku-20261104/native/` |

[실험 안내](experiments/miku-20261104/README.md) ·
[네이티브 학습 설명](miku-native/README-native.md) ·
[최종 비교 음성](experiments/miku-20261104/native/miku_space-06.mp3).
Live2D 모델과 표시 설정은 `../Vtuber/` 프로젝트에서 관리합니다.

중간 병합 모델 3개와 학습 중간 어댑터 가중치는 제거했습니다. 현재 실행 모델, 원본 모델·RVC 자료, 학습 코드·데이터·로그는 보존했습니다. 중간 모델의 설정과 출처 기록은 `miku-native/training-history/`에 있습니다. 과거 단계부터 다시 학습하려면 삭제한 중간 모델을 원본과 데이터로 재생성해야 합니다.

2026-11-04 확장 모델은 검증한 미쿠 음성 약 58.6분으로 추가 학습했다. VTuber 기본값은 `miku_space`이며 `miku`, `miku_ru`도 같은 체크포인트에 있다. 이전 기록은 `experiments/miku-20261103/`에 보관한다.
