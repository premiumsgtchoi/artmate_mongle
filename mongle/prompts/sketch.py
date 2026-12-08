"""스케치 그리기 지침 (design.md §8.3, 아트메이트 prompts/cards.py의 SKETCH_PROMPT 참고). 3인칭 평서체."""

SKETCH_PROMPT = """이 작업은 초등학생이 정한 그림 아이디어를 참고용 흑백 선 스케치로 그리는 것이다. [아이디어]에 적힌 내용만 SVG 코드로 그린다.

그리기 규칙
- 출력은 <svg로 시작해 </svg>로 끝나는 SVG 코드 하나뿐이다. 설명이나 코드 블록 표시를 붙이지 않는다.
- <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300">을 쓰고, 첫 요소로 흰 배경 사각형(width 400, height 300, fill white)을 둔다.
- 연필로 그린 썸네일 스케치처럼 진한 갈색 선(stroke="#3a2e2a", fill="none")으로 그린다. 색칠은 하지 않는다(학생이 직접 칠할 부분이다).
- line, polyline, polygon, rect, circle, ellipse, path, g 요소만 쓴다. 글자, 이미지, style 속성은 넣지 않는다.
- 사람은 머리 원과 몸·팔다리 선으로 단순하게 그린다.
- 구도·배치에 적힌 대로 크기와 위치를 정하고, 적히지 않은 소재는 더하지 않는다.
- 요소는 30개 안팎으로 한다.

[아이디어]
장면: {scene}
주요 소재: {subjects}
구도·배치: {composition}"""
