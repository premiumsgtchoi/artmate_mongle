// 브라우저 오류 경로 점검: 스트림 중간 끊김, 응답 멈춤(시간 초과), 413·400, 네트워크 실패, error 이벤트, 스케치 표시 실패.
// 페이지의 fetch를 경우마다 가짜 응답으로 바꿔 서버(Gemini)를 부르지 않는다.
// 사용: node error_check.mjs <기본 주소> <Edge 경로> <프로필 폴더>  → 결과 JSON 한 줄
import { spawn } from 'node:child_process';

const [base, edgePath, profile] = process.argv.slice(2);
const port = 9800 + Math.floor(Math.random() * 150);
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

// 경우별 가짜 fetch (페이지 안에서 실행할 코드)
const FAKES = {
  cut: `async () => new Response(new ReadableStream({ start(c) {
      c.enqueue(new TextEncoder().encode('{"type":"route","value":"chat"}\\n{"type":"text","delta":"안녕하세요, 저는"}\\n'));
      setTimeout(() => c.close(), 50); } }))`,
  stall: `async () => new Response(new ReadableStream({ start(c) {
      c.enqueue(new TextEncoder().encode('{"type":"route","value":"chat"}\\n')); } }))`,
  big: `async () => new Response('{"detail":"그림이 너무 커요."}', { status: 413 })`,
  bad: `async () => new Response('{"detail":"요청 형식이 올바르지 않습니다."}', { status: 400 })`,
  offline: `async () => { throw new TypeError('Failed to fetch'); }`,
  errorEvent: `async () => new Response('{"type":"route","value":"chat"}\\n{"type":"error","message":"지금은 답을 만들 수 없어요. 잠시 뒤 다시 보내 주세요."}\\n')`,
  badSketch: `async () => new Response('{"type":"route","value":"expression"}\\n{"type":"text","delta":"참고 스케치를 그렸어요."}\\n{"type":"sketch","svg":"<svg><broken","scene":"바닷가"}\\n{"type":"done"}\\n')`,
};

async function send(kind, text) {
  await js(`(() => { window.fetch = ${FAKES[kind]}; const i = document.getElementById('input');
    i.value = ${JSON.stringify(text)}; i.dispatchEvent(new Event('input')); document.getElementById('send').click(); })()`);
}
const state = `(() => {
  const err = [...document.querySelectorAll('.row.err')].pop();
  return { errCount: document.querySelectorAll('.row.err').length,
    err: err ? err.querySelector('.bub').textContent : null, retry: err ? !!err.querySelector('button') : false,
    inputEnabled: !document.getElementById('input').disabled, rows: document.querySelectorAll('.row.bot:not(.err)').length,
    lastBot: ([...document.querySelectorAll('.row.bot:not(.err) .bub')].pop() || {}).textContent || '' };
})()`;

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
  await js(`window.MONGLE_STREAM_IDLE_MS = 600`);   // 응답 멈춤 점검을 위해 짧게

  const cases = [
    ['cut', '스트림 중간 끊김', '지금은 답을 만들 수 없어요. 잠시 뒤 다시 보내 주세요.', 800],
    ['stall', '응답 멈춤(시간 초과)', '지금은 답을 만들 수 없어요. 잠시 뒤 다시 보내 주세요.', 1500],
    ['big', '그림 크기 413', '그림이 너무 커요. 다른 그림을 올려 주세요.', 500],
    ['bad', '형식 오류 400', '보낸 내용을 확인하지 못했어요. 다시 보내 주세요.', 500],
    ['offline', '네트워크 실패', '지금은 답을 만들 수 없어요. 잠시 뒤 다시 보내 주세요.', 500],
    ['errorEvent', 'error 이벤트', '지금은 답을 만들 수 없어요. 잠시 뒤 다시 보내 주세요.', 500],
  ];
  for (const [kind, name, expected, wait] of cases) {
    const before = await js(state);
    await send(kind, name + ' 테스트');
    await sleep(wait);
    const s = await js(state);
    check(`${name}: 안내 한 줄 + 다시 보내기`, s.errCount === before.errCount + 1 && s.err === expected && s.retry, JSON.stringify(s));
    check(`${name}: 입력창 잠금 해제`, s.inputEnabled);
    check(`${name}: 부분 답이 남지 않음`, s.rows === before.rows, `${before.rows} → ${s.rows}`);
  }

  // 다시 보내기로 회복
  await js(`window.fetch = async () => new Response('{"type":"route","value":"chat"}\\n{"type":"text","delta":"다시 이야기해요."}\\n{"type":"done"}\\n');
    [...document.querySelectorAll('.row.err button')].pop().click();`);
  await sleep(500);
  const back = await js(state);
  check('다시 보내기로 대화 이어 감', back.lastBot === '다시 이야기해요.' && back.inputEnabled, JSON.stringify(back));

  // 스케치 표시 실패: 글 답은 유지, 이미지와 안내 문구만 지움
  await send('badSketch', '스케치 표시 실패 테스트');
  await sleep(800);
  const sk = await js(`(() => { const b = [...document.querySelectorAll('.row.bot:not(.err) .bub')].pop();
    return { text: b.querySelector('div').textContent, img: !!b.querySelector('img.sketch'), note: !!b.querySelector('.sketch-note') }; })()`);
  check('스케치 표시 실패: 글 답 유지', sk.text === '참고 스케치를 그렸어요.' && !sk.img && !sk.note, JSON.stringify(sk));

  // 오류 뒤 다시 보내기 대신 새 메시지: 연속된 학생 메시지는 하나로 합쳐 보낸다
  await send('offline', '끊긴 첫 메시지');
  await sleep(500);
  await js(`(() => { window.__last = null; window.fetch = async (u, o) => { window.__last = JSON.parse(o.body);
      return new Response('{"type":"route","value":"chat"}\\n{"type":"text","delta":"네, 이어서 말씀해 주세요."}\\n{"type":"done"}\\n'); };
    const i = document.getElementById('input'); i.value = '이어서 보낸 메시지'; i.dispatchEvent(new Event('input'));
    document.getElementById('send').click(); })()`);
  await sleep(500);
  const merged = await js(`(() => { const m = window.__last.messages; return { last: m[m.length - 1],
    consecutive: m.some((x, k) => k > 0 && x.role === 'user' && m[k - 1].role === 'user'),
    bubbles: [...document.querySelectorAll('.row.me .bub')].slice(-2).map(b => b.textContent) }; })()`);
  check('연속 학생 메시지 합쳐 전송', !merged.consecutive && merged.last.role === 'user'
    && merged.last.text === '끊긴 첫 메시지\n이어서 보낸 메시지', JSON.stringify(merged));
  check('화면 말풍선은 그대로 둘', merged.bubbles.join('|') === '끊긴 첫 메시지|이어서 보낸 메시지', merged.bubbles.join('|'));
} catch (e) {
  check('실행 오류', false, String(e));
} finally {
  console.log(JSON.stringify(results));
  try { ws && ws.close(); } catch {}
  edge.kill();
  process.exit(0);
}
