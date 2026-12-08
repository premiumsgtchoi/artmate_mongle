# 몽글 (Mongle)

2022 개정 미술과 교육과정을 바탕으로 **초등학교 5~6학년**의 미술 감상과 표현을 돕는 학습 도우미 챗봇입니다.
정답을 대신 말하기보다 질문으로 학생의 생각을 이끌고, 학생이 반말을 써도 항상 존댓말로 답합니다.

- 배포 주소: **https://artmate-mongle.vercel.app/**
- 기술: Gemini(`gemini-3.5-flash-lite`) + 랭체인/랭그래프 + FastAPI, Vercel 배포

## 주요 기능

| 기능 | 하는 일 |
|---|---|
| 감상 | 작품 사진을 올리면 첫인상부터 펠드만 4단계(기술→분석→해석→평가)로 질문하며 함께 감상합니다. 작가·시대 배경은 웹 검색으로 확인하고 답 아래에 출처를 붙입니다. |
| 표현 | 무엇을 그릴지(발상) 함께 정하고, 학생 작품은 잘된 점부터 말한 뒤 개선점을 질문으로 제안합니다. |
| 아이디어 스케치 | 장면이 정해졌거나 결정을 맡기면 흑백 선 그림(SVG) 참고 스케치를 그립니다. 색칠과 완성은 학생이 직접 합니다. |
| 용어 | 교육과정 검색으로 수준을 확인한 뒤 쉬운 말·생활 속 예·확인 질문으로 설명합니다. 성취기준 코드는 보여 주지 않습니다. |
| 확인 퀴즈 | 나눈 대화 내용으로 2~3문항 객관식 퀴즈 카드를 내고, 고르면 바로 정답과 해설을 보여 줍니다. |

- 화면: 고정 채팅 화면(메시지 영역만 스크롤), 그림 첨부(브라우저에서 1024px로 줄여 전송), 소개 페이지(`/about/`)
- 안전: 대화와 그림은 브라우저 메모리에만 두고 서버에 저장하지 않습니다. 개인정보를 묻지 않습니다.

## 구조

```
브라우저 (frontend/: HTML·CSS·JS, 대화 이력 보관)
  │  POST /api/chat  →  NDJSON 스트림 (route · text · sketch · sources · quiz · error · done)
  ▼
FastAPI (app.py)  ──  랭그래프 (mongle/graph.py): 노드 6개
  START → supervisor ─┬→ appreciation 감상   (web_search)
                      ├→ expression   표현   (search_curriculum, draw_sketch)
                      ├→ term         용어   (search_curriculum)
                      ├→ chat         생각
                      └→ quiz         퀴즈   (구조화 출력)  → END
```

- **supervisor**: 메시지마다 한 번, 구조화 출력으로 5갈래 분류와 "지금 스케치를 그려야 하는가(`sketch_now`)"를 판단합니다.
- **도구 3개**

| 도구 | 내용 |
|---|---|
| `search_curriculum` | 초등 표현·감상 청크 13개(`data/embeddings.json`)에서 코사인 유사도 상위 3개를 찾습니다. 용어 노드는 첫 라운드에 반드시 호출합니다. |
| `web_search` | 타빌리로 신뢰 도메인(국립현대미술관, 국립중앙박물관, 위키백과 등)을 먼저 검색합니다. |
| `draw_sketch` | 채팅 모델로 SVG 선 그림을 만들고, 허용 태그만 남기도록 정제합니다. |

```
app.py              FastAPI 진입점 (/api/chat, /api/health, frontend/ 연결)
mongle/             config·llm·history·events·graph·agent_loop·quiz, prompts/, tools/
frontend/           index.html·styles.css·app.js, about/ (소개 페이지)
data/               chunks.json(원본 청크), embeddings.json(검색용)
scripts/            build_embeddings.py
tests/              pytest (API 호출 없음), browser/ (Edge 헤드리스 점검)
design/             몽글 디자인 시스템 (참고용)
```

## 로컬 실행 (Windows · venv · PowerShell)

Python 3.13 기준입니다.

```powershell
py -3.13 -m venv venv
.\venv\Scripts\Activate.ps1          # 막히면: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
pip install -r requirements.txt
Copy-Item .env.example .env          # .env를 열어 키 값을 넣습니다
uvicorn app:app --reload
```

- 화면: http://127.0.0.1:8000 (소개: http://127.0.0.1:8000/about/)
- 상태 확인: http://127.0.0.1:8000/api/health → 키 설정 여부만 `true/false`로 보여 줍니다.

## 환경 변수

로컬은 `.env`, 배포는 Vercel 프로젝트의 환경 변수에 같은 이름으로 넣습니다. 키 값은 저장소에 올리지 않습니다.

| 이름 | 필수 | 설명 |
|---|---|---|
| `GOOGLE_API_KEY` | 필수 | Gemini 채팅·임베딩 |
| `TAVILY_API_KEY` | 필수 | 작가·작품 웹 검색 (없으면 검색 없이 답함) |
| `GEMINI_MODEL` | 선택 | 채팅 모델 이름 (기본값 `gemini-3.5-flash-lite`) |
| `EMBEDDING_MODEL` | 선택 | 임베딩 모델 이름 (기본값 `gemini-embedding-001`) |

## 테스트

```powershell
pytest
```

- 가짜 모델·가짜 임베딩을 쓰므로 실제 API를 부르지 않습니다.
- Edge와 Node가 설치되어 있으면 브라우저 점검(그림 첨부, 오류 경로)도 함께 실행되고, 없으면 건너뜁니다.

교육과정 임베딩(`data/embeddings.json`, 커밋되어 있음)을 다시 만들 때만 실행합니다(임베딩 요청 1회).

```powershell
python -m scripts.build_embeddings
```

## 배포 (Vercel)

- 주소: https://artmate-mongle.vercel.app/
- GitHub `main` 브랜치에 푸시하면 자동으로 배포됩니다. 함수 실행 시간 상한은 `vercel.json`에서 60초입니다.
- 처음 연결할 때는 Vercel에서 저장소를 Import하고 위의 환경 변수를 입력합니다.

## 시연할 때

- 브라우저 개발자 도구 콘솔에 메시지마다 `[route] appreciation`처럼 분류 결과가 찍힙니다(시연용).
- 서버 로그에는 분류 이유, `sketch_now`, 라운드별 도구 호출, 교육과정 검색 결과 코드가 남습니다. 대화 내용과 그림은 남지 않습니다.
- 시연 순서와 기대 동작은 `tasks.md`의 T10 "최종 시연 점검표"에 있습니다.

## 문서

- `spec.md`: 무엇을 만드는가 (요구사항, 시나리오 S1~S10)
- `design.md`: 어떻게 만드는가 (구조, 그래프, 도구, 오류 처리)
- `tasks.md`: 작업 순서와 점검 기록, 제품화 메모
