const assert = require('node:assert/strict');
const { test } = require('node:test');
const { selectMeetings, aggregate } = require('../MeetingNotes_HTML5/js/statistics.js');

process.env.TZ = 'Europe/Budapest';
const meetings = [
  ['2026-10-25T22:30:00Z', 'completed'], ['2026-10-26T09:00:00Z', 'completed'],
  ['2026-10-26T11:00:00Z', 'running'], ['2026-10-27T09:00:00Z', 'queued'],
  ['2026-10-31T12:00:00Z', 'completed'], ['2026-10-31T23:30:00Z', 'failed'],
  ['2026-11-02T09:00:00Z', 'completed'], ['2026-11-02T10:00:00Z', 'running'],
  ['2026-11-04T10:00:00Z', 'queued'], ['2026-11-07T10:00:00Z', 'canceled']
].map(([time, status]) => ({ time, status }));

test('tíz rekord napi, heti és havi összesítése', () => {
  const { selected } = selectMeetings(meetings, '', '');
  assert.equal(selected.length, 10);
  assert.deepEqual(aggregate(selected, 'day').periods, [
    ['2026-10-25', 1], ['2026-10-26', 2], ['2026-10-27', 1], ['2026-10-31', 1],
    ['2026-11-01', 1], ['2026-11-02', 2], ['2026-11-04', 1], ['2026-11-07', 1]
  ]);
  assert.deepEqual(aggregate(selected, 'week').periods, [
    ['2026-10-19', 1], ['2026-10-26', 5], ['2026-11-02', 4]
  ]);
  assert.deepEqual(aggregate(selected, 'month').periods, [['2026-10', 5], ['2026-11', 5]]);
  assert.deepEqual(aggregate(selected, 'day').statuses, [
    ['Sorban áll', 2], ['Feldolgozás alatt', 2], ['Elkészült', 4], ['Hibás', 1], ['Megszakítva', 1]
  ]);
});

test('a szűrő mindkét határnapot befoglalja és az időzónát figyelembe veszi', () => {
  const { selected } = selectMeetings(meetings, '2026-11-01', '2026-11-02');
  assert.deepEqual(aggregate(selected, 'day').periods, [['2026-11-01', 1], ['2026-11-02', 2]]);
});

test('hibás dátum, hiányzó státusz és üres tartomány', () => {
  const { selected, invalid } = selectMeetings([{ time: 'hibás' }, { time: meetings[0].time }], '', '');
  assert.equal(invalid, 1);
  assert.deepEqual(aggregate(selected, 'day').statuses, [['Ismeretlen', 1]]);
  assert.deepEqual(selectMeetings(meetings, '2027-01-01', '').selected, []);
});
