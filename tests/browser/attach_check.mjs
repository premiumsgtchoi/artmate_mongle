// 브라우저 점검: 대화 첫 메시지에 그림, 첨부 직후 바로 전송, 새 대화로 준비 취소.
// Edge 헤드리스를 CDP로 조종하고, 페이지의 fetch를 가로채 서버(Gemini)를 부르지 않는다.
// 사용: node attach_check.mjs <기본 주소> <Edge 경로> <프로필 폴더>  → 결과 JSON 한 줄
import { spawn } from 'node:child_process';

const [base, edgePath, profile] = process.argv.slice(2);
const port = 9400 + Math.floor(Math.random() * 400);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const edge = spawn(edgePath, ['--headless=new', '--disable-gpu', `--remote-debugging-port=${port}`,
  `--user-data-dir=${profile}`, 'about:blank'], { stdio: 'ignore' });

let ws, id = 0;
const pending = new Map();
const cdp = (method, params = {}) => new Promise((resolve) => {
  const i = ++id; pending.set(i, resolve); ws.send(JSON.stringify({ id: i, method, params }));
});
const js = async (expression) => {
  const r = await cdp('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails));
  return r.result.value;
};
const results = [];
const check = (name, ok, detail = '') => results.push({ name, ok: !!ok, detail });

// 큰 사진을 만들어 파일 입력에 넣는다 (change 이벤트까지 같은 작업 안에서 실행)
const ATTACH = `(async () => {
  const c = document.createElement('canvas'); c.width = 3000; c.height = 2250;
  const x = c.getContext('2d'); const d = x.createImageData(c.width, c.height);
  for (let i = 0; i < d.data.length; i += 4) { d.data[i] = (i * 7) & 255; d.data[i+1] = (Math.random() * 255) | 0; d.data[i+2] = (i >> 9) & 255; d.data[i+3] = 255; }
  x.putImageData(d, 0, 0);
  window.__photo = await new Promise(r => c.toBlob(r, 'image/jpeg', 0.95));
})()`;
const SEND_PHOTO_NOW = `(() => {
  const dt = new DataTransfer(); dt.items.add(new File([window.__photo], 'photo.jpg', { type: 'image/jpeg' }));
  const f = document.getElementById('file'); f.files = dt.files; f.dispatchEvent(new Event('change'));
  const state = { disabled: document.getElementById('send').disabled, notice: document.getElementById('notice').textContent };
  document.getElementById('input').dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
  document.getElementById('send').click();
  state.sentWhileLoading = window.__bodies.length;
  return state;
})()`;
const waitPreview = `(async () => { for (let i = 0; i < 100; i++) { if (!document.getElementById('preview').hidden) return true; await new Promise(r => setTimeout(r, 100)); } return false; })()`;

try {
  let target;
  for (let i = 0; i < 60 && !target; i++) {
    await sleep(250);
    try { target = (await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()).find((t) => t.type === 'page'); } catch {}
  }
  ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((r) => ws.addEventListener('open', r));
  ws.addEventListener('message', (m) => { const d = JSON.parse(m.data); if (d.id && pending.has(d.id)) { pending.get(d.id)(d.result); pending.delete(d.id); } });
  await cdp('Page.navigate', { url: base });
  await sleep(2000);
  // fetch 가로채기: 요청 본문을 기록하고 고정 NDJSON을 돌려준다
  await js(`window.__bodies = []; window.fetch = async (u, o) => { window.__bodies.push(JSON.parse(o.body));
    return new Response('{"type":"route","value":"appreciation"}\\n{"type":"text","delta":"무엇이 보이나요?"}\\n{"type":"done"}\\n'); };`);
  await js(ATTACH);

  // 1) 새 대화 첫 메시지: 칩으로 글을 채운 뒤 그림 첨부 직후 바로 전송 시도
  await js(`document.querySelectorAll('.chip')[0].click()`);
  const now = await js(SEND_PHOTO_NOW);
  check('첨부 직후: 전송 버튼 잠김', now.disabled, JSON.stringify(now));
  check('첨부 직후: 준비 중 안내', now.notice.includes('준비'), now.notice);
  check('첨부 직후: Enter·클릭으로 보내지지 않음', now.sentWhileLoading === 0);
  check('그림 준비 완료 후 미리보기', await js(waitPreview));
  await js(`document.getElementById('send').click()`);
  await sleep(800);
  const first = await js(`window.__bodies[0] || null`);
  check('첫 메시지 요청에 그림 포함', first && first.messages.length === 1 && first.messages[0].text === '그림 같이 감상해요'
    && String(first.messages[0].image).startsWith('data:image/jpeg'), first && JSON.stringify({ n: first.messages.length, text: first.messages[0].text, image: !!first.messages[0].image }));

  // 2) 그림 준비 중에 새 대화 → 준비하던 그림은 붙지 않는다
  await js(`(() => { const dt = new DataTransfer(); dt.items.add(new File([window.__photo], 'p.jpg', { type: 'image/jpeg' }));
    const f = document.getElementById('file'); f.files = dt.files; f.dispatchEvent(new Event('change'));
    document.getElementById('reset').click(); })()`);
  await sleep(3000);
  const after = await js(`({ preview: !document.getElementById('preview').hidden, sendDisabled: document.getElementById('send').disabled, empty: !!document.getElementById('empty') })`);
  check('새 대화가 준비 중인 그림을 취소', !after.preview && after.sendDisabled && after.empty, JSON.stringify(after));
} catch (e) {
  check('실행 오류', false, String(e));
} finally {
  console.log(JSON.stringify(results));
  try { ws && ws.close(); } catch {}
  edge.kill();
  process.exit(0);
}
