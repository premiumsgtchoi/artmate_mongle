// 몽글 채팅 화면: 메시지 흐름, 이미지 첨부, NDJSON 스트림 표시, 퀴즈 카드 (design.md §5, §11.3)
(function () {
  'use strict';

  var IMAGE_MAX_SIDE = 1024;       // config.py와 같은 값
  var IMAGE_JPEG_QUALITY = 0.85;
  var STREAM_IDLE_MS = 65000;   // design §4. 테스트에서만 window.MONGLE_STREAM_IDLE_MS로 짧게 바꾼다
  var MSG = {
    error: '지금은 답을 만들 수 없어요. 잠시 뒤 다시 보내 주세요.',
    tooBig: '그림이 너무 커요. 다른 그림을 올려 주세요.',
    badRequest: '보낸 내용을 확인하지 못했어요. 다시 보내 주세요.',
    badType: 'JPG나 PNG 그림만 올릴 수 있어요.',
    preparing: '그림을 준비하고 있어요. 잠시만 기다려 주세요.',
    notice: '얼굴이나 이름표가 보이는 사진은 올리지 마세요.'
  };

  var $ = function (id) { return document.getElementById(id); };
  var app = $('app'), msgs = $('msgs'), thread = $('thread'), empty = $('empty'),
      input = $('input'), send = $('send'), attach = $('attach'), file = $('file'),
      preview = $('preview'), notice = $('notice');

  // 대화는 메모리에만 둔다 (새로 고치면 사라짐, spec NFR-01)
  var history = [];          // {role, text, image?}
  var prevRoute = null;
  var pendingImage = null;   // 다음 전송에 1회 첨부할 데이터 URL
  var imageLoading = false;  // 그림을 줄이는 중이면 전송 잠금
  var imageToken = 0;        // 새 첨부·새 대화 시 이전 준비 작업을 무시하기 위한 번호
  var busy = false;
  var controller = null;     // 진행 중인 요청 (새 대화 시 취소)

  // ---------- 공통 ----------
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function scrollDown() { msgs.scrollTop = msgs.scrollHeight; }

  // HTML 이스케이프 후 **굵게**와 줄바꿈만 변환 (스크립트 삽입 방지)
  function escapeHtml(s) {
    return s.replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function format(s) {
    return escapeHtml(s).replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>').replace(/\n/g, '<br>');
  }

  function update() {
    send.disabled = busy || imageLoading || !(input.value.trim() || pendingImage);
    input.disabled = busy;
    attach.disabled = busy;
  }
  function setBusy(b) { busy = b; update(); }
  function showNotice(text) {
    notice.textContent = text || MSG.notice;
    notice.classList.toggle('warn', !!text);
  }
  function autoGrow() {
    input.style.height = 'auto';
    input.style.height = Math.min(input.scrollHeight, 120) + 'px';
  }

  // ---------- 말풍선 ----------
  function addUser(text, image) {
    var row = el('div', 'row me'), bub = el('div', 'bub');
    if (image) { var im = el('img'); im.src = image; im.alt = '올린 그림'; bub.appendChild(im); }
    if (text) bub.appendChild(el('span', null, text));
    row.appendChild(bub);
    thread.appendChild(row);
    scrollDown();
  }

  // 몽글이 줄: 아바타 + 내용(말풍선·출처·퀴즈)을 쌓는 칸
  function botRow() {
    var row = el('div', 'row bot'), ava = el('div', 'ava'), img = el('img');
    img.src = 'assets/mongle-mascot.svg'; img.alt = '';
    ava.appendChild(img);
    var stack = el('div', 'stack');
    row.appendChild(ava); row.appendChild(stack);
    thread.appendChild(row);
    scrollDown();
    return stack;
  }

  // 답 하나의 표시 상태. 첫 내용이 오기 전까지 "입력 중" 점을 보인다.
  function startReply() {
    var stack = botRow();
    var dots = el('div', 'bub typing');
    dots.setAttribute('aria-label', '몽글이가 입력 중');
    dots.innerHTML = '<i></i><i></i><i></i>';
    stack.appendChild(dots);
    // memos: 다음 요청의 맥락으로 몽글이 메시지 끝에 덧붙이는 시스템 메모 (design §5.1)
    return { row: stack.parentNode, stack: stack, dots: dots, bub: null, txt: null, raw: '', memos: [], done: false, error: null };
  }
  function clearTyping(r) { if (r.dots) { r.dots.remove(); r.dots = null; } }
  function bubble(r) {
    clearTyping(r);
    if (!r.bub) {
      r.bub = el('div', 'bub'); r.txt = el('div');
      r.bub.appendChild(r.txt);
      r.stack.appendChild(r.bub);
    }
    return r.bub;
  }

  function renderSources(r, items) {
    var safe = (items || []).filter(function (s) { return /^https?:\/\//.test(s.url || ''); });
    if (!safe.length) return;
    clearTyping(r);
    var p = el('p', 'sources');
    p.appendChild(document.createTextNode('출처: '));
    safe.forEach(function (s, i) {
      if (i) p.appendChild(document.createTextNode(' · '));
      var a = el('a', null, s.name || s.url);
      a.href = s.url; a.target = '_blank'; a.rel = 'noopener noreferrer';
      p.appendChild(a);
    });
    r.stack.appendChild(p);
  }

  // 퀴즈 카드: 선택 즉시 정답·오답(색 + 글자)과 해설, 그 문항 버튼 잠금
  function quizCard(items) {
    var card = el('div', 'quiz');
    card.appendChild(el('p', 'quiz-title', '확인 퀴즈'));
    items.forEach(function (q, qi) {
      var box = el('div', 'quiz-item'), opts = el('div', 'quiz-opts'), fb = el('p', 'quiz-fb');
      fb.hidden = true;
      box.appendChild(el('p', 'quiz-q', (qi + 1) + '. ' + q.question));
      var buttons = (q.options || []).map(function (opt, oi) {
        var b = el('button', 'quiz-opt', opt);
        b.type = 'button';
        b.addEventListener('click', function () {
          var ok = oi === q.answer_index;
          buttons.forEach(function (x) { x.disabled = true; });
          b.classList.add(ok ? 'right' : 'wrong');
          var right = buttons[q.answer_index];
          if (!ok && right) { right.classList.add('right'); right.appendChild(el('span', null, ' · 정답')); }
          fb.replaceChildren(el('strong', ok ? 'ok' : 'no', ok ? '정답이에요' : '다시 생각해 봐요'),
                             document.createTextNode(q.explanation || ''));
          fb.hidden = false;
          scrollDown();
        });
        opts.appendChild(b);
        return b;
      });
      box.appendChild(opts); box.appendChild(fb);
      card.appendChild(box);
    });
    return card;
  }

  function showError(text) {
    var stack = botRow(), row = stack.parentNode;
    row.classList.add('err');
    stack.appendChild(el('div', 'bub', text));
    var retry = el('button', 'btn btn-ghost btn-sm', '다시 보내기');
    retry.type = 'button';
    retry.addEventListener('click', function () {
      if (busy) return;
      row.remove();
      ask();   // 이력 끝의 마지막 학생 메시지를 다시 보냄
    });
    stack.appendChild(retry);
    scrollDown();
  }

  // ---------- 스트림 이벤트 처리 (design.md §5.2) ----------
  function handle(ev, r) {
    switch (ev.type) {
      case 'route':
        prevRoute = ev.value;
        console.log('[route]', ev.value);   // 화면에는 표시하지 않음
        break;
      case 'text':
        r.raw += ev.delta || '';
        bubble(r);
        r.txt.innerHTML = format(r.raw);
        break;
      case 'sketch':
        var im = el('img', 'sketch');
        im.alt = '몽글이가 그린 참고 스케치';
        var note = el('p', 'sketch-note', '몽글이가 그린 참고 스케치예요. 내 그림은 직접 그려 보세요.');
        im.onerror = function () { im.remove(); note.remove(); };   // 표시하지 못하면 글 답만 남긴다
        im.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(ev.svg || '');
        bubble(r).appendChild(im);
        r.bub.appendChild(note);
        if (ev.scene) r.memos.push('[아이디어 스케치를 그림: ' + ev.scene + ']');
        break;
      case 'sources':
        renderSources(r, ev.items);
        break;
      case 'quiz':
        clearTyping(r);
        r.stack.appendChild(quizCard(ev.items || []));
        r.memos.push('[퀴즈를 냄: ' + (ev.items || []).map(function (q) { return String(q.question).slice(0, 40); }).join(' / ') + ']');
        break;
      case 'error':
        r.error = ev.message || MSG.error;
        break;
      case 'done':
        r.done = true;
        break;
    }
    scrollDown();
  }

  // ---------- 요청 ----------
  // 가장 최근 이미지 1장만 보내고, 이전 이미지는 시스템 메모로 바꾼다 (history.py와 같은 문구)
  var OLD_IMAGE_MARK = '[앞에서 올린 그림, 지금은 볼 수 없음]';
  function buildRequest() {
    var last = -1;
    history.forEach(function (m, i) { if (m.image) last = i; });
    var messages = [];
    history.forEach(function (m, i) {
      var o = { role: m.role, text: m.text };
      if (m.image) {
        if (i === last) o.image = m.image;
        else o.text = (OLD_IMAGE_MARK + ' ' + m.text).trim();
      }
      // 연속된 학생 메시지는 하나로 합친다 (오류 뒤 재입력 대비, design §5.1). 화면 말풍선은 그대로
      var prev = messages[messages.length - 1];
      if (prev && prev.role === 'user' && o.role === 'user') {
        prev.text = [prev.text, o.text].filter(Boolean).join('\n');
        if (o.image) prev.image = o.image;
      } else {
        messages.push(o);
      }
    });
    return { prev_route: prevRoute, messages: messages };
  }

  function Fail(message) { this.message = message; }

  async function ask() {
    setBusy(true);
    var r = startReply();
    var my = controller = new AbortController();
    // 응답이 STREAM_IDLE_MS 동안 멈추면 끊고 오류로 처리한다 (서버가 멈춰도 입력창이 잠긴 채로 남지 않게)
    var timedOut = false, idle = null, reader = null;
    function arm() {
      clearTimeout(idle);
      idle = setTimeout(function () {
        timedOut = true;
        my.abort();
        if (reader) reader.cancel().catch(function () {});   // 대기 중인 읽기도 확실히 끝낸다
      }, window.MONGLE_STREAM_IDLE_MS || STREAM_IDLE_MS);
    }
    arm();
    try {
      var res = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(buildRequest()),
        signal: my.signal
      });
      if (!res.ok) throw new Fail(res.status === 413 ? MSG.tooBig : res.status === 400 ? MSG.badRequest : MSG.error);

      // NDJSON을 줄 단위로 읽는다
      reader = res.body.getReader();
      var decoder = new TextDecoder(), buf = '';
      for (;;) {
        arm();
        var chunk = await reader.read();
        if (chunk.done) break;
        buf += decoder.decode(chunk.value, { stream: true });
        var lines = buf.split('\n');
        buf = lines.pop();
        lines.forEach(function (line) { if (line.trim()) handle(JSON.parse(line), r); });
      }
      if (buf.trim()) handle(JSON.parse(buf), r);

      if (r.error) throw new Fail(r.error);
      if (!r.done) throw new Fail(MSG.error);
      history.push({ role: 'assistant', text: [r.raw.trim()].concat(r.memos).filter(Boolean).join('\n') });
    } catch (e) {
      if (my.signal.aborted && !timedOut) return;   // 새 대화로 취소됨
      r.row.remove();   // 끊긴 부분 답은 지우고 오류 말풍선 한 줄만 보인다
      showError(e instanceof Fail ? e.message : MSG.error);
    } finally {
      clearTimeout(idle);
      if (controller === my) {
        controller = null;
        setBusy(false);
        input.focus();
      }
    }
  }

  function submit() {
    if (busy || imageLoading) return;   // 그림 준비가 끝나기 전에는 보내지 않음 (그림 누락 방지)
    var text = input.value.trim();
    if (!text && !pendingImage) return;
    empty.remove();
    var msg = { role: 'user', text: text };
    if (pendingImage) msg.image = pendingImage;
    history.push(msg);
    addUser(text, msg.image);
    input.value = ''; input.style.height = '';
    clearImage();
    showNotice();
    ask();
  }

  // ---------- 이미지 첨부 ----------
  function renderPreview() {
    preview.replaceChildren();
    preview.hidden = !pendingImage;
    if (!pendingImage) return;
    var t = el('div', 'thumb'), im = el('img'), x = el('button', null, '✕');
    im.src = pendingImage; im.alt = '첨부한 그림';
    x.type = 'button'; x.setAttribute('aria-label', '첨부 취소');
    x.addEventListener('click', function () { clearImage(); update(); });
    t.appendChild(im); t.appendChild(x);
    preview.appendChild(t);
    preview.appendChild(el('span', null, '다음 메시지와 함께 보내요'));
  }
  function clearImage() { pendingImage = null; renderPreview(); }

  // JPG/PNG만 받아 긴 변 1024px, JPEG 0.85로 줄인다
  function loadImage(f) {
    if (!/^image\/(jpeg|png)$/.test(f.type)) { showNotice(MSG.badType); return; }
    var url = URL.createObjectURL(f), img = new Image(), token = ++imageToken;
    imageLoading = true;
    showNotice(MSG.preparing);
    update();
    img.onload = function () {
      if (token !== imageToken) { URL.revokeObjectURL(url); return; }   // 새 첨부·새 대화로 취소됨
      imageLoading = false;
      var s = Math.min(1, IMAGE_MAX_SIDE / Math.max(img.width, img.height));
      var c = document.createElement('canvas');
      c.width = Math.round(img.width * s);
      c.height = Math.round(img.height * s);
      var ctx = c.getContext('2d');
      ctx.fillStyle = '#ffffff';   // 투명 PNG 배경
      ctx.fillRect(0, 0, c.width, c.height);
      ctx.drawImage(img, 0, 0, c.width, c.height);
      URL.revokeObjectURL(url);
      pendingImage = c.toDataURL('image/jpeg', IMAGE_JPEG_QUALITY);
      renderPreview(); showNotice(); update();
    };
    img.onerror = function () {
      URL.revokeObjectURL(url);
      if (token !== imageToken) return;
      imageLoading = false;
      showNotice(MSG.badType); update();
    };
    img.src = url;
  }

  attach.addEventListener('click', function () { file.click(); });
  file.addEventListener('change', function () {
    if (file.files[0]) loadImage(file.files[0]);
    file.value = '';
  });

  // 메시지 영역에 끌어다 놓기
  var depth = 0;
  msgs.addEventListener('dragenter', function (e) { e.preventDefault(); depth++; app.classList.add('dragging'); });
  msgs.addEventListener('dragover', function (e) { e.preventDefault(); });
  msgs.addEventListener('dragleave', function () {
    if (--depth <= 0) { depth = 0; app.classList.remove('dragging'); }
  });
  msgs.addEventListener('drop', function (e) {
    e.preventDefault(); depth = 0; app.classList.remove('dragging');
    var f = e.dataTransfer && e.dataTransfer.files[0];
    if (f) loadImage(f);
  });
  // 다른 곳에 떨어뜨려도 브라우저가 파일을 열지 않게
  window.addEventListener('dragover', function (e) { e.preventDefault(); });
  window.addEventListener('drop', function (e) { e.preventDefault(); });

  // ---------- 입력 ----------
  input.addEventListener('input', function () { autoGrow(); update(); });
  input.addEventListener('keydown', function (e) {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); submit(); }
  });
  send.addEventListener('click', submit);

  // 추천 칩: 입력창에 문장을 채우고 포커스 (바로 보내지 않음)
  document.querySelectorAll('.chip').forEach(function (chip) {
    chip.addEventListener('click', function () {
      input.value = chip.textContent;
      autoGrow(); update(); input.focus();
    });
  });

  // 새 대화: 이력·첨부·prev_route를 비우고 빈 상태로 (확인 창 없음)
  $('reset').addEventListener('click', function () {
    if (controller) { controller.abort(); controller = null; }
    history = []; prevRoute = null;
    imageToken++; imageLoading = false;   // 준비 중인 그림도 취소
    clearImage();
    thread.replaceChildren(empty);
    input.value = ''; input.style.height = '';
    showNotice();
    setBusy(false);
  });
})();
