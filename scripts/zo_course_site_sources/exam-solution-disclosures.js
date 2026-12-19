(() => {
  const answers = [...document.querySelectorAll('details.exam-answer')];

  function openRequestedAnswer() {
    let id;
    try {
      id = decodeURIComponent(location.hash.slice(1));
    } catch {
      id = '';
    }
    const target = document.getElementById(id)?.closest('details.exam-answer');
    for (const answer of answers) answer.open = answer === target;
    if (target) target.scrollIntoView({block: 'start'});
  }

  addEventListener('hashchange', openRequestedAnswer);
  addEventListener('pageshow', () => requestAnimationFrame(openRequestedAnswer));
  openRequestedAnswer();
})();
