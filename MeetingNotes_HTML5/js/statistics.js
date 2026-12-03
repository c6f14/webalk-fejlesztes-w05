(() => {
  'use strict';

  const statusLabels = new Map([
    ['queued', 'Sorban áll'], ['running', 'Feldolgozás alatt'],
    ['completed', 'Elkészült'], ['failed', 'Hibás'],
    ['canceled', 'Megszakítva'], ['interrupted', 'Leállt'], ['unknown', 'Ismeretlen']
  ]);
  const dayKey = date => [
    String(date.getFullYear()).padStart(4, '0'),
    String(date.getMonth() + 1).padStart(2, '0'),
    String(date.getDate()).padStart(2, '0')
  ].join('-');

  function selectMeetings(meetings, from, to) {
    const selected = [];
    let invalid = 0;
    for (const meeting of meetings) {
      const date = new Date(meeting.time);
      if (!meeting.time || !Number.isFinite(date.getTime())) {
        invalid++;
        continue;
      }
      const day = dayKey(date);
      if ((!from || day >= from) && (!to || day <= to)) selected.push({ ...meeting, day, date });
    }
    return { selected, invalid };
  }

  function aggregate(meetings, group) {
    const periods = new Map();
    const statuses = new Map();
    for (const meeting of meetings) {
      let period = meeting.day;
      if (group === 'month') period = period.slice(0, -3);
      if (group === 'week') {
        const monday = new Date(meeting.date);
        monday.setDate(monday.getDate() - (monday.getDay() + 6) % 7);
        period = dayKey(monday);
      }
      periods.set(period, (periods.get(period) || 0) + 1);
      const status = statusLabels.has(meeting.status) ? meeting.status : 'unknown';
      statuses.set(status, (statuses.get(status) || 0) + 1);
    }
    return {
      periods: [...periods].sort(([a], [b]) => a.localeCompare(b)),
      statuses: [...statusLabels].filter(([key]) => statuses.has(key))
        .map(([key, label]) => [label, statuses.get(key)])
    };
  }

  function renderBars(list, rows, labelFor = label => label) {
    let max = 1;
    for (const [, count] of rows) max = Math.max(max, count);
    list.replaceChildren(...rows.map(([label, count]) => {
      const row = document.createElement('li');
      const name = document.createElement('span');
      name.textContent = labelFor(label);
      const track = document.createElement('span');
      track.className = 'statistics-track';
      track.setAttribute('aria-hidden', 'true');
      const bar = document.createElement('span');
      bar.style.width = (100 * count / max) + '%';
      track.append(bar);
      const value = document.createElement('strong');
      value.textContent = String(count);
      row.append(name, track, value);
      return row;
    }));
  }

  function mount(byId, api) {
    const form = byId('statisticsFilters');
    const message = byId('statisticsMessage');
    const result = byId('statisticsResult');
    let request;

    function clear() {
      request?.abort();
      result.hidden = true;
      byId('statisticsTotal').textContent = '0';
      byId('statisticsPeriods').replaceChildren();
      byId('statisticsStatuses').replaceChildren();
      message.textContent = '';
    }

    async function refresh() {
      clear();
      const { from, to, group } = form.elements;
      if (!form.checkValidity() || (from.value && to.value && from.value > to.value)) {
        message.textContent = 'Adj meg érvényes dátumtartományt. A kezdő dátum legfeljebb a záró dátum lehet.';
        return;
      }
      const grouping = group.value;
      const signal = (request = new AbortController()).signal;
      message.textContent = 'Adatok betöltése…';
      try {
        const meetings = await api('/meetings?statistics=true', { signal });
        if (signal.aborted) return;
        if (!Array.isArray(meetings)) throw new Error('Érvénytelen megbeszéléslista.');
        const { selected, invalid } = selectMeetings(meetings, from.value, to.value);
        let cursor = 0;
        let unavailable = 0;

        // Egyszerre legfeljebb négy saját feldolgozás állapotát kérjük le.
        async function loadStatuses() {
          while (!signal.aborted && cursor < selected.length) {
            const meeting = selected[cursor++];
            try {
              const data = await api('/meetings/' + encodeURIComponent(meeting.id), { signal });
              meeting.status = data?.status;
              if (!statusLabels.has(meeting.status)) unavailable++;
            } catch {
              if (!signal.aborted) unavailable++;
            }
          }
        }
        await Promise.all(Array.from({ length: Math.min(4, selected.length) }, loadStatuses));
        if (signal.aborted) return;

        const { periods, statuses } = aggregate(selected, grouping);
        byId('statisticsTotal').textContent = String(selected.length);
        renderBars(byId('statisticsPeriods'), periods, label => grouping === 'week' ? label + ' kezdetű hét' : label);
        renderBars(byId('statisticsStatuses'), statuses);
        result.hidden = false;
        const notes = [];
        if (!selected.length) notes.push('Nincs megbeszélés a kiválasztott időszakban.');
        if (invalid) notes.push('Érvénytelen dátumú rekordok kihagyva: ' + invalid + '.');
        if (unavailable) notes.push('Nem elérhető feldolgozási állapotok: ' + unavailable + '.');
        message.textContent = notes.join(' ');
      } catch {
        if (!signal.aborted) message.textContent = 'A megbeszélések betöltése sikertelen. Próbáld újra a Frissítés gombbal.';
      }
    }

    form.addEventListener('change', refresh);
    form.addEventListener('submit', event => { event.preventDefault(); refresh(); });
    return { refresh, clear };
  }

  const statistics = { mount, selectMeetings, aggregate };
  if (typeof module !== 'undefined') module.exports = statistics;
  else window.MeetingNotesStatistics = statistics;
})();
