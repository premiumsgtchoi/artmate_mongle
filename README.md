# 몽글 (Mongle)

2022 개정 미술과 교육과정 기반 초등(5~6학년군) 미술 학습 도우미 챗봇입니다.
Gemini + 랭체인/랭그래프 + FastAPI로 만들고 Vercel에 배포합니다.

## 설치 (Windows, PowerShell)

```powershell
py -3.13 -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env   # .env를 열어 GOOGLE_API_KEY, TAVILY_API_KEY 입력
```

## 실행

```powershell
uvicorn app:app --reload
```

- 화면: http://127.0.0.1:8000
- 상태 확인: http://127.0.0.1:8000/api/health (키 설정 여부만 반환)

Gemini 호출 테스트(채팅 1회 + 임베딩 1회, 무료 사용량을 쓰므로 필요할 때만):

```powershell
python -m mongle.llm
```

교육과정 임베딩(`data/embeddings.json`, 커밋되어 있음)을 다시 만들 때만(임베딩 요청 1회):

```powershell
python -m scripts.build_embeddings
```

## 테스트

```powershell
pytest
```

## 배포 (Vercel)

1. Vercel에서 GitHub 저장소 `premiumsgtchoi/artmate_mongle`을 Import합니다.
2. 프로젝트 환경 변수에 `GOOGLE_API_KEY`, `TAVILY_API_KEY`를 입력합니다.
   (모델을 바꿀 때만 `GEMINI_MODEL`, `EMBEDDING_MODEL`도 넣습니다.)
3. 이후 `main` 브랜치에 푸시하면 자동으로 배포됩니다.

함수 실행 시간 상한은 `vercel.json`에서 60초로 설정되어 있습니다.

## 문서

- `spec.md`: 무엇을 만드는가
- `design.md`: 어떻게 만드는가
- `tasks.md`: 작업 순서
