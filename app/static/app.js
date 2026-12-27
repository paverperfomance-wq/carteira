const BRL = v => (v ?? 0).toLocaleString('pt-BR', {style:'currency', currency:'BRL'});
const USD = v => (v ?? 0).toLocaleString('en-US', {style:'currency', currency:'USD'});
const pct = v => (v ?? 0).toFixed(2) + '%';
const $ = s => document.querySelector(s);
const $$ = s => document.querySelectorAll(s);

function toast(msg) {
  const t = $('#toast'); t.textContent = msg; t.classList.add('show');
  setTimeout(() => t.classList.remove('show'), 2600);
}
async function api(path, opts={}) {
  const r = await fetch(path, {headers:{'Content-Type':'application/json'}, ...opts});
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}
function esc(s){ return String(s??'').replace(/[&<>"']/g, m=>({ '&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;' }[m])); }

// Nav
$$('.nav').forEach(n => n.addEventListener('click', () => {
  $$('.nav').forEach(x=>x.classList.remove('active'));
  $$('.tab').forEach(x=>x.classList.remove('active'));
  n.classList.add('active');
  $('#tab-' + n.dataset.tab).classList.add('active');
  $('#pageTitle').textContent = n.textContent;
  const subs = {dashboard:'Visão geral das suas finanças', despesas:'Lance e acompanhe seus gastos', investimentos:'Acompanhe bolsa e criptomoedas em tempo real', contas:'Gerencie bancos e devedores', credores:'Pessoas e contas que você ainda tem a pagar'};
  $('.topbar .muted').textContent = subs[n.dataset.tab] || '';
}));

function tickClock(){ $('#clock').textContent = new Date().toLocaleString('pt-BR'); }
setInterval(tickClock, 1000); tickClock();

// Summary
async function loadSummary() {
  const s = await api('/api/summary');
  $('#sBanks').textContent = BRL(s.banks_total);
  $('#sExpenses').textContent = BRL(s.expenses_month);
  $('#sDebtors').textContent = BRL(s.debtors_pending);
  $('#sCreditors').textContent = BRL(s.creditors_pending || 0);
  $('#sMonth').textContent = 'mês ' + s.month;
  $('#expenseMonth').value = s.month;
}
let investTotalUSD = 0;

// Expenses
async function loadExpenses() {
  const month = $('#expenseMonth').value;
  const list = await api('/api/expenses' + (month ? `?month=${month}` : ''));
  const tb = $('#expenseList');
  if (!list.length) { tb.innerHTML = '<tr><td colspan="5" class="empty">Nenhuma despesa neste mês.</td></tr>'; }
  else tb.innerHTML = list.map(e => `
    <tr>
      <td>${esc(e.date)}</td>
      <td>${esc(e.description)}</td>
      <td><span class="badge stock">${esc(e.category)}</span></td>
      <td class="num">${BRL(e.amount)}</td>
      <td><button class="btn-sm btn-danger" onclick="delExpense(${e.id})">Excluir</button></td>
    </tr>`).join('');
  await loadExpenseChart(month);
}
let catChart, catChart2;
async function loadExpenseChart(month) {
  const data = await api('/api/expenses/summary' + (month ? `?month=${month}` : ''));
  const labels = data.map(d=>d.category);
  const values = data.map(d=>d.total);
  const colors = ['#5b8cff','#7c5cff','#2dd4a3','#ff6b7a','#f7c35c','#4dd0e1','#ff9f7a','#a3b0c9'];
  const cfg = (labels, values) => ({
    type:'doughnut',
    data:{ labels, datasets:[{ data: values, backgroundColor: colors.slice(0,labels.length), borderWidth:0, hoverOffset:6 }]},
    options:{ responsive:true, maintainAspectRatio:false, plugins:{ legend:{ position:'right', labels:{ color:'#b7c3d9', boxWidth:12, padding:14 } } }, cutout:'68%' }
  });
  if (catChart) catChart.destroy();
  if (catChart2) catChart2.destroy();
  const empty = !labels.length;
  const L = empty ? ['Sem dados'] : labels;
  const V = empty ? [1] : values;
  const C1 = empty ? ['#243049'] : colors.slice(0,labels.length);
  catChart = new Chart($('#catChart'), {type:'doughnut', data:{labels:L,datasets:[{data:V,backgroundColor:C1,borderWidth:0}]}, options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{position:'right',labels:{color:'#b7c3d9',boxWidth:12,padding:14}}},cutout:'68%'}});
  catChart2 = new Chart($('#catChart2'), {type:'doughnut', data:{labels:L,datasets:[{data:V,backgroundColor:C1,borderWidth:0}]}, options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{position:'right',labels:{color:'#b7c3d9',boxWidth:12,padding:14}}},cutout:'68%'}});
}

$('#expenseForm').addEventListener('submit', async e => {
  e.preventDefault();
  const f = e.target;
  const body = {date:f.date.value, description:f.description.value, category:f.category.value, amount:parseFloat(f.amount.value)};
  await api('/api/expenses', {method:'POST', body:JSON.stringify(body)});
  f.description.value=''; f.amount.value='';
  toast('Despesa lançada');
  loadExpenses(); loadSummary();
});
$('#expenseMonth').addEventListener('change', () => { loadExpenses(); });
async function delExpense(id){ await api('/api/expenses/'+id,{method:'DELETE'}); loadExpenses(); loadSummary(); }

// Banks
async function loadBanks() {
  const list = await api('/api/banks');
  const tb = $('#bankList');
  if (!list.length) { tb.innerHTML = '<tr><td colspan="3" class="empty">Nenhuma conta cadastrada.</td></tr>'; return; }
  tb.innerHTML = list.map(b => `
    <tr>
      <td>${esc(b.name)}</td>
      <td class="num">${BRL(b.balance)}</td>
      <td><button class="btn-sm btn-danger" onclick="delBank(${b.id})">Excluir</button></td>
    </tr>`).join('');
}
$('#bankForm').addEventListener('submit', async e => {
  e.preventDefault();
  const f=e.target;
  await api('/api/banks',{method:'POST', body:JSON.stringify({name:f.name.value, balance:parseFloat(f.balance.value)})});
  f.reset(); toast('Conta adicionada'); loadBanks(); loadSummary();
});
async function delBank(id){ await api('/api/banks/'+id,{method:'DELETE'}); loadBanks(); loadSummary(); }

// Debtors
let debtorsCache = [];
async function loadDebtors() {
  const list = await api('/api/debtors');
  debtorsCache = list;
  const tb = $('#debtorList');
  if (!list.length) { tb.innerHTML = '<tr><td colspan="5" class="empty">Nenhum devedor.</td></tr>'; return; }
  tb.innerHTML = list.map(d => `
    <tr>
      <td>${esc(d.name)}</td>
      <td class="num">${BRL(d.amount)}</td>
      <td class="muted">${esc(d.note||'')}</td>
      <td><span class="badge ${esc(d.status)}">${esc(d.status)}</span></td>
      <td style="white-space:nowrap">
        ${d.status==='pendente' ? `<button class="btn-sm btn-ok" onclick="markDebtor(${d.id},'pago')">Recebido</button>` : `<button class="btn-sm" onclick="markDebtor(${d.id},'pendente')">Reabrir</button>`}
        <button class="btn-sm btn-danger" onclick="delDebtor(${d.id})">Excluir</button>
      </td>
    </tr>`).join('');
}
$('#debtorForm').addEventListener('submit', async e => {
  e.preventDefault();
  const f=e.target;
  await api('/api/debtors',{method:'POST', body:JSON.stringify({name:f.name.value, amount:parseFloat(f.amount.value), note:f.note.value, status:'pendente'})});
  f.reset(); toast('Devedor adicionado'); loadDebtors(); loadSummary();
});
async function markDebtor(id, status){
  const d = debtorsCache.find(x => x.id === id);
  if (!d) return;
  await api('/api/debtors/'+id,{method:'PUT', body:JSON.stringify({name:d.name, amount:d.amount, note:d.note||'', status})});
  loadDebtors(); loadSummary();
}
async function delDebtor(id){ await api('/api/debtors/'+id,{method:'DELETE'}); loadDebtors(); loadSummary(); }

// Creditors
let creditorsCache = [];
async function loadCreditors() {
  const list = await api('/api/creditors');
  creditorsCache = list;
  const tb = $('#creditorList');
  const pend = list.filter(x => x.status === 'pendente').reduce((a,x)=>a+x.amount, 0);
  $('#creditorTotal').textContent = BRL(pend) + ' pendente' + (list.some(x=>x.status==='pendente') ? '' : '');
  if (!list.length) { tb.innerHTML = '<tr><td colspan="6" class="empty">Nenhum credor ou conta a pagar.</td></tr>'; return; }
  tb.innerHTML = list.map(c => `
    <tr>
      <td>${esc(c.name)}</td>
      <td class="num">${BRL(c.amount)}</td>
      <td class="muted">${esc(c.due_date||'—')}</td>
      <td class="muted">${esc(c.note||'')}</td>
      <td><span class="badge ${esc(c.status)}">${esc(c.status)}</span></td>
      <td style="white-space:nowrap">
        ${c.status==='pendente' ? `<button class="btn-sm btn-ok" onclick="markCreditor(${c.id},'pago')">Pago</button>` : `<button class="btn-sm" onclick="markCreditor(${c.id},'pendente')">Reabrir</button>`}
        <button class="btn-sm btn-danger" onclick="delCreditor(${c.id})">Excluir</button>
      </td>
    </tr>`).join('');
}
$('#creditorForm').addEventListener('submit', async e => {
  e.preventDefault();
  const f=e.target;
  await api('/api/creditors',{method:'POST', body:JSON.stringify({name:f.name.value, amount:parseFloat(f.amount.value), due_date:f.due_date.value, note:f.note.value, status:'pendente'})});
  f.reset(); toast('Credor adicionado'); loadCreditors(); loadSummary();
});
async function markCreditor(id, status){
  const c = creditorsCache.find(x => x.id === id);
  if (!c) return;
  await api('/api/creditors/'+id,{method:'PUT', body:JSON.stringify({name:c.name, amount:c.amount, note:c.note||'', due_date:c.due_date||'', status})});
  loadCreditors(); loadSummary();
}
async function delCreditor(id){ await api('/api/creditors/'+id,{method:'DELETE'}); loadCreditors(); loadSummary(); }

// Watchlist & Quotes
async function loadQuotes() {
  try {
    const list = await api('/api/quotes');
    const tb = $('#quoteList');
    const dash = $('#dashQuotes tbody');
    if (!list.length) {
      const empty = '<tr><td colspan="7" class="empty">Nenhum ativo. Adicione ações ou cripto.</td></tr>';
      tb.innerHTML = empty;
      dash.innerHTML = '<tr><td colspan="4" class="empty">Nenhum ativo.</td></tr>';
      $('#sInvest').textContent = USD(0);
      return;
    }
    investTotalUSD = list.reduce((a,q)=>a+(q.total||0),0);
    $('#sInvest').textContent = USD(investTotalUSD);
    tb.innerHTML = list.map(q => {
      const change = q.change ?? 0;
      const cls = change >= 0 ? 'pos' : 'neg';
      const price = q.type==='crypto'
        ? (q.price!=null ? USD(q.price) + (q.price_brl!=null?`<div class="muted small">${BRL(q.price_brl)}</div>`:'') : '<span class="muted">—</span>')
        : (q.price!=null ? `${q.currency==='BRL'?BRL(q.price):USD(q.price)} <span class="muted small">${esc(q.currency||'')}</span>` : '<span class="muted">—</span>');
      const total = q.type==='crypto' ? USD(q.total||0) : (q.currency==='BRL'?BRL(q.total||0):USD(q.total||0));
      const err = q.error ? `<div class="muted small">${esc(q.error)}${q.suggestion ? ` — <span class="suggestion-link" onclick="fixWatch(${q.id},'${esc(q.suggestion)}','${esc(q.type)}')">corrigir para ${esc(q.suggestion)}</span>` : ''}</div>` : '';
      return `<tr>
        <td><span class="badge ${q.type}">${q.type==='crypto'?'Cripto':'Ação'}</span></td>
        <td><strong>${esc(q.symbol)}</strong>${q.name?`<div class="muted small">${esc(q.name)}</div>`:''}${err}</td>
        <td class="num">${q.quantity||0}</td>
        <td class="num">${price}</td>
        <td class="num ${cls}">${change>=0?'+':''}${pct(change)}</td>
        <td class="num">${total}</td>
        <td><button class="btn-sm btn-danger" onclick="delWatch(${q.id})">Excluir</button></td>
      </tr>`;
    }).join('');
    dash.innerHTML = list.slice(0,8).map(q => {
      const change=q.change??0; const cls=change>=0?'pos':'neg';
      const price = q.price!=null ? (q.currency==='BRL'?BRL(q.price):USD(q.price)) : '—';
      const total = q.type==='crypto' ? USD(q.total||0) : (q.currency==='BRL'?BRL(q.total||0):USD(q.total||0));
      return `<tr><td><strong>${esc(q.symbol)}</strong> <span class="muted small">${esc(q.type)}</span></td><td class="num">${price}</td><td class="num ${cls}">${change>=0?'+':''}${pct(change)}</td><td class="num">${total}</td></tr>`;
    }).join('');
    $('#lastUpdate').textContent = 'Atualizado: ' + new Date().toLocaleTimeString('pt-BR');
  } catch(e) {
    $('#lastUpdate').textContent = 'Erro ao atualizar cotações';
  }
}
async function fixWatch(id, symbol, type) {
  const list = await api('/api/watchlist');
  const it = list.find(x => x.id === id);
  if (!it) return;
  await api('/api/watchlist/'+id, {method:'PUT', body:JSON.stringify({type, symbol, quantity:it.quantity||0})});
  toast('Corrigido para ' + symbol);
  loadQuotes();
}

const symInput = $('#watchForm [name="symbol"]');
const suggestBox = $('#symbolSuggest');
let suggestTimer = null;
function closeSuggest(){ suggestBox.classList.remove('show'); }
async function doSuggest() {
  const q = symInput.value.trim();
  if (q.length < 1) { closeSuggest(); return; }
  const type = $('#watchForm [name="type"]').value;
  try {
    const res = await api('/api/search?q=' + encodeURIComponent(q) + '&type=' + encodeURIComponent(type));
    if (!res.length) { closeSuggest(); return; }
    suggestBox.innerHTML = res.map((r,i) => `
      <div class="suggest-item" data-i="${i}">
        <div><span class="sym">${esc(r.symbol)}</span> <span class="nm">${esc(r.name)}</span></div>
        <span class="tp">${esc(r.exchange || r.type)}</span>
      </div>`).join('');
    suggestBox.querySelectorAll('.suggest-item').forEach(el => {
      el.addEventListener('mousedown', ev => {
        ev.preventDefault();
        const r = res[Number(el.dataset.i)];
        symInput.value = r.symbol;
        $('#watchForm [name="type"]').value = r.type === 'crypto' ? 'crypto' : 'stock';
        closeSuggest();
      });
    });
    suggestBox.classList.add('show');
  } catch(e) { closeSuggest(); }
}
symInput.addEventListener('input', () => { clearTimeout(suggestTimer); suggestTimer = setTimeout(doSuggest, 250); });
symInput.addEventListener('focus', doSuggest);
symInput.addEventListener('blur', () => setTimeout(closeSuggest, 150));

$('#watchForm').addEventListener('submit', async e => {
  e.preventDefault();
  const f=e.target;
  const sym = f.symbol.value.trim().toUpperCase();
  const bodiesym = sym.endsWith('-USD') ? sym.slice(0,-4) : sym;
  await api('/api/watchlist',{method:'POST', body:JSON.stringify({type:f.type.value, symbol:bodiesym, quantity:parseFloat(f.quantity.value||0)})});
  f.symbol.value=''; f.quantity.value=0; closeSuggest();
  toast('Ativo adicionado'); loadQuotes();
});
async function delWatch(id){ await api('/api/watchlist/'+id,{method:'DELETE'}); loadQuotes(); }

// Init
async function init() {
  const today = new Date().toISOString().slice(0,10);
  $('#expenseForm').date.value = today;
  $('#expenseMonth').value = today.slice(0,7);
  await Promise.all([loadSummary(), loadExpenses(), loadBanks(), loadDebtors(), loadCreditors(), loadQuotes()]);
  setInterval(loadQuotes, 30000);
  setInterval(loadSummary, 60000);
}
init().catch(e => { console.error(e); toast('Erro ao carregar: ' + e.message); });
