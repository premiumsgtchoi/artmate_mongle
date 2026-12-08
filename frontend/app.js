// 몽글 채팅 화면 (T1: 추천 칩, 새 대화)
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var thread = $('thread'), empty = $('empty'), input = $('input'), send = $('send');

  // 전송 버튼은 글이 있을 때만 활성화
  function update() { send.disabled = !input.value.trim(); }

  // 입력창은 최대 120px까지 늘어남
  function autoGrow() {
    input.style.height = 'auto';
    input.style.height = Math.min(input.scrollHeight, 120) + 'px';
  }

  // 추천 칩: 입력창에 문장을 채우고 포커스 (바로 보내지 않음)
  document.querySelectorAll('.chip').forEach(function (chip) {
    chip.addEventListener('click', function () {
      input.value = chip.textContent;
      autoGrow(); update(); input.focus();
    });
  });

  // 새 대화: 입력과 메시지를 비우고 빈 상태로
  $('reset').addEventListener('click', function () {
    thread.replaceChildren(empty);
    input.value = ''; input.style.height = '';
    update();
  });

  input.addEventListener('input', function () { autoGrow(); update(); });
})();
