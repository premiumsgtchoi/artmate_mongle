몽글은 초등학생의 미술 학습을 돕는 대화형 챗봇 브랜드입니다. 학생이 자기 그림이나 감상하고 싶은 작품을 올리면, 마스코트 **몽글이**가 정답을 알려 주기보다 생각을 넓히는 질문으로 함께 탐색합니다. 화면은 크림색 바탕 위에 부드러운 파스텔 도형과 둥근 서체를 써서, 깔끔하고 간결하면서도 어린이에게 친근하게 보이도록 합니다.

## Content fundamentals

- **두 가지 목소리를 구분합니다.** 몽글이(챗봇·마스코트)는 학생에게 다정한 반말로 말합니다: "안녕! 나는 몽글이야. 오늘은 어떤 그림을 보여 줄래?" 버튼, 안내문, 설명 문단 등 서비스의 목소리는 해요체를 씁니다: "그림을 올리고 궁금한 것을 물어보세요."
- **질문으로 이끕니다.** 몽글이의 답은 칭찬 한 문장 → 관찰 질문 → 다음 행동 제안 순서로 짧게 씁니다. 평가어("잘 그렸다/못 그렸다")보다 관찰어("노란색이 화면을 환하게 만들어")를 씁니다.
- **미술 용어는 쉬운 말과 함께** 씁니다: "명암(밝고 어두운 정도)". 교사용 문구에서만 교육과정 영역명(미적 체험, 표현, 감상)을 그대로 씁니다.
- 문장은 짧게, 한 문단은 두세 문장까지 씁니다. 느낌표는 몽글이의 인사와 헤드라인에만 씁니다.
- 이모지는 쓰지 않습니다. 감정 표현은 마스코트 그림과 문장으로 합니다.

## Visual foundations

**Color.** 기본 바탕은 `surface-100`(크림), 섹션 교차 띠는 `surface-200`, 카드·입력창은 `surface-card`입니다. 본문과 제목은 언제나 `ink`로 씁니다. 브랜드를 대표하는 색은 `butter`(마스코트 몸)이며, `sky`·`blush`·`mint`는 도형과 장식에만 씁니다. 카드 배경은 각 색의 `*-soft` 틴트를 씁니다. 행동을 요구하는 요소(주 버튼, 전송 버튼)에만 `berry` 바탕에 `on-berry` 글자를 씁니다. 한 화면에서 `berry`를 쓰는 버튼은 하나가 원칙입니다.

**Contrast.** `ink`는 모든 바탕과 파스텔 위에서 7:1 이상입니다. `ink-muted`는 `surface-*`와 `*-soft` 틴트 위에서만 씁니다(진한 파스텔 위에서는 4.5:1 미만). 포커스 링은 `focus` 3px 실선, 2px 간격으로 모든 바탕에서 3:1 이상을 유지합니다.

**Type.** 제목·버튼·칩은 `display` 패밀리(Jua, Google Fonts), 본문은 `body` 패밀리(Gowun Dodum, Google Fonts)를 씁니다. 히어로 제목은 `display-xl`, 섹션 제목은 `display-l`, 카드 제목은 `title`, 버튼은 `label`, 본문은 `body`·`body-l`, 보조 문구는 `caption`(`ink-muted`)입니다. 두 서체 모두 단일 굵기이므로 굵게(bold) 처리하지 말고 크기와 서체로 위계를 만듭니다.

**Shape & radius.** 모서리는 크게 둥글립니다. 버튼·칩·입력 바는 `radius-pill`, 카드와 채팅창은 `radius-lg`, 말풍선과 입력 영역은 `radius-md`, 썸네일은 `radius-sm`입니다. 날카로운 직각 모서리는 쓰지 않습니다.

**Spacing.** 섹션 상하 여백은 `space-6`, 섹션 제목과 내용 사이는 `space-4`, 카드 안쪽 여백과 그리드 간격은 `space-3`, 말풍선 사이는 `space-2`입니다. 여백을 넉넉히 두어 한 화면에 한 가지 메시지만 보이게 합니다.

**Shadow & borders.** 카드는 `shadow-soft`로 띄우고, 마우스를 올리면 `shadow-lift`로 살짝 올라옵니다(위로 4px). 구분선이 필요할 때만 `line` 1px을 씁니다. 그라데이션은 쓰지 않습니다.

**Imagery.** 사진 대신 원·알약·반원 같은 둥근 파스텔 도형과 마스코트 몽글이로 화면을 구성합니다. 학생 얼굴 사진은 쓰지 않습니다. 학생 작품 예시는 단순한 도형 그림으로 표현합니다.

**Motion.** 움직임은 짧고 부드럽게(200–300ms, ease-out) 씁니다. 몽글이의 답변 전 "입력 중" 점 세 개가 통통 튀는 애니메이션이 유일한 반복 움직임입니다. `prefers-reduced-motion`이 켜져 있으면 모두 끕니다.

## The mascot

몽글이는 `butter`색 둥근 몸에 `blush`색 베레모를 쓴 이 시스템만의 캐릭터입니다(`assets/Brand/mongle-mascot.svg`). 비율과 색을 바꾸지 말고, 크기만 조절해서 씁니다. 채팅에서는 지름 40px 원 안에 얼굴만 보이게, 히어로에서는 전신을 크게 씁니다. 로고는 마스코트 마크 옆에 `display` 패밀리로 "몽글"을 조판합니다.

## Iconography

아이콘 라이브러리를 쓰지 않고, 이 시스템에서 그린 단순한 선 아이콘(24px 격자, 2px 선, 둥근 끝)을 인라인 SVG로 넣습니다. 선 색은 `ink`, 아이콘 바탕은 `surface-card` 원입니다. 쓰는 아이콘: 눈(감상), 붓(표현), 책(용어), 전구(생각), 클립(이미지 첨부), 종이비행기(전송).

## Layout

랜딩 페이지는 최대 너비 1120px, 좌우 여백 `space-3`의 중앙 정렬 컬럼입니다. 순서는 내비게이션 → 히어로 → 기능 카드 4개 → 이용 방법 3단계 → **대화 시작 섹션(이미지 첨부 + 채팅)** → 교육과정 연계·안전 안내 → 마무리 CTA → 푸터입니다. 대화 시작 섹션은 페이지의 핵심이므로 `surface-200` 띠 위에 채팅창을 가장 크게 놓습니다(`components/LandingPage/preview.html`).

---

## Consuming this system (generated — do not edit)

Every path named below is under `project/` in this design system: read `project/api/tokens.md`, not `api/tokens.md`.

4 components are documented without a runnable `components/bundle.js`: read each component’s card, and its README where it has one (`components/<Comp>/README.md`), and build to those guidelines. Tokens: the values are on `api/tokens.md`; a Slides deck or Design canvas also takes `tokens.json` by file path. On a Design canvas, also copy `tokens.css` to `project/ds/<folder>/tokens.css` in the call that installs this system, and link it in each artboard that uses this system, right after the `support.js` line and before the system’s other stylesheets: `<link rel="stylesheet" href="ds/<folder>/tokens.css">` (with one `../` in front for each folder the artboard is in).

**Read, per thing:** a component’s props, parts and examples: `api/components/<Comp>.md`; token values: `api/tokens.md`; stored assets and their paths: `api/assets/<Group>.md`. After this README, fetch the cards and fonts you need in ONE message as parallel calls — none depends on another.

**Two rules.** Before you use a thing — a component, a token group, an icon, an asset — read its card from the index below; a value you did not read from a card is a guess. `tokens.json`, `manifest.json` and `design-system.json` are sources for tools: hand them over. `components/<Comp>/README.md` and `assets/<Group>/README.md` are the long-form second read a card links to; `SKILL.md` and `artifact-type/` beside them are authoring guidance, not needed to consume the system.

## Index (generated — do not edit)

**Tokens**

- `api/tokens.md` — Every token: surface, text, fill, palette, type, spacing, radius, shadow. (7.5k)

**Icons and assets**

- `api/assets/Brand.md` — 1 file, by asset id. (1.0k)
- `api/assets/Other.md` — 4 files, by asset id. (1.0k)

**Components** (`api/components/<Comp>.md`, 4; 1 of them showcase pages)

- **Actions**: `Button` — 둥근 알약 모양 버튼으로, 행동의 무게에 따라 주 버튼·보조 버튼·질문 칩 세 가지를 씁니다
- **Chat**: `ChatBubble` — 대화창의 말풍선으로, 몽글이(왼쪽)와 학생(오른쪽)을 색과 위치로 구분합니다 · `ChatComposer` — 학생이 그림을 첨부하고 질문을 입력해 보내는 대화창 하단 영역입니다
- **Pages**: `LandingPage` (showcase page) — 몽글 서비스의 첫 화면으로, 브랜드 소개에서 시작해 학생이 그림을 올리고 몽글이와 대화를 시작하는 섹션까지 한 페이지로 이어집니다
