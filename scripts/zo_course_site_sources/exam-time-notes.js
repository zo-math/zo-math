(() => {
  const notes = document.getElementById('exam-time-notes');
  const status = document.getElementById('exam-time-storage');
  // The return script resolves the source material from the course catalog.
  const returnPath = new URL(document.querySelector('.exam-resume').href).pathname;
  const source = returnPath.endsWith('/thi-thu.html') ? location.pathname : new URL('.', location.origin + returnPath).pathname;
  const key = 'zo-exam-time-notes:' + source;
  const savedMessage = 'Các mốc được lưu tự động trên trình duyệt này. Khi làm lượt mới, em có thể chép lại mốc cũ rồi sửa ô ghi.';
  const unavailableMessage = 'Trình duyệt không lưu được các mốc. Hãy chép sang nháp trước khi rời trang.';

  function restore() {
    try {
      notes.value = localStorage.getItem(key) ?? '';
      status.textContent = savedMessage;
    } catch {
      status.textContent = unavailableMessage;
    }
  }

  restore();
  addEventListener('pageshow', event => {
    if (event.persisted) restore();
  });
  addEventListener('storage', event => {
    if (event.key === key || event.key === null) restore();
  });
  notes.addEventListener('input', () => {
    try {
      localStorage.setItem(key, notes.value);
      status.textContent = savedMessage;
    } catch {
      status.textContent = unavailableMessage;
    }
  });
})();

