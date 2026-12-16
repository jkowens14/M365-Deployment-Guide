const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const dashboard = fs.readFileSync(path.join(__dirname, '..', 'scripts', 'remediation-dashboard.py'), 'utf8');
const trackerCode = dashboard.slice(dashboard.indexOf('function itemCategory('), dashboard.indexOf('function showDetail('));

function tracker() {
  const elements = Object.fromEntries(['search', 'priority', 'status', 'category', 'groupBy', 'rows', 'stats'].map(id => [id, element()]));
  elements.groupBy.value = 'priority';
  const context = vm.createContext({
    byId: id => elements[id],
    node: (tag, text, className) => element(text, className),
    showDetail: () => {},
  });
  vm.runInContext(`let items=[];let selectedId=null;${trackerCode}`, context);
  return { elements, run: code => vm.runInContext(code, context) };
}

function element(text = '', className = '') {
  return {
    textContent: text, className, value: '', children: [],
    append(child) { this.children.push(child); },
    replaceChildren() { this.children = []; },
    addEventListener() {},
  };
}

const fixtures = [
  {testId: '1', title: 'First', category: 'Security', priority: 'P2', status: 'In Progress', owner: 'A'},
  {testId: '2', title: 'Second', category: 'Identity', priority: 'P1', status: 'Not Started', owner: 'B'},
  {testId: '3', title: 'Third', category: 'Security', priority: 'P1', status: 'Not Started', owner: 'A'},
  {testId: '4', title: 'Fourth', category: '', priority: 'P3', status: 'Not Started', owner: ''},
];

test('category filter combines with existing filters and tracks changes', () => {
  const {elements, run} = tracker();
  run(`items=${JSON.stringify(fixtures)};render()`);
  assert.deepEqual(elements.category.children.map(option => option.value), ['', 'Identity', 'Security', 'Unassigned / Other']);
  elements.category.value = 'Security';
  elements.priority.value = 'P1';
  elements.status.value = 'Not Started';
  elements.search.value = 'third';
  run('render()');
  assert.equal(elements.stats.textContent, '1 shown · 4 total');
  assert.equal(elements.rows.children[1].children[1].textContent, 'Third');
  run("items[2].category='Operations';render()");
  assert.equal(elements.category.value, 'Security');
  assert.equal(elements.stats.textContent, '0 shown · 4 total');
  assert.ok(elements.category.children.some(option => option.value === 'Operations'));
  elements.category.value = 'Unassigned / Other';
  elements.priority.value = elements.status.value = elements.search.value = '';
  run('render()');
  assert.equal(elements.rows.children[1].children[1].textContent, 'Fourth');
});

test('category grouping is alphabetical, with priority order inside each group', () => {
  const {elements, run} = tracker();
  run(`items=${JSON.stringify(fixtures)};render()`);
  assert.deepEqual(elements.rows.children.filter(row => row.className === 'group').map(row => row.children[0].textContent), ['P1 · 2 items', 'P2 · 1 item', 'P3 · 1 item']);
  elements.groupBy.value = 'category';
  run('render()');
  assert.deepEqual(elements.rows.children.filter(row => row.className === 'group').map(row => row.children[0].textContent), ['Identity · 1 item', 'Security · 2 items', 'Unassigned / Other · 1 item']);
  assert.deepEqual(elements.rows.children.filter(row => row.className === 'item').map(row => row.children[1].textContent), ['Second', 'Third', 'First', 'Fourth']);
});
