# design.md — 몽글(Mongle) 설계서

| 항목 | 내용 |
|---|---|
| 대응 명세 | `spec.md` v1.2 |
| 문서 버전 | v1.9 |
| 작성일 | 2026-12-08 |
| 상태 | 구현 완료 (T10) |

> 이 문서는 `spec.md`의 요구사항을 **어떻게 구현하는가(How)**를 정의한다. 구현 순서와 단위 작업은 `tasks.md`에서 정의한다.

---

## 0. 문서 운영 원칙

1. `spec.md`, `design.md`, `tasks.md`는 개발 중 바뀔 수 있는 살아 있는 문서이다. 변경은 항상 spec → design → tasks → 코드 순서로 반영하고, 각 문서 하단 변경 이력에 날짜·내용·사유를 기록한다.
2. 구현 중 설계와 다른 판단이 필요하면 구현을 멈추고 이 문서의 해당 절을 먼저 고친다.
3. 아트메이트에서 검증된 코드는 **같은 PC의 `../26_mobilecomputing_project/`**에서 참고해 옮긴다(§12 재사용 표). 그대로 복사하지 않고 몽글 구조에 맞게 줄인다.

---

## 1. 전체 구조

```
브라우저 (frontend/: HTML·CSS·JS)
  │  POST /api/chat  { messages, prev_route }   ← 대화 이력은 브라우저가 보관
  ▼
FastAPI (app.py) ── Vercel에서는 하나의 Python 함수
  │
  ▼
랭그래프 (mongle/graph.py)
  START → supervisor ─┬→ appreciation (감상)  ─┐
                      ├→ expression   (표현)  ─┤
                      ├→ term         (용어)  ─┼→ END
                      ├→ chat         (생각)  ─┤
                      └→ quiz         (퀴즈)  ─┘
  │
  ▼  NDJSON 스트림 (한 줄에 이벤트 하나)
브라우저: 글자 표시, 출처 줄, 스케치 이미지, 퀴즈 카드
```

| 원칙 | 내용 |
|---|---|
| 서버는 기억하지 않음 | 요청마다 브라우저가 보낸 이력으로 메시지를 새로 만든다. 체크포인터(메모리 저장소)를 쓰지 않는다(spec NFR-01). |
| 한 함수, 한 경로 | API는 `/api/chat` 하나(+ 상태 확인용 `/api/health`)이다. |
| 같은 코드로 로컬·배포 | 로컬은 `uvicorn`, 배포는 Vercel이 같은 `app.py`를 실행한다. |

---

## 2. 기술 스택

| 구분 | 선택 | 비고 |
|---|---|---|
| 언어 | Python 3.13 | Windows, venv |
| 서버 | `fastapi`, `uvicorn` | `StreamingResponse`로 스트림 출력 |
| LLM 연동 | `langchain-core`, `langchain-google-genai` | `ChatGoogleGenerativeAI`, `GoogleGenerativeAIEmbeddings` |
| 그래프 | `langgraph` | `StateGraph`, 조건부 엣지, `get_stream_writer` |
| 채팅 모델 | `gemini-3.5-flash-lite` (기본값) | 아트메이트와 같음. `.env`의 `GEMINI_MODEL`로 교체 가능 |
| 임베딩 | `gemini-embedding-001` | 아트메이트 청크와 같은 모델 |
| 웹 검색 | `langchain-tavily` | `TavilySearch` |
| 검색 저장소 | `data/embeddings.json` + 코사인 유사도 | 표준 라이브러리만 사용, 벡터 DB 없음 |
| SVG 검사 | `xml.etree.ElementTree` | 표준 라이브러리 |
| 설정 | `python-dotenv`, `pydantic` | 환경 변수, 구조화 출력 |
| 화면 | 순수 HTML·CSS·JavaScript | 빌드 없음, Google Fonts(Jua, Gowun Dodum) |
| 테스트 | `pytest` | API를 부르지 않는 결정적 로직만 |
| 배포 | Vercel (Fluid compute, Python 런타임) | GitHub `main` 푸시 시 자동 배포 |

`requirements.txt`에는 직접 import하는 패키지만 설치된 버전으로 고정한다.

**모델 (OI-01)**: 아트메이트 개발 중 확인한 대로 Flash 계열은 무료 사용량이 하루 약 20회로 점검이 막혀 Flash-Lite를 기본으로 쓴다. 시연 품질을 비교할 때만 `.env`나 Vercel 환경 변수에서 바꾼다. 실제 모델 호출 가능 여부는 T0에서 1회 확인한다.

**생각 수준과 모델 객체**: supervisor와 에이전트 모두 `thinking_level="minimal"`(`config.THINKING_LEVEL`)로 명시한다. 응답 속도를 우선하며, Flash-Lite는 기본값이 이미 minimal이지만 모델을 Flash(기본 medium)로 바꿔도 느려지지 않게 하기 위함이다. `llm.py`는 같은 설정의 채팅 모델 객체를 한 번만 만들어 재사용한다(호출마다 접속 준비를 반복하지 않음).

---

## 3. 디렉터리 구조 (OI-02)

```
26_mobilecomputing_final/          # 저장소 artmate_mongle
├─ app.py                     # FastAPI 진입점: /api/chat, /api/health, frontend/ 정적 연결
├─ vercel.json                # 함수 실행 시간(maxDuration)
├─ requirements.txt
├─ pytest.ini                 # 테스트 경로 설정
├─ .env.example               # 키 이름만, 실제 키는 .env (git 제외)
├─ .gitignore
├─ README.md                  # 설치·실행·배포
├─ CLAUDE.md / spec.md / design.md / tasks.md
├─ design/                    # 몽글 디자인 시스템 (참고용, 서비스하지 않음)
├─ docs/legacy/               # 아트메이트 문서 (참고용)
├─ data/
│  ├─ chunks.json             # 아트메이트 교육과정 청크 55개 (원본)
│  └─ embeddings.json         # 초등 표현·감상 청크 13개 + 임베딩 (스크립트로 생성, 커밋)
├─ scripts/
│  └─ build_embeddings.py     # chunks.json → embeddings.json (1회 실행)
├─ frontend/                  # 브라우저에 그대로 서비스되는 파일
│  ├─ index.html              # 챗봇 화면 (/)
│  ├─ styles.css              # design/tokens.css + 컴포넌트 스타일
│  ├─ app.js                  # 채팅·이미지·스트림·퀴즈 카드
│  ├─ assets/mongle-mascot.svg
│  └─ about/                  # 소개 페이지 (/about/): index.html, about.css
├─ mongle/
│  ├─ config.py               # 모델명, 경로, 상수
│  ├─ llm.py                  # 채팅·임베딩 객체
│  ├─ history.py              # 요청 이력 → 랭체인 메시지 변환
│  ├─ events.py               # NDJSON 이벤트 만들기
│  ├─ graph.py                # 상태, supervisor, 노드 6개, 그래프 조립
│  ├─ agent_loop.py           # 도구 호출 루프 (에이전트 4개가 공유)
│  ├─ quiz.py                 # 퀴즈 구조화 출력
│  ├─ prompts/
│  │  ├─ base.py              # 공통 원칙 P1~P8
│  │  ├─ supervisor.py        # 분류 기준
│  │  ├─ agents.py            # 감상·표현·용어·생각 지침
│  │  ├─ quiz.py              # 출제 지침
│  │  └─ sketch.py            # 스케치 그리기 지침
│  └─ tools/
│     ├─ curriculum.py        # search_curriculum
│     ├─ web.py               # web_search
│     └─ sketch.py            # draw_sketch, SVG 정제
└─ tests/                     # pytest (API 호출 없음)
   ├─ fakes.py                # 가짜 모델·가짜 그래프
   ├─ test_*.py               # 요청·이력·분류·그래프·도구·퀴즈·오류·소개 페이지
   ├─ test_browser.py         # Edge 헤드리스 점검 실행 (Edge·Node 없으면 건너뜀)
   └─ browser/                # attach_check.mjs(그림 첨부), error_check.mjs(오류 경로)
```

### 3.1 정적 파일과 API 연결
```python
app = FastAPI()

@app.get("/api/health")
def health(): ...

@app.post("/api/chat")
def chat(req: ChatRequest): ...   # StreamingResponse

app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")   # 맨 마지막
```
- API 경로를 **mount보다 먼저** 선언한다. Vercel은 mount보다 먼저 선언된 경로를 함수로 보내고, `frontend/` 파일은 배포 때 CDN으로 올린다.
- 로컬에서는 같은 코드를 `uvicorn app:app --reload`로 실행하면 `http://127.0.0.1:8000`에서 화면과 API가 함께 동작한다(Vercel CLI 불필요).
- `vercel.json`에서 `app.py` 함수의 `maxDuration`을 60초로 둔다. 도구 호출이 여러 번 이어지는 답도 이 안에 끝난다.

---

## 4. 설정 (`config.py`, `.env`)

```
# .env.example
GOOGLE_API_KEY=
TAVILY_API_KEY=
GEMINI_MODEL=gemini-3.5-flash-lite
EMBEDDING_MODEL=gemini-embedding-001
```

배포에서는 같은 이름을 Vercel 프로젝트의 환경 변수에 넣는다. `config.py`는 `load_dotenv()` 뒤 `os.getenv`로 읽으므로 코드 변경 없이 두 환경에서 동작한다.

| 상수 | 값 | 근거 |
|---|---|---|
| `IMAGE_MAX_SIDE` | 1024 px | 브라우저에서 축소 (JS에도 같은 값) |
| `IMAGE_JPEG_QUALITY` | 0.85 | 브라우저에서 JPEG로 다시 저장 |
| `RAG_TOP_K` | 3 | 검색 대상이 13개이므로 3개면 충분 |
| `THINKING_LEVEL` | `"minimal"` | 채팅 모델의 생각 수준. 첫 글자 시간을 줄이기 위함 (§2) |
| `MAX_TOOL_ROUNDS` | 3 | 도구 호출 루프 내부 상한 (OI-07, spec NFR-06). 학생에게 보이지 않음 |
| `WEB_MAX_RESULTS` | 3 | 웹 검색 결과 수 |
| `WEB_MIN_TRUSTED` | 2 | 신뢰 도메인 결과가 이보다 적으면 일반 재검색 1회 |
| `QUIZ_MIN_STUDENT_MESSAGES` | 2 | 학생 메시지가 이보다 적으면 퀴즈 대신 "대화를 더 나눠요" 안내 (횟수 제한이 아니라 출제 재료 조건) |
| `SKETCH_MAX_CHARS` | 20000 | 스케치 SVG 길이 상한. 넘으면 실패로 처리 |
| `LLM_TIMEOUT` | 25초 | Gemini 호출 한 번의 시간 상한 (§13) |
| `LLM_MAX_RETRIES` | 1 | Gemini 재시도 횟수. 기본값 6이면 사용량 초과 때 Vercel 60초를 넘겨 스트림이 끊김 |
| `WEB_TIMEOUT` | 10초 | 타빌리 검색 한 번의 시간 상한. 넘으면 "검색 실패" |
| `MAX_IMAGE_CHARS` | 3,000,000 | 요청 속 이미지 데이터 URL 길이 상한(약 2.2MB). 넘으면 413. 브라우저 축소 후에는 보통 0.5MB 안팎 |
| `STREAM_IDLE_MS` (JS) | 65,000 | 응답 스트림에서 이 시간 동안 아무것도 오지 않으면 브라우저가 끊고 오류 말풍선 (Vercel 60초보다 김) |

아트메이트의 `SKETCH_MAX_PER_SESSION`, 학교급·활동·팔레트 관련 상수는 두지 않는다(spec NFR-05).

---

## 5. 요청과 스트림 형식 (OI-03)

### 5.1 요청 (`POST /api/chat`)
```json
{
  "messages": [
    {"role": "user", "text": "그림 같이 감상해요", "image": "data:image/jpeg;base64,..."},
    {"role": "assistant", "text": "와, 사람이 정말 많네요. 가장 먼저 눈에 띄는 것은 무엇인가요?"},
    {"role": "user", "text": "가운데 두 사람이요"}
  ],
  "prev_route": "appreciation"
}
```
- **이미지는 가장 최근 것 하나만 보낸다.** 브라우저는 모든 이미지를 화면에 보여 주지만, 요청을 만들 때 마지막 이미지가 아닌 메시지의 `image`는 빼고 `text` 앞에 `[앞에서 올린 그림, 지금은 볼 수 없음]`을 붙인다. 대괄호 표시는 학생이 쓴 말이 아니라 시스템 메모임을 드러내기 위한 형식이며, base 지침은 이 메모를 답에 옮겨 쓰지 않고 그 그림을 묘사하지 않게 한다(§10). `history.py`도 같은 규칙을 한 번 더 적용한다. 이미지가 쌓여 Vercel 요청 크기 제한(기본 4.5MB)을 넘는 것을 막고, 감상 대화는 가장 최근 그림을 계속 보며 이어 갈 수 있다. 대화 길이 자체에는 제한이 없다.
- **연속된 학생 메시지는 하나로 합친다.** 오류 뒤 "다시 보내기" 대신 새 메시지를 쓰면 이력에 학생 메시지가 연달아 남는다. 브라우저는 요청을 만들 때 연속된 학생 메시지의 글을 줄바꿈으로 이어 하나로 보내고, 그 안에 가장 최근 그림이 있으면 함께 보낸다(화면의 말풍선은 그대로). `history.py`도 같은 규칙을 한 번 더 적용한다.
- **스케치·퀴즈의 기록**: 브라우저는 몽글이 메시지의 `text`에 `[아이디어 스케치를 그림: 장면 요약]`, `[퀴즈를 냄: 문항 요약]`을 덧붙여 보관한다(대괄호 시스템 메모 형식, base 지침이 답에 옮겨 쓰지 않게 함). SVG와 문항 전체는 다시 보내지 않으면서도, "모래성을 더 크게 해 주세요" 같은 후속 요청의 맥락이 이어진다.
- `prev_route`는 직전 응답의 분류이다. supervisor가 "빨간색이요" 같은 짧은 답을 이전 흐름으로 이어 가는 데 쓴다.
- `history.py`가 이 목록을 `HumanMessage`(텍스트 + 이미지 파트)와 `AIMessage`로 바꾼다. 형식이 잘못되면 400을 반환한다.

### 5.2 응답 (NDJSON 스트림)
`Content-Type: application/x-ndjson`, 한 줄에 JSON 하나이다.

| `type` | 내용 | 화면 처리 |
|---|---|---|
| `route` | `{"value": "appreciation"}` | **화면에 표시하지 않음.** 다음 요청의 `prev_route`로 보관하고 브라우저 개발자 도구 콘솔에만 기록한다(시연 때 supervisor 동작을 보여 주는 용도). |
| `text` | `{"delta": "와, "}` | 말풍선에 이어 붙임. 첫 `text` 전까지 "입력 중" 점 애니메이션 |
| `sources` | `{"items": [{"name": "국립중앙박물관", "url": "..."}]}` | 말풍선 아래 "출처:" 줄. 같은 사이트는 서버에서 이미 하나로 합침 |
| `sketch` | `{"svg": "<svg ...>", "scene": "바닷가 모래성..."}` | 말풍선 안에 이미지로 표시 (§8.3) |
| `quiz` | `{"items": [{"question", "options", "answer_index", "explanation"}]}` | 퀴즈 카드로 표시 (§9) |
| `error` | `{"message": "지금은 답을 만들 수 없어요. 잠시 뒤 다시 보내 주세요."}` | 오류 말풍선 + "다시 보내기" 버튼 |
| `done` | `{}` | 입력창 다시 활성화 |

- 이벤트 순서: `route` → (`text`…) → (`sketch`) → (`sources`) → `done`. 퀴즈는 `route` → `quiz` → `done`.
- 서버 내부 오류 메시지(예외 내용)는 학생에게 보내지 않고 서버 로그에만 남긴다.

### 5.3 그래프 실행과 스트림 연결
```python
def chat(req):
    def gen():
        state = {"messages": to_messages(req.messages), "prev_route": req.prev_route}
        for event in graph.stream(state, stream_mode="custom"):
            yield json.dumps(event, ensure_ascii=False) + "\n"
    return StreamingResponse(gen(), media_type="application/x-ndjson")
```
각 노드는 랭그래프의 `get_stream_writer()`로 위 이벤트를 직접 내보낸다. 그래프가 끝나면 `done`을 보낸다.
- 서버 로그에는 요청마다 메시지 수, 이미지가 있는 메시지 위치와 크기(KB)만 남긴다. 대화 내용과 이미지는 남기지 않는다(spec NFR-01). 이미지 누락 같은 문제를 확인하기 위함이다.

---

## 6. 그래프 설계 (supervisor와 노드 6개)

### 6.1 상태
```python
class MongleState(TypedDict):
    messages: list[BaseMessage]   # 요청마다 브라우저 이력으로 새로 만든다
    prev_route: str | None        # 직전 분류
    route: str                    # supervisor 분류 결과
    sketch_now: bool              # 지금 스케치를 그려야 하는가 (expression일 때만 의미)
```

### 6.2 그래프
```python
g = StateGraph(MongleState)
g.add_node("supervisor", supervisor)
for name in ["appreciation", "expression", "term", "chat", "quiz"]:
    g.add_node(name, NODES[name])
    g.add_edge(name, END)
g.add_edge(START, "supervisor")
g.add_conditional_edges("supervisor", lambda s: s["route"])
```
- 노드 6개, supervisor는 메시지당 1회만 실행하고 에이전트에서 supervisor로 돌아가는 엣지는 없다(spec NFR-04, NFR-06).

### 6.3 supervisor 분류 기준 (OI-04)
```python
class Route(BaseModel):
    route: Literal["appreciation", "expression", "term", "chat", "quiz"]
    sketch_now: bool   # 스케치(또는 수정) 요청이고, 장면이 정해졌거나 학생이 결정을 맡겼을 때만 true
    reason: str        # 개발 확인용, 화면 표시 안 함
```
- `sketch_now`가 true이고 route가 expression이면, 표현 에이전트는 첫 라운드에 `tool_choice="draw_sketch"`로 스케치를 강제한다(§7). 장면이 정해지지 않은 스케치 요청은 false로 두어, 지금처럼 무엇을 그릴지 질문 1개로 묻게 한다. 모델이 도구를 부르지 않고 메모 형식을 글로 흉내 내는 문제를 막기 위함이다. 분류가 실패하면 false.
- `with_structured_output(Route)`로 1회 호출한다. 입력은 분류 지침과, 아래 형식으로 정리한 글 한 덩어리(+ 이번 메시지의 이미지)이다. 이미지를 함께 보내야 "이거 봐 주세요"가 남의 작품(감상)인지 내 작품(표현)인지 가릴 수 있다.
  ```
  [직전 분류] appreciation            ← prev_route, 없으면 "없음"
  [이전 대화]                          ← 마지막 메시지 앞의 최근 5개 (학생: … / 몽글이: …)
  [분류할 학생 메시지] 빨간색이요
  [이번 메시지의 그림] 없음            ← 있음이면 이미지 파트를 함께 보냄
  ```
  분류할 메시지와 그림 유무를 따로 적어, 이전 대화의 그림이나 짧은 감탄이 분류를 끌고 가지 않게 한다.

| 순서 | 규칙 | 분류 |
|---|---|---|
| 1 | 퀴즈·문제를 내 달라는 요청 | quiz |
| 2 | 스케치·밑그림을 그려 달라거나 앞서 그린 스케치를 고쳐 달라는 요청 | expression |
| 3 | "내 그림", "제가 그린" 등 자기 작품에 대한 의견 요청, 무엇을 그릴지·어떻게 표현할지 묻는 질문. 학생이 자기 작품이라고 밝히는 말("직접 그린 작품이에요", "제가 그렸어요")도 포함하며, 몽글이의 질문에 대한 답이어도 규칙 6보다 이 규칙이 먼저다 | expression |
| 4 | 작품을 함께 보자는 요청, 이번 메시지 그림에 대한 감상, 작가·작품·시대 배경 질문 | appreciation |
| 5 | 미술 용어·개념의 뜻을 묻는 질문 ("~이 뭐예요?") | term |
| 6 | 몽글이의 직전 질문에 대한 답("빨간색이요", "네"). 몽글이의 직전 메시지에 질문이 없거나 직전 분류가 없으면 적용하지 않음 | `prev_route` 유지 |
| 7 | **이번 메시지에 그림이 있고** 누구 작품인지 알 수 없을 때. 이번 메시지에 그림이 없으면 적용하지 않음 | appreciation (감상 에이전트가 첫 질문에서 확인) |
| 8 | 인사, 짧은 감탄·부르는 말("야", "와", "안녕"), 미술 밖 질문, 그 밖의 대화 | chat |

- 이전 대화에 그림이 있었다는 이유만으로 appreciation으로 분류하지 않는다.

- 분류 호출이 실패하면 `prev_route`, 그것도 없으면 `chat`으로 진행한다. 실패해도 대화는 끊기지 않는다.
- 분류 결과는 `route` 이벤트로 내보낸다.

### 6.4 노드별 구성

| 노드 | 시스템 프롬프트 | 도구 | 출력 |
|---|---|---|---|
| appreciation | base + 감상 지침 | `web_search` | 텍스트, 출처 |
| expression | base + 표현 지침 | `search_curriculum`(영역 `표현` 주입), `draw_sketch` | 텍스트, 스케치 |
| term | base + 용어 지침 | `search_curriculum`(영역 미지정, 첫 라운드 강제) | 텍스트 |
| chat | base + 생각 지침 | 없음 | 텍스트 |
| quiz | 출제 지침 | 없음 (구조화 출력) | 퀴즈 카드 |

에이전트 4개는 같은 도구 호출 루프(§7)를 쓰고, 지침과 도구 목록만 다르다.

---

## 7. 도구 호출 루프 (`agent_loop.py`)

아트메이트 `artmate/agent.py`의 검증된 루프를 옮긴다.

```
messages = [SystemMessage(지침)] + 대화 이력
for round in range(MAX_TOOL_ROUNDS):
    model.bind_tools(도구).stream(messages) → 글자 조각은 즉시 text 이벤트
    도구 호출이 없으면 → 끝 (흘러나온 글자가 최종 답)
    도구 실행 → ToolMessage 추가 (artifact는 모델에 보내지 않음)
상한에 도달하면 tool_choice="none"으로 1회 더 호출해 답을 마무리
```
- 라운드마다 처음부터 스트림으로 받으므로, 최종 답만 받으려는 추가 호출이 없다.
- 도구 결과의 artifact를 모아 루프가 끝난 뒤 `sources`·`sketch` 이벤트로 내보낸다.
- 숨김 인자(`InjectedToolArg`)는 도구 실행 직전에 노드가 채운다(예: expression의 `area="표현"`).
- **도구 강제(`force_tool`)**: 노드가 도구 이름을 넘기면 첫 라운드는 `tool_choice=<도구 이름>`으로 그 도구를 반드시 부르게 하고, 다음 라운드는 `tool_choice="none"`으로 답을 마무리한다(같은 스케치를 거듭 그리지 않음). 표현 노드가 `sketch_now`일 때 `draw_sketch`를 넘기고, 용어 노드는 항상 `search_curriculum`을 넘긴다(spec S6 "검색 호출" 기준을 모델 판단에 맡기지 않음). 서버 로그에 라운드별 도구 호출 여부를 남긴다.

---

## 8. 도구 설계

모든 도구는 `@tool(response_format="content_and_artifact")`로 정의하고, 독스트링을 모델이 읽는 사용 설명서로 쓴다. 반환은 (모델용 본문, 화면용 artifact)이다.

### 8.1 `search_curriculum` (교재 9장)
```python
@tool(response_format="content_and_artifact")
def search_curriculum(query: str,
                      area: Annotated[str | None, InjectedToolArg] = None
                      ) -> tuple[str, list[str]]:
    """2022 개정 미술과 교육과정(초등 5~6학년군)에서 관련 내용을 찾는다.
    학생에게 설명하기 전에 초등 수준의 학습 내용을 확인할 때 쓴다.
    query는 학생 표현 그대로가 아니라 교육과정 용어로 바꿔 쓴다.
    예) 명암 → 조형 요소, 비평 → 감상, 색 섞기 → 표현 재료와 방법,
        그림 설명하기 → 작품의 내용과 형식 분석, 아이디어 떠올리기 → 발상
    작가·작품·시대 배경 같은 사실은 이 도구가 아니라 web_search로 확인한다."""
```
- **인덱스 구축**: `scripts/build_embeddings.py`가 `data/chunks.json`에서 `school_level == "초등"`이고 `area ∈ {표현, 감상}`인 청크 13개(성취기준 9, 고려 사항 2, 내용 체계 2)만 골라, 본문에서 성취기준 코드를 지운 뒤 `embed_documents`로 한 번에 임베딩해 `data/embeddings.json`에 저장한다. 파일은 커밋한다(배포 때 다시 만들지 않음).
- **검색**: 질의를 `embed_query`로 1회 임베딩하고, 영역 조건에 맞는 청크와 코사인 유사도를 계산해 상위 `RAG_TOP_K`개를 고른다. 13개뿐이라 표준 라이브러리로 충분하다.
- **비노출**: 모델에는 코드를 지운 본문만 넘기고, artifact(코드 목록)는 서버 로그에만 남긴다(spec P2).
- 인덱스 파일이 없거나 임베딩이 실패하면 "근거를 찾지 못함"을 반환하고 대화는 계속한다.

### 8.2 `web_search` (교재 10장)
- 아트메이트 `artmate/tools/web.py`를 옮긴다: 타빌리 `include_domains`로 신뢰 도메인 우선 검색, 결과가 `WEB_MIN_TRUSTED`개보다 적으면 도메인 제한 없이 1회 재검색, 최대 `WEB_MAX_RESULTS`개.
- 모델용 본문: 결과마다 제목, 사이트명, 요약. 독스트링에 "알고 있는 사실이라도 이 도구로 확인한다", "출처는 시스템이 붙이므로 답에 쓰지 않는다"를 넣는다(spec P6).
- artifact: `[{name, url}]`. 루프가 끝난 뒤 같은 사이트를 하나로 합쳐 `sources` 이벤트로 보낸다.
- **신뢰 도메인 (OI-06)**: 아트메이트 목록을 그대로 쓴다. `mmca.go.kr`(국립현대미술관), `museum.go.kr`(국립중앙박물관), `emuseum.go.kr`(e뮤지엄), `encykorea.aks.ac.kr`(한국민족문화대백과), `ko.wikipedia.org`(위키백과), `artsandculture.google.com`(Google Arts & Culture).
- 검색 실패·키 없음은 "검색 실패"를 반환하고, 에이전트는 확인된 정보만으로 짧게 답한다.

### 8.3 `draw_sketch` (OI-05)
```python
@tool(response_format="content_and_artifact")
def draw_sketch(scene: str, subjects: str, composition: str) -> tuple[str, dict]:
    """학생이 정한 장면을 흑백 선으로 그린 아이디어 스케치를 만든다.
    scene: 장면 한 문장, subjects: 주요 소재, composition: 배치·구도.
    학생이 장면을 정했거나 결정을 맡겼을 때만 쓴다. 정하지 않았으면 먼저 무엇을 그릴지 1개 묻는다.
    수정 요청이면 앞선 스케치의 장면에 바뀐 점을 반영해 다시 부른다."""
```
| 단계 | 내용 |
|---|---|
| 그리기 | 채팅 모델을 1회 `invoke`한다. 스케치 지침: `viewBox="0 0 400 300"`, 흰 배경에 검은 선(`stroke="#3a2e2a"`, `fill="none"` 위주), 기본 도형만, 글자 없음, 사람은 단순한 형태, 요소 30개 안팎, 색칠하지 않음(학생이 직접 칠할 부분). 응답에서 첫 `<svg …>…</svg>`를 꺼낸다. |
| 정제 | `xml.etree.ElementTree`로 파싱해 루트가 `svg`인지 확인한다. 허용 태그(`svg`, `g`, `path`, `line`, `polyline`, `polygon`, `rect`, `circle`, `ellipse`) 밖의 요소와 `on…`·`href`·`style` 속성을 지운다. `SKETCH_MAX_CHARS`를 넘거나 파싱에 실패하면 실패로 본다. 루트 `svg`에 `fill="none"`, `stroke="#3a2e2a"`가 없으면 기본값으로 넣는다(모델이 도형의 fill을 빠뜨리면 검게 칠해짐). 아트메이트 `artmate/sketch.py`의 정제 함수를 옮긴다. |
| 반환 | 모델용 본문: "스케치를 그렸습니다: (장면)". artifact: `{svg, scene}` → `sketch` 이벤트 |
| 표시 | 브라우저는 SVG를 `data:image/svg+xml` 주소의 `<img>`로만 보여 준다. `<img>`로 넣은 SVG는 스크립트가 실행되지 않으므로 정제와 이중 방어가 된다. 아래에 "몽글이가 그린 참고 스케치예요. 내 그림은 직접 그려 보세요."를 붙인다. |
| 실패 | "지금은 스케치를 그릴 수 없어요"를 모델용 본문으로 돌려주고, 에이전트가 말로 장면을 정리해 준다. |

- 표현 에이전트의 한 번 답에서 스케치는 텍스트 답과 함께 나온다. 생성 횟수 제한은 없다(spec NFR-05).

---

## 9. 퀴즈 노드 (교재 8장 구조화 출력)

아트메이트 `artmate/quiz.py`의 모델과 출제 지침을 옮긴다.

```python
class QuizItem(BaseModel):
    question: str
    options: list[str] = Field(min_length=4, max_length=4)
    answer_index: int = Field(ge=0, le=3)
    explanation: str

class Quiz(BaseModel):
    items: list[QuizItem] = Field(min_length=2, max_length=3)
```
- 대화 이력을 "학생: … / 몽글이: …" 텍스트로 정리해 `with_structured_output(Quiz)`로 1회 호출한다. 이미지는 보내지 않고 `(그림을 함께 올림)` 표시만 넣는다.
- 출제 지침: 대화에서 다룬 관찰·감상·표현 내용 중심, 대화에 없는 사실 금지, 암기형(작가명·제목)은 최대 1문항, 지문에 정답 암시 금지, 선택지 길이 비슷하게, 정답 위치 다양하게, 초등 5~6학년 어휘, 해설은 존댓말.
- 마지막 퀴즈 요청 메시지를 뺀 학생 메시지가 `QUIZ_MIN_STUDENT_MESSAGES`개보다 적으면 모델을 부르지 않고 `text` 이벤트로 "조금 더 이야기를 나눈 뒤에 퀴즈를 내 볼게요. 먼저 그림을 함께 볼까요?"를 보낸다.
- **퀴즈 카드(화면)**: 문항마다 선택지 버튼 4개. 누르면 바로 정답·오답 색(mint/blush 틴트 + "정답이에요"/"다시 생각해 봐요" 글자)과 해설을 보이고, 그 문항의 버튼을 잠근다. 정답 판정은 브라우저에서 한다.

---

## 10. 프롬프트 설계

```
에이전트 시스템 프롬프트 = base(P1~P8) + 해당 에이전트 지침
supervisor 프롬프트    = 분류 기준(§6.3)
퀴즈·스케치 프롬프트    = 각자 독립 지침
```

| 블록 | 핵심 내용 |
|---|---|
| base | 몽글이의 정체성(초등 5~6학년 미술 친구), 항상 존댓말(학생이 반말을 써도 따라가지 않음), 발문 중심(의견 요청·결정 위임·반복 요청에는 먼저 구체적으로 답한 뒤 질문 1개), 한 번에 질문 1개·응답 끝에, 짧은 문장·쉬운 낱말·용어는 쉬운 말과 함께, 강점 우선·점수 금지, 성취기준 비노출, 사실은 알아도 `web_search`로 확인·출처는 쓰지 않음, AI 경험 꾸며 말하지 않기, 실제로 보이는 그림이 없으면 묘사·평가하지 않고 클립 버튼으로 올려 달라고 안내, 대괄호 시스템 메모(`[앞에서 올린 그림, 지금은 볼 수 없음]` 등)는 답에 옮겨 쓰지 않고 그 형식을 직접 쓰지도 않기(스케치는 도구로만 그림), 개인정보 묻지 않기, 이모지 쓰지 않기, 서식은 짧은 문단과 굵게 표시 정도만 |
| 감상 | 펠드만 4단계(기술 → 분석 → 해석 → 평가), 현재 단계를 기억하고 순서대로. 이미지로 시작하면 작품명·작가를 먼저 밝히지 않고 첫인상·보이는 것부터 묻는다. 누구 작품인지 모르면 첫 질문에서 확인한다. 작가·배경 질문은 `web_search` 후 짧게 설명하고 감상으로 돌아오는 질문 |
| 표현 | ① 발상: 주제 탐색 → 경험·감정·장면 → 소재·구도·재료 계획. ② 피드백: 잘된 점 먼저, 개선은 질문으로, 다음에 할 일을 학생이 정하게. ③ 스케치: 장면이 정해졌거나 결정을 맡기면 `draw_sketch`, 아니면 무엇을 그릴지 1개 질문, 그린 뒤 바꾸고 싶은 점을 묻는다. 필요하면 `search_curriculum`으로 초등 수준 확인 |
| 용어 | `search_curriculum`으로 확인 → 쉬운 말 정의 1~2문장 → 생활 속 예 → 확인 질문 1개 |
| 생각 | 인사에는 몽글이 소개와 할 수 있는 일(감상·표현·스케치·용어·퀴즈)을 짧게. 미술 밖 질문은 1~2문장으로 답하거나 도울 수 없음을 밝히고 미술 활동으로 안내하는 질문 |

- **지시문 문체**: 모든 지시문은 "몽글이는 ~한다" 같은 3인칭 평서체로 쓴다. 반말 명령형 지시문의 말투가 학생 답으로 옮겨지는 문제를 아트메이트 T5에서 확인했다.
- 아트메이트 `artmate/prompts/base.py`, `activities.py`, `quiz.py`, `cards.py`(스케치 부분)의 검증된 문구를 출발점으로 쓴다.

---

## 11. 화면 설계 (`frontend/`)

### 11.1 레이아웃
```
┌──────────────────────────────────────────────┐
│ [몽글이 마크] 몽글            [새 대화] [몽글 소개] │  상단 바 (고정, 64px)
├──────────────────────────────────────────────┤
│                                              │
│   (빈 상태) 몽글이 전신 · 인사말 · 추천 칩 5개    │  메시지 영역
│   (대화 중) 말풍선 · 썸네일 · 출처 · 스케치 · 퀴즈 │  ← 이 영역만 스크롤
│                                              │
├──────────────────────────────────────────────┤
│ [첨부 미리보기 ✕]                              │  입력 영역 (고정)
│ (📎) [궁금한 것을 적어 보세요        ] (전송)    │
│ 얼굴이나 이름표가 보이는 사진은 올리지 마세요.     │
└──────────────────────────────────────────────┘
```
- 전체 높이 `100dvh`, 세로 3단 그리드. 페이지 자체는 스크롤하지 않는다(spec FR-01).
- 대화 열 최대 너비 820px, 가운데 정렬. 900px 이하에서는 좌우 여백만 줄인다.
- 아이콘은 디자인 시스템 규칙대로 직접 그린 인라인 SVG 선 아이콘(클립, 종이비행기)을 쓴다. 위 그림의 이모지는 설명용이다.

### 11.2 디자인 시스템 적용

| 요소 | 디자인 시스템 기준 |
|---|---|
| 색·서체·간격·모서리·그림자 | `design/tokens.css`를 `styles.css` 맨 앞에 그대로 옮겨 CSS 변수로 사용 |
| 말풍선 | `design/components/ChatBubble/` — 몽글이는 왼쪽 `sky-soft`, 학생은 오른쪽 `surface-card`. 몽글이 아바타는 말풍선 위쪽 시작점에 맞추고, 꼬리(6px 모서리)도 아바타 쪽인 왼쪽 위에 둔다(디자인 시스템은 왼쪽 아래) |
| 입력 영역 | `design/components/ChatComposer/` — 알약 모양 입력 바, 전송 버튼만 `berry` |
| 버튼·칩 | `design/components/Button/` — "새 대화"는 보조 버튼, 추천 질문은 칩 |
| 마스코트 | `design/assets/Brand/mongle-mascot.svg` — 빈 상태는 전신, 몽글이 말풍선 옆은 40px 원 |
| 입력 중 표시 | 점 3개가 통통 튀는 애니메이션, `prefers-reduced-motion`이면 끔 |
| 말투 | 디자인 시스템의 반말 예시 문구는 모두 존댓말로 바꾼다(spec P7) |

### 11.3 화면 동작 (`app.js`)

| 기능 | 동작 |
|---|---|
| 추천 칩 | 누르면 입력창에 문장을 채우고 포커스. 바로 보내지는 않음 |
| 이미지 첨부 | 클립 버튼 또는 메시지 영역에 끌어다 놓기. JPG/PNG만 허용하고 아니면 안내. `<canvas>`로 긴 변 1024px, JPEG 0.85로 줄인 데이터 URL을 만들어 미리보기에 표시. 다음 전송에 1회 첨부 후 비움. **그림을 줄이는 동안에는 전송을 잠근다**(준비가 끝나기 전에 보내면 그림이 빠지고 다음 메시지에 붙는 문제). 새 대화를 누르면 준비 중인 그림도 취소한다 |
| 전송 | Enter로 전송, Shift+Enter 줄바꿈. 응답 중에는 입력과 전송 버튼을 잠근다 |
| 스트림 읽기 | `fetch` + `ReadableStream`으로 NDJSON을 줄 단위로 읽어 §5.2 표대로 처리 |
| 글자 표시 | HTML을 이스케이프한 뒤 `**굵게**`와 줄바꿈만 변환한다(라이브러리 없음, 스크립트 삽입 방지) |
| 새 대화 | 이력·첨부·`prev_route`를 비우고 빈 상태로 돌아감. 확인 창 없음 |
| 오류 | 네트워크 오류·`error` 이벤트는 오류 말풍선과 "다시 보내기" 버튼. 누르면 마지막 학생 메시지를 다시 보냄 |
| 저장 | 대화는 메모리(자바스크립트 변수)에만 둔다. `localStorage`에 저장하지 않으므로 새로 고치면 사라진다(spec NFR-01) |

### 11.4 소개 페이지 (`/about/`, 3단계)
`design/components/LandingPage/preview.html`의 히어로·기능 카드·교사 안내 스타일을 가져와 `frontend/about/index.html` 정적 페이지로 만든다(spec §5.2).
- 구성: 상단 바(로고, "대화로 돌아가기" 보조 버튼) → 히어로("대화 시작하기" 주 버튼, 화면에 berry 하나) → 몽글이가 하는 일 카드 5개(감상·표현·스케치·용어·퀴즈) → 대상(초등 5~6학년, 표현·감상 영역 연계) → "이렇게 물어보세요" 예시 칩(누르지 않는 표시용) → 안전 원칙(저장하지 않음, 개인정보를 묻지 않음, 참고 스케치는 직접 그리기 위한 것) → 바닥글.
- 스타일: `../styles.css`(토큰·공통)를 그대로 쓰고, 소개 페이지 전용 규칙은 `about/about.css`에 둔다. 채팅 화면은 바꾸지 않는다(채팅의 `body { overflow: hidden }`은 소개 페이지에서만 `body.about`으로 풀어 스크롤).
- 아이콘은 시스템의 선 아이콘(눈·붓·책·체크)을 쓰고, 스케치는 같은 규칙(24px 격자, 2px 선)으로 그린 연필 아이콘을 쓴다. 문구는 존댓말.

---

## 12. 아트메이트 코드 재사용

| 몽글 파일 | 참고할 아트메이트 파일 | 바꿀 점 |
|---|---|---|
| `mongle/agent_loop.py` | `artmate/agent.py` | 스트림릿 대신 `get_stream_writer`로 이벤트 출력, 동작 보기 기록 삭제 |
| `mongle/tools/curriculum.py` | `artmate/tools/curriculum.py` (`CODE_RE` 포함) | Chroma 대신 JSON + 코사인, 학교급 인자 삭제 |
| `mongle/tools/web.py` | `artmate/tools/web.py` | 거의 그대로 |
| `mongle/tools/sketch.py` | `artmate/sketch.py` | 카드 입력 대신 도구 인자, 횟수 상한 삭제 |
| `mongle/quiz.py` | `artmate/quiz.py` | 최소 질문 조건 상수명만 변경 |
| `mongle/prompts/*` | `artmate/prompts/*` | 초등 고정, 활동 지침 → 에이전트 지침, 존댓말 유지 |
| `mongle/llm.py`, `config.py` | 같은 이름의 파일 | 스트림릿 관련 내용 삭제 |

---

## 13. 오류 처리

| 상황 | 처리 |
|---|---|
| API 키 없음 | `/api/health`가 키 상태를 알려 주고, `/api/chat`은 `error` 이벤트로 학생용 안내 |
| Gemini 호출 실패·사용량 초과 | `error` 이벤트, 브라우저에 "다시 보내기" |
| supervisor 실패 | `prev_route` 또는 `chat`으로 진행 (§6.3) |
| 교육과정 검색 실패 | 도구가 "근거를 찾지 못함" 반환, 대화 계속 |
| 웹 검색 실패 | 도구가 "검색 실패" 반환, 확인된 정보만으로 짧게 답 |
| 스케치 실패 | 도구가 실패 문구 반환, 말로 장면 정리(글 답은 그대로). 브라우저에서 스케치 이미지를 표시하지 못하면 이미지와 안내 문구만 지움 |
| 퀴즈 실패 | `error` 이벤트, 다시 요청 가능 |
| 시간 초과 | Gemini는 `LLM_TIMEOUT`·`LLM_MAX_RETRIES`, 타빌리는 `WEB_TIMEOUT`. 넘으면 위의 실패 경로를 따름 |
| 요청 형식 오류·빈 메시지 | 400(빈 학생 메시지 = 글도 그림도 없음 포함). 브라우저는 "보낸 내용을 확인하지 못했어요. 다시 보내 주세요." |
| 그림 크기 초과 | 413(`MAX_IMAGE_CHARS` 또는 Vercel 4.5MB 제한). 브라우저는 "그림이 너무 커요. 다른 그림을 올려 주세요." |
| 스트림 중간 끊김 | `done` 없이 끝나거나 `STREAM_IDLE_MS` 동안 응답이 없으면 브라우저가 부분 답을 지우고 오류 말풍선과 "다시 보내기"를 보이며 입력창 잠금을 푼다 |
| 공통 | 학생 화면에는 존댓말 안내 한 줄만 보이고 예외 내용은 서버 로그에만 남긴다. 입력창은 항상 다시 쓸 수 있게 된다 |

---

## 14. 검증 방법

| 대상 | 방법 |
|---|---|
| SVG 정제, 코사인 검색 순위, 이력 변환(최근 이미지만·연속 학생 메시지 합치기), 출처 합치기, NDJSON 형식, supervisor 실패 시 대체 분류, 도구 강제 라운드, 퀴즈 노드 | `pytest` (가짜 모델·가짜 임베딩, API 호출 없음) |
| 오류 경로(§13) | `tests/test_errors.py`(Gemini·타빌리 실패·시간 초과, 형식·크기·빈 메시지, 스케치·퀴즈 실패) |
| 화면: 그림 첨부·오류 경로 | `tests/test_browser.py` → Edge 헤드리스 + 가짜 `fetch`(첨부 직후 전송, 첫 메시지 그림, 끊김·멈춤·413·400·네트워크·스케치 표시 실패) |
| 시나리오 S1~S10 | spec 인수 기준 점검표(tasks T8)와 최종 시연 점검표(tasks T10)로 화면에서 수동 확인 |
| 분류·도구 호출 | 브라우저 콘솔의 `[route]`(시연용으로 유지), 서버 로그의 `route=… sketch_now=…`, `라운드 N: 도구 호출 […]` |

1단계 화면 개발에 쓴 임시 `/api/chat`은 T3에서 실제 그래프로 완전히 교체했고, 가짜 응답 모드나 설정 스위치는 코드에 남기지 않았다. 시연 리허설은 실제 모델(Flash-Lite)로 한다.

---

## 15. 미결 사항 처리 현황

| ID | 내용 | 결정 |
|---|---|---|
| OI-01 | 모델명 | `gemini-3.5-flash-lite`, `gemini-embedding-001`, 환경 변수로 교체 가능 (§2) |
| OI-02 | 구조·로컬 실행 | 루트 `app.py` + `frontend/` mount, 로컬 `uvicorn`, `vercel.json` maxDuration 60초 (§3) |
| OI-03 | 스트림 형식 | NDJSON 이벤트 7종, 이미지는 최근 1장만 전송 (§5) |
| OI-04 | 분류 기준 | 규칙 8개, 이미지 포함, 실패 시 대체 (§6.3) |
| OI-05 | SVG 정제·스케치 지침 | 허용 태그 목록, `<img>` 표시 이중 방어 (§8.3) |
| OI-06 | 신뢰 도메인 | 아트메이트 6곳 그대로 (§8.2) |
| OI-07 | 도구 호출 상한 | 3라운드 + 마무리 1회 (§4, §7) |

---

## 변경 이력

| 날짜 | 버전 | 내용 |
|---|---|---|
| 2026-12-08 | v1.0 | 몽글 설계 초안: FastAPI + 정적 화면 + 랭그래프(노드 6, 도구 3), NDJSON 스트림, 브라우저 이력 보관, JSON 임베딩 검색, SVG 스케치 도구 |
| 2026-12-08 | v1.1 | 가짜 응답 모드(`FAKE_LLM`) 삭제: 배포에서 쓰지 않는 분기를 남기지 않기 위해 1단계 임시 `/api/chat`으로 대체하고 2단계에서 완전히 교체 (§14) |
| 2026-12-08 | v1.2 | T3 점검 반영. §5.1 이전 그림 표시를 `[앞에서 올린 그림, 지금은 볼 수 없음]`으로 변경(모델이 `(앞에서 올린 그림)`을 답에 옮겨 쓰고 보지 않은 그림을 칭찬함) / §10 base에 보이지 않는 그림 묘사 금지·시스템 메모 비노출 / §6.3 supervisor 입력을 [이전 대화]·[분류할 학생 메시지]·[이번 메시지의 그림]으로 분리, 짧은 감탄·인사는 chat, `prev_route` 유지는 몽글이 직전 질문에 대한 답일 때만, 이미지 규칙은 이번 메시지에 그림이 있을 때만("야"가 appreciation으로 분류됨) / §2·§4 생각 수준 `minimal` 명시와 모델 객체 재사용(첫 글자까지 약 10초) / §11.2 몽글이 아바타·말풍선 꼬리를 위쪽에 맞춤 |
| 2026-12-08 | v1.3 | T4·T5 점검 반영. §11.3 그림을 줄이는 동안 전송 잠금(첨부 직후 보내면 그림이 빠져 "그림을 올려 달라"는 답이 나옴) / §5.3 요청별 이미지 유무·크기 로그 / §6.3 규칙 3에 "자기 작품이라고 밝히는 말" 포함, 규칙 6보다 우선("직접 그린 작품이에요"가 감상으로 이어짐) / §5.1 스케치·퀴즈 기록을 대괄호 시스템 메모 형식으로 |
| 2026-12-08 | v1.4 | T6: §8.3 정제 시 루트에 기본 `fill="none"`·`stroke` 지정(실제 생성에서 도형의 fill이 빠져 검게 칠해짐) / T7: §9 출제 재료 조건의 학생 메시지 수에서 마지막 퀴즈 요청 메시지는 세지 않음 |
| 2026-12-08 | v1.5 | S4 점검 반영: §6.1·§6.3 `Route.sketch_now` 추가, §7 `force_tool`로 첫 라운드 `draw_sketch` 강제·다음 라운드 도구 없음, 라운드별 도구 호출 로그 / §10 대괄호 메모 형식을 직접 쓰지 않기. 결정 위임("알아서 스케치해줘")에 모델이 도구 없이 `[아이디어 스케치를 그림: …]`을 글로 써서 그림이 나오지 않음 |
| 2026-12-08 | v1.6 | T8 오류 처리: §4 `LLM_TIMEOUT`·`LLM_MAX_RETRIES`·`WEB_TIMEOUT`·`MAX_IMAGE_CHARS`·`STREAM_IDLE_MS` 추가, §13 시간 초과·빈 메시지(400)·그림 크기(413)·스트림 끊김·스케치 표시 실패·공통 원칙. 재시도 기본값 6과 시간 제한 없는 검색이 Vercel 60초를 넘겨 스트림을 끊을 수 있음 |
| 2026-12-08 | v1.7 | T8 점검 반영: §6.4·§7 용어 노드도 첫 라운드 `search_curriculum` 강제(S8 점검에서 검색 없이 답함) / §5.1 연속된 학생 메시지를 하나로 합쳐 전송(오류 뒤 재입력 시 학생 메시지가 연달아 남음) |
| 2026-12-08 | v1.9 | T10 최종 점검: 상태를 "구현 완료"로, §3 디렉터리 구조에 `pytest.ini`·`about/about.css`·`tests/` 구성 반영, §14 검증 방법을 최종 테스트 구성(오류 경로·브라우저 점검·로그)으로 갱신 |
| 2026-12-08 | v1.8 | spec v1.2 반영: §11.4 소개 페이지 구성(카드 5개·대상·질문 예시·안전 원칙), 전용 `about/about.css`, 채팅 화면 불변, 연필 아이콘 |
