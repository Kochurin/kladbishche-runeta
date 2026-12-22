(() => {
  const tools = document.getElementById('tools');
  if (tools) {
    const plots = [...document.querySelectorAll('#yard .plot')], q = document.getElementById('q');
    const norm = s => s.toLowerCase().replace(/ё/g, 'е').trim();
    const apply = () => {
      const s = tools.elements.s.value, t = norm(q.value);
      let n = 0;
      for (const p of plots) {
        p.hidden = !((!s || p.dataset.status === s) && norm(p.dataset.find).includes(t));
        n += !p.hidden;
      }
      document.getElementById('empty').hidden = n > 0;
      document.getElementById('found').textContent = 'Показано: ' + n;
    };
    tools.hidden = false;
    tools.addEventListener('input', apply);
    tools.addEventListener('submit', e => e.preventDefault());
    apply(); // браузер мог вернуть прежний выбор после «Назад»

    // Ближайшая годовщина считается от даты посетителя
    const now = new Date(), day = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    const next = JSON.parse(document.getElementById('days').textContent).map(e => {
      const [y, m, d] = e.date.split('-').map(Number);
      let at = new Date(day.getFullYear(), m - 1, d);
      if (at < day) at = new Date(day.getFullYear() + 1, m - 1, d);
      return { ...e, years: at.getFullYear() - y, left: Math.round((at - day) / 864e5) };
    }).filter(e => e.years > 0).sort((a, b) => a.left - b.left)[0];
    if (next) {
      const word = (n, a, b, c) => n % 10 === 1 && n % 100 !== 11 ? a : n % 10 > 1 && n % 10 < 5 && (n % 100 < 12 || n % 100 > 14) ? b : c;
      const when = next.left === 0 ? 'Сегодня' : next.left === 1 ? 'Завтра' : `Через ${next.left} ${word(next.left, 'день', 'дня', 'дней')}`;
      const a = document.getElementById('today');
      a.href = `service/${next.slug}/`;
      a.textContent = `${when} годовщина: ${next.name}, ${next.human}, ${next.years} ${word(next.years, 'год', 'года', 'лет')}`;
      a.hidden = false;
    }
  }
  const share = document.querySelector('.share');
  if (share) {
    share.hidden = false;
    share.addEventListener('click', async () => {
      const data = { title: share.dataset.title, url: location.href };
      try {
        if (navigator.share) return await navigator.share(data);
        await navigator.clipboard.writeText(`${data.title}\n${data.url}`);
        share.textContent = 'Ссылка скопирована';
      } catch (e) {
        if (e.name !== 'AbortError') share.textContent = 'Скопируйте адрес страницы';
      }
    });
  }
})();
