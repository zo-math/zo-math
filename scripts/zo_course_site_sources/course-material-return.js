// Carry the originating paper through the shared worksheet and its solutions.
(() => {
  const origins = /* origins */ {};
  const table = document.querySelector('[data-error-table]');
  function pointToRow() {
    const selected = document.getElementById(location.hash.slice(1));
    if (selected?.matches('.exam-error-guide details')) {
      selected.open = true;
      selected.scrollIntoView({block: 'start'});
    }
    if (!table) return;
    const match = location.hash.match(/^#(?:loi-giai-)?(cau-[1-8])$/);
    table.hash = match ? 'loi-' + match[1] : '';
  }
  pointToRow();
  addEventListener('hashchange', pointToRow);
  addEventListener('pageshow', pointToRow);
  const query = new URLSearchParams(location.search);
  const id = query.get('tu');
  if (!Object.hasOwn(origins, id)) return;
  const origin = origins[id];
  const branch = document.querySelector('main .guidance-breadcrumb a:last-child');
  branch.href = '../' + origin.branch + '.html#' + id;
  branch.textContent = origin.branchTitle;
  branch.title = 'Tìm lại “' + origin.title + '” trong mục ' + origin.branchTitle + '.';
  const repair = location.pathname.includes('/chua-theo-loi/') || query.get('buoc') === 'chua-bai';
  const params = new URLSearchParams({tu: id});
  const question = query.get('cau');
  const fromSolution = repair && origin.hasQuestionLinks && /^i{1,3}-[1-9][0-9]?$/.test(question);
  if (fromSolution) params.set('cau', question);
  else if (repair) params.set('buoc', 'chua-bai');
  for (const link of document.querySelectorAll('main a[href]')) {
    const url = new URL(link.href);
    if (url.origin !== location.origin || new URL('.', url).href !== new URL('.', location.href).href) continue;
    url.search = params;
    link.href = url.href;
  }
  const back = document.querySelector('.course-material-actions .exam-back');
  if (fromSolution) {
    back.href = '../' + id + '/loi-giai.html#loi-giai-de-' + question;
    back.title = 'Trở lại đúng lời giải em vừa đối chiếu.';
    back.textContent = 'Về câu ' + question.toUpperCase().replace('-', '.') + ' · ' + origin.title;
    return;
  }
  back.href = '../' + id + (repair ? '/chua-bai.html' : '/index.html');
  back.title = repair ? 'Trở lại bảng sửa lỗi của bài em đang chữa.' : 'Quay lại bài em đang tính giờ.';
  back.textContent = (repair ? 'Về phần sửa lỗi · ' : 'Về ') + origin.title;
  const resume = document.querySelector('.exam-resume');
  if (resume) {
    resume.href = back.href;
    resume.title = back.title;
    resume.textContent = back.textContent;
  }
})();
