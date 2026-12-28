const $ = s => document.querySelector(s);
const rupees = n => '₹' + n.toLocaleString('en-IN', { minimumFractionDigits: Number.isInteger(n) ? 0 : 2, maximumFractionDigits: 2 });
let status = {}, foods = [], bag = [], turn = 0;

// All page text goes through textContent, so nothing printed on a pack can become code.
function el(tag, props = {}, ...kids) {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...kids.filter(k => k !== null && k !== undefined && k !== false));
  return e;
}
const cap = t => t.charAt(0).toUpperCase() + t.slice(1);
const list = items => el('ul', {}, ...items.map(t => el('li', { textContent: cap(t) })));

async function post(url, body) {
  const r = await fetch(url, { method: 'POST', body: body instanceof Blob ? body : JSON.stringify(body) });
  const d = await r.json();
  if (!r.ok) throw new Error(d.error);
  return d;
}

// Only the newest request may draw, so a slow old photo cannot replace a newer answer.
async function run(box, job, draw, waiting) {
  const mine = ++turn, start = Date.now();
  const note = el('p', { className: 'empty', textContent: waiting });
  box.replaceChildren(note);
  const tick = setInterval(() => { note.textContent = `${waiting} ${Math.round((Date.now() - start) / 1000)} s`; }, 1000);
  try {
    const d = await job();
    if (mine === turn) draw(d);
  } catch (e) {
    if (mine === turn) box.replaceChildren(el('p', { className: 'error', textContent: e.message }));
  } finally { clearInterval(tick); }
}

function pills(n) {
  const box = el('div', { className: 'pills' });
  box.setAttribute('aria-hidden', 'true');
  for (let i = 0; i < Math.min(Math.floor(n), 300); i++) box.append(el('i'));
  return box;
}

const HEAD = {
  SAME: d => d.saving_percent > 0 ? `Same medicine, ${Math.floor(d.saving_percent)}% less` : d.saving_percent === null ? 'Its twin is on the official list' : 'Yours already costs less',
  ASK: () => 'There may be a twin. Ask before you switch',
  NONE: () => 'No twin on the official list',
  UNREAD: () => 'Not sure enough to answer',
};

// The same wording the server's parser accepts.
const asText = d => d.read_as.ingredients.map(i => i.replace('(slow release)', '(SR)').replace('(stomach-protected)', '(GR)')).join(' and ') + ' ' + d.read_as.form;

function drawBag() {
  $('#bagitems').replaceChildren(...bag.map((m, i) => {
    const field = (label, name, props = {}) => el('label', {}, label, el('input', { value: m[name] ?? '', oninput: e => { m[name] = e.target.value; bagHint(); }, autocomplete: 'off', ...props }));
    return el('fieldset', { className: 'dose' }, el('legend', { textContent: cap(m.title) }),
      el('div', { className: 'pair' }, field('Times', 'times', { placeholder: '08:00, 20:00' }), field('Tablets each time', 'tablets', { inputMode: 'decimal' }), field('Number of days', 'days', { inputMode: 'numeric' })),
      m.problems?.length > 0 && el('p', { className: 'note bad', textContent: cap(m.problems.join('; ')) + '.' }),
      el('button', { type: 'button', textContent: 'Remove', onclick: () => { bag.splice(i, 1); drawBag(); } }));
  }));
  $('#bagform .go').hidden = !bag.length;
  document.querySelector('[data-tab=bag]').textContent = bag.length ? `My medicines (${bag.length})` : 'My medicines';
  bagHint();
}

// Also clears an old result, so reminders with outdated times cannot be downloaded.
function bagHint() {
  turn++;
  $('#bagresult').replaceChildren(el('p', { className: 'empty', textContent: bag.length ? 'Press “Check my medicines” when the list is complete.' : 'No medicines added yet. Find one on the Medicine page, then press “Add to my medicines”.' }));
}

function drawBagResult(d) {
  const box = $('#bagresult'), name = i => cap(d.items[i].title);
  box.replaceChildren(el('div', { className: 'group ' + (d.repeats.length ? 'UNREAD' : 'SAME') }, el('h2', { textContent: d.repeats.length ? 'The same drug appears more than once' : 'No drug appears twice' }),
    ...d.repeats.map(r => el('p', { textContent: `${cap(r.drug)} is in: ${r.at.map(name).join('; ')}. Ask your doctor or pharmacist whether you should take both.` })),
    el('p', { className: 'hint', textContent: 'This looks only for repeated drugs. It does not check whether different medicines are safe together.' })));
  if (d.counted) box.append(el('div', { className: 'group' }, el('h2', { textContent: `Twins could save ${rupees(d.saving)}` }), el('p', { textContent: `Over the days you entered, for the ${d.counted} of ${d.items.length} medicines with a confirmed twin and a price.` })));
  if (d.google.length) box.append(el('div', { className: 'group' }, el('h2', { textContent: 'Add to Google Calendar' }), el('p', { textContent: 'Each button opens a repeating event for you to save.' }), ...d.google.map(g => out(`${g.time} ${cap(g.title.split(' (')[0])}`, g.url))));
  if (d.calendar) {
    const url = URL.createObjectURL(new Blob([d.calendar], { type: 'text/calendar' }));
    box.append(el('div', { className: 'group' }, el('h2', { textContent: 'Reminders with an alert' }), list(d.items.filter(x => x.last_day).map(x => `${cap(x.title)}: last day ${x.last_day}`)),
      el('p', { textContent: 'Open this file on your phone to add the reminders, with alerts, to its calendar. Check the times against your prescription first.' }),
      el('button', { type: 'button', className: 'plain', textContent: 'Download reminders', onclick: () => el('a', { href: url, download: 'medicine-reminders.ics' }).click() })));
  }
}

function drawPrescription(d, page) {
  const found = d.items.filter(x => x.status === 'found'), rest = d.items.filter(x => x.status !== 'found');
  for (const x of found) bag.push({ title: x.written, text: x.text, times: x.times.join(', '), tablets: x.tablets ?? '', days: x.days ?? '', problems: x.problems });
  drawBag();
  $('#bagresult').replaceChildren(...(page ? [el('img', { className: 'paper', src: page, alt: 'The prescription that was read' })] : []), el('h2', { textContent: found.length ? `Check ${found.length} ${found.length === 1 ? 'medicine' : 'medicines'} against the paper` : 'No medicine could be read with certainty' }),
    el('p', { textContent: 'Morning, noon and night are filled in as 08:00, 14:00 and 20:00. Change them to suit the prescription, then press “Check my medicines”.' }),
    ...(rest.length ? [el('h3', { textContent: 'Not added' }), list(rest.map(x => `${x.written}: ${x.status === 'choose' ? `could be ${x.choices.slice(0, 4).join(', ')}. Add it from the Medicine page` : x.problems[0]}`))] : []));
}

function slip(d) {
  const text = [`My medicine: ${d.read_as.ingredients.join(' + ')}, ${d.read_as.form}`,
    `On the Jan Aushadhi list: ${d.twin.name}`, `Code ${d.twin.code}, pack ${d.twin.pack}, MRP ${rupees(d.twin.mrp)} (list of ${d.list_date})`,
    '', 'Is this the same medicine for me?', 'Can I take it instead of my current brand?',
    ...(d.decision === 'ASK' ? d.reasons.map(r => `Please check: ${r}`) : [])].join('\n');
  const copy = el('button', { type: 'button', textContent: 'Copy' });
  copy.onclick = async () => { await navigator.clipboard.writeText(text); copy.textContent = 'Copied'; };
  const print = el('button', { type: 'button', textContent: 'Print', onclick: () => window.print() });
  return el('div', { className: 'slip' }, el('h3', { textContent: 'Show this to your doctor or pharmacist' }), el('pre', { textContent: text }), copy, ' ', print);
}

// Speaks the answer in the page's language, for someone who cannot read it. Uses the voices already on the phone or computer.
function speaker(box) {
  if (!window.speechSynthesis) return null;
  const b = el('button', { type: 'button', className: 'plain', textContent: 'Read aloud' });
  b.onclick = () => {
    if (speechSynthesis.speaking) return speechSynthesis.cancel();
    const words = [...box.querySelectorAll('h2, .twins .count, .answer li, .official p')].filter(x => !x.closest('.buying')).map(x => x.textContent).join('. ');
    const u = new SpeechSynthesisUtterance(words), lang = document.documentElement.lang === 'hi' ? 'hi-IN' : 'en-IN';
    u.lang = lang;
    u.voice = speechSynthesis.getVoices().find(v => v.lang.replace('_', '-') === lang) || null;
    u.onend = u.onerror = () => { b.textContent = 'Read aloud'; };
    b.textContent = 'Stop';
    speechSynthesis.speak(u);
  };
  return b;
}

const out = (text, url) => el('a', { className: 'button', href: url, target: '_blank', rel: 'noopener', textContent: text });

function drawChoices(d) {
  $('#result').className = '';
  $('#result').replaceChildren(el('h2', { textContent: 'Which one is it?' }), el('p', { textContent: 'Pick the exact name printed on your pack.' }),
    el('div', { className: 'choices' }, ...d.choices.map(c => el('button', { type: 'button', className: 'plain', textContent: c, onclick: () => {
      $('#medform').elements.text.value = c;
      $('#medform').requestSubmit();
    } }))));
}

function buying(d) {
  const box = el('div', { className: 'buying' });
  if (d.others.length) box.append(el('h2', { textContent: d.your_unit_price ? 'Cheaper brands with the same composition' : 'Brands with the same composition' }),
    el('p', { className: 'hint', textContent: `MRPs from ${d.brand_date}. Open a brand to see today's price.` }),
    ...d.others.map(b => el('div', { className: 'row' }, el('div', {}, el('h3', {}, el('a', { href: b.url, target: '_blank', rel: 'noopener', textContent: b.name })), el('p', { textContent: `${b.maker}. MRP ${rupees(b.mrp)} for ${b.units}` })),
      el('div', {}, el('p', { className: 'price', textContent: rupees(b.unit_price) }), el('p', { textContent: 'each' })))));
  box.append(el('h2', { textContent: 'Check today’s price' }), el('p', { textContent: 'These open each shop’s own search. Match the drug, strength and form before you buy, and keep your prescription ready.' }),
    ...d.shops.map(s => out(s.shop, s.url)), out('Find a Jan Aushadhi store', 'https://janaushadhi.gov.in/near-by-kendra'));
  return box;
}

function drawMedicine(d, photo) {
  if (d.choices) return drawChoices(d);
  const box = el('div', { className: d.decision });
  box.append(el('h2', { textContent: HEAD[d.decision](d) }));
  if (d.decision === 'UNREAD') {
    box.append(el('p', { textContent: 'S Twin gives no answer when its readings of the strip do not agree. Photograph the printed side in good light, or type the details.' }), list(d.problems));
  } else if (d.decision !== 'SAME') box.append(el('div', { className: 'answer' }, list(d.reasons)));

  if (d.decision === 'SAME' && d.your_unit_price && d.twin.unit_price < d.your_unit_price) {
    const n = Math.floor(d.mrp / d.twin.unit_price + 1e-9);
    box.append(el('div', { className: 'twins' },
      el('div', { className: 'strip' }, el('p', { className: 'count' }, el('b', { textContent: rupees(d.mrp) }), ` buys ${d.units} of yours`), pills(d.units)),
      el('div', { className: 'strip twin' }, el('p', { className: 'count' }, 'The same money covers ', el('b', { textContent: n }), ' of its twin' + (n > 300 ? ' (300 shown)' : '')), pills(n))));
  }
  const read = el('div', {}, el('h3', { textContent: d.source === 'typed' ? 'What you typed' : d.source === 'brand list' ? 'Your brand' : 'What Patram read' }));
  if (photo) read.append(el('img', { src: photo, alt: 'Your strip' }));
  if (d.brand) read.append(el('p', {}, el('a', { href: d.brand.url, target: '_blank', rel: 'noopener', textContent: d.brand.name }), `, ${d.brand.maker}`));
  if (d.read_as) read.append(el('p', { textContent: cap(`${d.read_as.ingredients.join(' + ')}, ${d.read_as.form}`) }));
  if (d.raw) read.append(el('p', { className: 'hint', textContent: `Name line: “${d.raw.title}”` }));
  if (d.mrp && d.units) read.append(el('p', { className: 'hint', textContent: `${rupees(d.mrp)} for ${d.units}, or ${rupees(d.mrp / d.units)} each${d.price_from ? `. MRP from ${d.price_from}; type yours for an exact answer` : ''}` }));
  const official = el('div', { className: 'official' }, el('h3', { textContent: 'What the official list says' }));
  if (d.twin) official.append(el('p', { textContent: d.twin.name }), el('p', { className: 'hint', textContent: `Code ${d.twin.code}. Pack of ${d.twin.pack}, MRP ${rupees(d.twin.mrp)}, or ${rupees(d.twin.unit_price)} each. List of ${d.list_date}.` }));
  else official.append(el('p', { textContent: d.decision === 'UNREAD' ? 'Not searched, because the strip was not read with certainty.' : `Nothing on the list of ${d.list_date} matches.` }));
  if (d.near?.length) official.append(el('p', { className: 'hint', textContent: 'Close, but not the same:' }), list(d.near.map(n => `${n.name} (${n.why})`)));
  box.append(el('div', { className: 'proof' }, read, official));
  const say = speaker($('#result'));
  if (say) box.append(say, ' ');

  if (d.decision === 'SAME' && !d.your_unit_price) {
    const f = el('form', {}, el('h3', { textContent: 'What did you pay?' }),
      el('div', { className: 'pair' }, el('label', {}, 'MRP, in ₹', el('input', { name: 'mrp', inputMode: 'decimal', required: true, value: d.mrp ?? '' })),
        el('label', {}, 'Tablets for that price', el('input', { name: 'units', inputMode: 'numeric', required: true, value: d.units ?? '' }))), el('button', { className: 'go', textContent: 'Compare the price' }));
    f.onsubmit = e => {
      e.preventDefault();
      const v = Object.fromEntries(new FormData(f));
      run($('#result'), () => post('/api/medicine', { text: asText(d), ...v }), x => drawMedicine({ ...x, source: d.source, raw: d.raw }, photo), 'Comparing');
    };
    box.append(f);
  }
  if (d.read_as && d.decision !== 'UNREAD') {
    const add = el('button', { type: 'button', className: 'plain', textContent: 'Add to my medicines' });
    add.onclick = () => {
      bag.push({ title: `${d.read_as.ingredients.join(' + ')}, ${d.read_as.form}`, text: d.brand ? d.brand.name : asText(d), mrp: d.mrp, units: d.units });
      drawBag();
      add.textContent = 'Added to my medicines';
      add.disabled = true;
    };
    box.append(add);
  }
  if (d.shops && d.decision !== 'UNREAD') box.append(buying(d));
  if (d.twin) box.append(slip(d));
  $('#result').replaceChildren(...box.childNodes);
  $('#result').className = d.decision;
}

function drawFoods(d) {
  const box = $('#foodresult'), row = (i, price, best, why) => {
    const f = foods[i], remove = el('button', { type: 'button', textContent: 'Remove', onclick: () => { foods.splice(i, 1); refreshFoods(); } });
    return el('div', { className: 'row' + (best ? ' best' : '') },
      el('div', {}, el('h3', { textContent: f.product }), why && el('p', { className: 'bad', textContent: why }),
        ...f.label.notes.map(t => el('p', { textContent: 'This pack ' + t })), f.label.protein_percent !== null && el('p', { textContent: `${Math.round(f.label.protein_percent * 10) / 10} g protein in 100 g` })),
      el('div', {}, price && el('p', { className: 'price', textContent: rupees(price) }), remove));
  };
  box.replaceChildren(...d.groups.map(g => el('div', { className: 'group' }, el('h2', { textContent: cap(g.kinds.join(' and ')) }),
    el('p', { className: 'hint', textContent: 'Price of 25 g of protein, going by the label' }), ...g.items.map((x, k) => row(x.index, x.price, k === 0 && g.items.length > 1)))),
    d.left_out.length ? el('div', { className: 'group' }, el('h2', { textContent: 'Not ranked' }), ...d.left_out.map(x => row(x.index, null, false, x.why))) : '');
}
const refreshFoods = () => foods.length ? run($('#foodresult'), () => post('/api/compare', { items: foods }), drawFoods, 'Comparing') : emptyFood();
const emptyFood = () => $('#foodresult').replaceChildren(el('p', { className: 'empty', textContent: 'Your packs will be compared here. A price is shown only when the label agrees with itself.' }));

document.querySelectorAll('nav [data-tab]').forEach(b => b.onclick = () => {
  document.querySelectorAll('nav [data-tab]').forEach(x => x.setAttribute('aria-pressed', x === b));
  document.querySelectorAll('main').forEach(m => { m.hidden = m.id !== b.dataset.tab; });
});
$('#medform').onsubmit = e => {
  e.preventDefault();
  const v = Object.fromEntries(new FormData(e.target));
  run($('#result'), () => post('/api/medicine', v), d => drawMedicine(d), 'Looking it up');
};
$('#photo').onchange = e => {
  const f = e.target.files[0];
  e.target.value = '';
  if (f) run($('#result'), () => post('/api/read?kind=medicine', f), d => drawMedicine(d, URL.createObjectURL(f)), 'Patram is reading the strip.');
};
$('#rxphoto').onchange = e => {
  const f = e.target.files[0];
  e.target.value = '';
  if (f) run($('#bagresult'), () => post('/api/read?kind=prescription', f), d => drawPrescription(d, URL.createObjectURL(f)), 'Patram is reading the prescription.');
};
$('#foodphoto').onchange = e => {
  const f = e.target.files[0];
  e.target.value = '';
  if (f) run($('#foodresult'), () => post('/api/read?kind=food', f), d => {
    const form = $('#foodform');
    form.reset();
    for (const [k, v] of Object.entries(d.values)) form.elements[k].value = v;
    form.elements.ingredients.value = d.ingredients;
    $('#foodresult').replaceChildren(el('h2', { textContent: 'Check these against the pack' }), el('p', { textContent: 'Patram filled in the form. Correct anything that is wrong, name the product, then add it.' }), list([...d.conflicts, ...d.unread]));
    form.elements.product.focus();
  }, 'Patram is reading the label.');
};
$('#foodform').onsubmit = async e => {
  e.preventDefault();
  const { product, ingredients, ...values } = Object.fromEntries(new FormData(e.target));
  try {
    foods.push({ product, ingredients, values, label: await post('/api/food', { values, ingredients }) });
    e.target.reset();
    refreshFoods();
  } catch (err) { $('#foodresult').replaceChildren(el('p', { className: 'error', textContent: err.message })); }
};

$('#bagform').elements.start.oninput = bagHint;
$('#bagform').onsubmit = e => {
  e.preventDefault();
  run($('#bagresult'), () => post('/api/bag', { start: e.target.elements.start.value, items: bag }), drawBagResult, 'Checking');
};

(async () => {
  emptyFood();
  const now = new Date();
  $('#bagform').elements.start.value = new Date(now - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  drawBag();
  status = await (await fetch('/api/status')).json();
  $('#result').replaceChildren(el('p', { className: 'empty', textContent: `Your answer will appear here, beside the official price it came from. ${status.products.toLocaleString('en-IN')} tablets and capsules can be matched, using the list of ${status.list_date}.` }));
  if (!status.patram) {
    for (const id of ['photo', 'foodphoto', 'rxphoto']) { $('#' + id).disabled = true; $('#' + id).parentElement.classList.add('off'); }
    $('#modelnote').textContent = $('#foodnote').textContent = $('#rxnote').textContent = 'Photo reading is off here because Patram needs a GPU. Type a medicine, or try a page Patram has already read.';
    $('#typed').open = true;
  } else if (status.away) $('#modelnote').textContent = $('#foodnote').textContent = $('#rxnote').textContent = 'Hide any names first. Your photo is sent to our Hugging Face page, where Patram reads it in about 15 seconds.';
  if (status.pages.length) {
    $('#pages').hidden = false;
    $('#pages .thumbs').append(...status.pages.map((id, n) => el('button', { type: 'button', className: 'page', onclick: () => run($('#bagresult'), () => post('/api/page', { id }), d => drawPrescription(d, `/api/example/${id}`), 'Reading') },
      el('img', { src: `/api/example/${id}`, alt: `Made-up prescription ${n + 1}`, loading: 'lazy' }))));
  }
  if (status.examples.length) {
    $('#examples').hidden = false;
    $('#examples .thumbs').append(...status.examples.map((id, n) => {
      const b = el('button', { type: 'button' }, el('img', { src: `/api/example/${id}`, alt: `Example strip ${n + 1}`, loading: 'lazy' }));
      b.onclick = () => run($('#result'), () => post('/api/example', { id }), d => drawMedicine(d, `/api/example/${id}`), 'Looking it up');
      return b;
    }));
  }
})();
