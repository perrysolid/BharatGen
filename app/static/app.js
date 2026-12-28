const $ = s => document.querySelector(s);
const rupees = n => '₹' + n.toLocaleString('en-IN', { minimumFractionDigits: Number.isInteger(n) ? 0 : 2, maximumFractionDigits: 2 });
let status = {}, foods = [], bag = [];
const turns = {};                                     // each answer box has its own count, so work in one never cancels another

// All page text goes through textContent, so nothing printed on a pack can become code.
function el(tag, props = {}, ...kids) {
  const e = Object.assign(document.createElement(tag), props);
  e.append(...kids.filter(k => k !== null && k !== undefined && k !== false));
  return e;
}
const cap = t => t.charAt(0).toUpperCase() + t.slice(1);
const list = items => el('ul', {}, ...items.map(t => el('li', { textContent: cap(t) })));

// Counts what is used: time, site, and phone or computer. Opening the site once with ?mine leaves this browser out.
if (new URLSearchParams(location.search).has('mine')) localStorage.setItem('mine', 1);
const USED = { '/api/medicine': 'medicine', '/api/example': 'medicine', '/api/page': 'prescription', '/api/word': 'word', '/api/pack': 'food', '/api/judge': 'photo' };
const click = what => { if (what && !localStorage.getItem('mine')) fetch('/api/click', { method: 'POST', body: JSON.stringify({ what }), keepalive: true }).catch(() => {}); };

async function post(url, body, count = true) {
  if (count) click(USED[url]);
  const r = await fetch(url, { method: 'POST', body: body instanceof Blob ? body : JSON.stringify(body) });
  const d = await r.json();
  if (!r.ok) throw new Error(d.error);
  return d;
}

// The browser asks our Space itself, so each visitor uses their own free GPU time. If that fails, our server asks instead.
const SPACE = 'https://perrysolidd-s-twin.hf.space/gradio_api';
const KINDS = { medicine: 'Medicine strip', prescription: 'Prescription', food: 'Protein or food label', front: 'Front of a food pack' };

async function smaller(file) {                          // also drops the photo's location
  const im = await createImageBitmap(file), k = Math.min(1, 2000 / Math.max(im.width, im.height));
  const c = el('canvas', { width: Math.round(im.width * k), height: Math.round(im.height * k) });
  c.getContext('2d').drawImage(im, 0, 0, c.width, c.height);
  return new Promise((done, fail) => c.toBlob(b => b ? done(b) : fail(Error('no picture')), 'image/jpeg', .95));
}

async function askSpace(file, kind) {
  const form = new FormData();
  form.append('files', await smaller(file), 'photo.jpg');
  const [path] = await (await fetch(SPACE + '/upload', { method: 'POST', body: form })).json();
  const { event_id } = await (await fetch(SPACE + '/call/read', { method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ data: [{ path, meta: { _type: 'gradio.FileData' } }, KINDS[kind]] }) })).json();
  const said = await (await fetch(`${SPACE}/call/read/${event_id}`, { signal: AbortSignal.timeout(100000) })).text();
  const done = said.match(/event: complete\s+data: (.+)/);
  if (!done) throw Error('The Space could not read it');
  return JSON.parse(JSON.parse(done[1])[2]);
}

async function readPhoto(file, kind) {
  if (status.products && !status.away) return post('/api/read?kind=' + kind, file);
  let raw = null;
  if (!sessionStorage.getItem('server')) try { raw = await askSpace(file, kind); } catch { sessionStorage.setItem('server', 1); }     // refused once, so do not lose time asking again
  const ask = () => raw ? post('/api/judge', { kind, raw }) : post('/api/read?kind=' + kind, file);
  try { return await ask(); } catch (e) {
    if (!(e instanceof TypeError || e instanceof SyntaxError)) throw e;      // no answer at all: the server may be restarting
    await new Promise(r => setTimeout(r, 4000));
    return ask().catch(x => { throw x instanceof TypeError || x instanceof SyntaxError ? Error('The connection was lost. Try the photo again.') : x; });
  }
}

// Shown in turn while a photo is read. Prices are from our two lists; the 50% to 80% is from the Government of India (PIB release 2242928).
const FACTS = ['Government stores sell medicines about 50% to 80% cheaper than branded ones.',
  'Same salt, pantoprazole 40 mg: one brand is ₹2.80 a tablet, another is ₹15.25.',
  '6,164 brands have an exact twin on the government list.',
  'Atorvastatin 10 mg is sold under 60 brand names on our list.',
  'Netmeds, Tata 1mg, PharmEasy and Apollo all sell online. Compare them before you buy.',
  'Patram reads a strip three times. All three readings must agree.',
  'A pack can say “No added sugar” and still list sugar on the back.'];
let fact = Math.floor(Math.random() * FACTS.length);

// Only the newest request may draw, so a slow old photo cannot replace a newer answer.
async function run(box, job, draw, waiting, photo) {
  const mine = turns[box.id] = (turns[box.id] || 0) + 1, start = Date.now();
  const note = el('p', { className: 'waiting', textContent: waiting });
  box.replaceChildren(...(photo ? [el('div', { className: 'scan' }, el('img', { src: photo, alt: '' }), el('i'))] : []), note,
    ...(photo ? [el('p', { className: 'hint', textContent: 'Patram runs on a shared GPU, so this can take up to a minute.' }), el('div', { className: 'fact' }, el('h3', { textContent: 'Did you know?' }), el('p', { textContent: FACTS[fact] }))] : []));
  if (photo && innerWidth < 832) box.scrollIntoView();
  const tick = setInterval(() => {
    const s = Math.round((Date.now() - start) / 1000), line = box.querySelector('.fact p');
    note.textContent = `${waiting} ${s} s`;
    if (line && s % 6 === 0) line.replaceWith(el('p', { textContent: FACTS[fact = (fact + 1) % FACTS.length] }));
  }, 1000);
  try {
    const d = await job();
    if (mine !== turns[box.id]) return;
    await draw(d);
    if (innerWidth < 832) box.scrollIntoView();          // on a phone the answer is below the form
  } catch (e) {
    if (mine === turns[box.id]) box.replaceChildren(el('p', { className: 'error', textContent: e.message }));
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

function drawBag(busy) {
  $('#bagitems').replaceChildren(...bag.map((m, i) => {
    const field = (label, name, props = {}) => el('label', {}, label, el('input', { value: m[name] ?? '', oninput: e => { m[name] = e.target.value; bagHint(); keep(); }, autocomplete: 'off', ...props }));
    return el('fieldset', { className: 'dose' }, el('legend', { textContent: cap(m.title) }),
      el('div', { className: 'pair' }, field('Times', 'times', { placeholder: '08:00, 20:00' }), field('Tablets each time', 'tablets', { inputMode: 'decimal' }), field('Number of days', 'days', { inputMode: 'numeric' })),
      m.problems?.length > 0 && el('p', { className: 'note bad', textContent: cap(m.problems.join('; ')) + '.' }),
      el('button', { type: 'button', textContent: 'Remove', onclick: () => { bag.splice(i, 1); drawBag(); } }));
  }));
  $('#bagform .go').hidden = !bag.length;
  document.querySelector('[data-tab=bag]').textContent = bag.length ? `My medicines (${bag.length})` : 'My medicines';
  if (!busy) bagHint();
  keep();
}

// Also clears an old result, so reminders with outdated times cannot be downloaded.
function bagHint() {
  turns.bagresult = (turns.bagresult || 0) + 1;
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
    ...(rest.length ? [el('h3', { textContent: 'Not added' }), ...rest.map(notAdded)] : []));
}

function drawWord(d, url) {
  const answer = el('div', {}), pick = (b, c) => {
    for (const x of b.parentNode.children) x.setAttribute('aria-pressed', x === b);
    answer.replaceChildren(el('h3', { textContent: `The salt in ${c.name} is ${c.salt}` }), ...(c.products.length ? [
      el('p', { textContent: 'The government list has it in these strengths. Choose the one on the paper.' }),
      ...c.products.map(p => el('button', { type: 'button', className: 'offer', onclick: () => { go('medicine'); $('#medform').elements.text.value = p.name; $('#typed').open = true; $('#medform').requestSubmit(); } },
        el('span', { textContent: p.name }), el('b', { textContent: rupees(p.mrp) }), el('small', { textContent: `Pack of ${p.pack.replace("'s", '')}` }))), stores(c.products.length === 1 && c.products[0])]
      : [el('p', { textContent: 'The government list has no price for this salt on its own.' })]));
  };
  $('#bagresult').replaceChildren(el('img', { className: 'word', src: url, alt: 'A medicine name written by a doctor' }), el('h2', { textContent: `Patram reads “${d.read}”` }),
    el('p', { textContent: 'Which name is on the paper?' }), el('div', { className: 'choices' }, ...d.choices.map(c => { const b = el('button', { type: 'button', className: 'plain', textContent: c.name }); b.onclick = () => pick(b, c); return b; })), answer);
}

// Handwriting is easy to misread, so similar names are only offered. The person picks, or types what the paper says.
function notAdded(x) {
  const names = x.status === 'choose' ? x.choices.slice(0, 4) : x.maybe || [];
  return el('div', { className: 'claim maybe' }, el('h3', { textContent: x.written }), el('p', { textContent: x.status === 'choose' ? 'More than one medicine has this name.' : cap(x.problems[0]) + '.' }),
    names.length > 0 && el('p', { textContent: 'Is it one of these? Pick one only if it is what the paper says.' }),
    names.length > 0 && el('div', { className: 'choices' }, ...names.map(n => el('button', { type: 'button', className: 'plain', textContent: n, onclick: () => { go('medicine'); $('#medform').elements.text.value = n; $('#typed').open = true; $('#medform').requestSubmit(); } }))));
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

// Where to get the government price: the name to ask for, a map of nearby stores (the map asks for location, not us), and the official list.
const stores = twin => el('div', { className: 'stores' }, el('h3', { textContent: 'Get it at a Jan Aushadhi store' }),
  twin && el('p', {}, el('span', { textContent: 'Ask for' }), ' ', el('b', { textContent: twin.name }), twin.code ? ` (${twin.code})` : ''),
  el('p', { className: 'shops' }, out('Stores near me', 'https://www.google.com/maps/search/?api=1&query=Jan+Aushadhi+Kendra+near+me'), out('Official store list', 'https://janaushadhi.gov.in/near-by-kendra')),
  el('p', { className: 'hint', textContent: 'Call the store first to check that it is in stock.' }));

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
  const shops = name => el('p', { className: 'shops' }, ...d.shops.map(s => out(s.shop, s.find + encodeURIComponent(name))));
  const least = Math.min(...d.others.map(b => b.unit_price));
  if (d.others.length) box.append(el('h2', { textContent: d.your_unit_price ? 'Buy a cheaper brand online' : 'Buy the same medicine online' }),
    el('p', { className: 'hint', textContent: `Same drug, strength and form. MRPs from ${d.brand_date}; each shop shows today's price.` }),
    ...d.others.map(b => el('div', { className: 'row' + (b.unit_price === least ? ' best' : '') }, el('div', {}, el('h3', {}, el('a', { href: b.url, target: '_blank', rel: 'noopener', textContent: b.name })), el('p', { textContent: `${b.maker}. MRP ${rupees(b.mrp)} for ${b.units}` })),
      el('div', {}, el('p', { className: 'price', textContent: rupees(b.unit_price) }), el('p', { textContent: 'each' })), shops(b.name.replace(/\s+\d+\s*'?\s*s$/i, '')))));
  box.append(el('h2', { textContent: 'Search every shop by salt' }), el('p', { textContent: 'These open each shop’s own search. Match the drug, strength and form before you buy, and keep your prescription ready.' }),
    ...d.shops.map(s => out(s.shop, s.url)), out('Find a Jan Aushadhi store', 'https://janaushadhi.gov.in/near-by-kendra'));
  return box;
}

// The two prices, large. Yours is struck out only when the government price is lower.
function prices(d) {
  const one = (kind, price, words) => el('p', { className: kind }, el('b', { textContent: rupees(price) }), el('span', { textContent: words }));
  const lower = d.your_unit_price && d.twin.unit_price < d.your_unit_price;
  return el('div', { className: 'prices' }, d.your_unit_price && one(lower ? 'was' : 'own', d.your_unit_price, 'Your price, each'), one(lower || !d.your_unit_price ? 'now' : 'own', d.twin.unit_price, 'Government price, each'));
}

function drawMedicine(d, photo) {
  if (d.choices) return drawChoices(d);
  const box = el('div', { className: d.decision });
  box.append(el('h2', { textContent: HEAD[d.decision](d) }));
  if (d.decision === 'UNREAD') {
    box.append(el('p', { textContent: 'S Twin gives no answer when its readings of the strip do not agree. Photograph the printed side in good light, or type the details.' }), list(d.problems));
  } else if (d.decision !== 'SAME') box.append(el('div', { className: 'answer' }, list(d.reasons)));

  if (d.decision === 'SAME') box.append(prices(d), stores(d.twin));
  if (d.shops && d.decision !== 'UNREAD') box.append(buying(d));
  if (d.decision === 'SAME' && d.your_unit_price && d.twin.unit_price < d.your_unit_price) {
    const n = Math.floor(d.mrp / d.twin.unit_price + 1e-9);
    box.append(el('div', { className: 'twins' },
      el('div', { className: 'strip' }, el('p', { className: 'count' }, el('b', { textContent: rupees(d.mrp) }), ` buys ${d.units} of yours`), pills(d.units)),
      el('div', { className: 'strip twin' }, el('p', { className: 'count' }, 'The same money covers ', el('b', { textContent: n }), ' of its twin' + (n > 300 ? ' (300 shown)' : '')), pills(n))));
  }
  if (d.read_as?.drugs.length) {
    const inside = el('div', {}, el('p', { className: 'hint', textContent: `The real shape of ${d.read_as.drugs.slice(0, 3).join(', ')}` }));
    box.append(inside);
    setTimeout(() => window.showMolecule?.(inside, d.read_as.drugs));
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

function go(tab) {
  document.querySelectorAll('nav [data-tab]').forEach(x => x.setAttribute('aria-pressed', x.dataset.tab === tab));
  document.querySelectorAll('main').forEach(m => { m.hidden = m.id !== tab; });
  scrollTo(0, 0);
  example(tab);
}

/* Coming in: with Google, or as a guest */
let me = null;
function comeIn(name) {
  document.body.classList.remove('outside');
  $('#enter').hidden = true;
  $('#inside').hidden = false;
  $('#logout').hidden = !name;
  $('#logout').textContent = `Sign out, ${name}`;
  me = name;
  $('#kept').textContent = name ? 'Saved to your account. Remove every medicine to delete the list.' : 'This list disappears when you close the page.';
}
function asGuest() {
  if (!document.body.classList.contains('outside')) return;
  click('guest');
  sessionStorage.setItem('guest', 1);
  comeIn(null);
}
$('#guest').onclick = () => { asGuest(); go('medicine'); };
$('#google').onclick = async e => {
  const b = e.currentTarget;
  b.disabled = true;
  $('#loginnote').textContent = '';
  click('google');
  try { location.href = (await post('/api/login', {})).url; } catch (err) { $('#loginnote').textContent = err.message; b.disabled = false; }
};
$('#logout').onclick = async () => { await post('/api/logout', {}).catch(() => {}); localStorage.removeItem('signedin'); location.href = '/'; };
async function whoAmI() {
  const q = new URLSearchParams(location.search), verifier = q.get('neon_auth_session_verifier');
  if (q.size) history.replaceState(null, '', '/');
  if (q.has('error')) $('#loginnote').textContent = 'Sign-in did not work. You can continue as a guest.';
  if (sessionStorage.getItem('guest')) comeIn(null);
  if (!verifier && !localStorage.getItem('signedin')) return;
  const d = await (await fetch('/api/me' + (verifier ? '?verifier=' + encodeURIComponent(verifier) : ''))).json();
  if (d.error) $('#loginnote').textContent = d.error;
  if (!d.name) return localStorage.removeItem('signedin');
  localStorage.setItem('signedin', 1);
  comeIn(d.name);
  bag.push(...d.items);
  drawBag($('#bagresult .waiting'));                   // a prescription may already be being read
}
let saving = 0;
function keep() {                                      // a signed-in person's list follows them to another phone
  if (!me) return;
  clearTimeout(saving);
  saving = setTimeout(() => post('/api/list', { items: bag }).catch(err => { $('#kept').textContent = err.message; }), 800);
}
document.querySelectorAll('nav [data-tab]').forEach(b => { b.onclick = () => go(b.dataset.tab); });
document.querySelectorAll('[data-go]').forEach(b => { b.onclick = () => { asGuest(); go(b.dataset.go); }; });
$('#medform').onsubmit = e => {
  e.preventDefault();
  const v = Object.fromEntries(new FormData(e.target));
  run($('#result'), () => post('/api/medicine', v), d => drawMedicine(d), 'Looking it up');
};
$('#photo').onchange = e => {
  const f = e.target.files[0];
  e.target.value = '';
  if (!f) return;
  const url = URL.createObjectURL(f);
  run($('#result'), () => readPhoto(f, 'medicine'), d => drawMedicine(d, url), 'Patram is reading the strip.', url);
};
$('#rxphoto').onchange = e => {
  const f = e.target.files[0];
  e.target.value = '';
  if (!f) return;
  const url = URL.createObjectURL(f);
  run($('#bagresult'), () => readPhoto(f, 'prescription'), d => drawPrescription(d, url), 'Patram is reading the prescription.', url);
};
const VERDICT = { 'matches': 'yes', 'does not match': 'no', 'cannot tell': 'maybe' };
let back = null, front = null, sides = {}, sample = false;

function fillFood(d) {
  const form = $('#foodform');
  form.reset();
  for (const [k, v] of Object.entries(d.values)) form.elements[k].value = v;
  form.elements.ingredients.value = d.ingredients;
}
const foodForm = () => { const { product, ingredients, ...values } = Object.fromEntries(new FormData($('#foodform'))); return { values, ingredients }; };

function drawPack(d, claims) {
  const wrong = claims?.filter(c => c.verdict === 'does not match').length;
  const title = !claims ? 'Now add the front' : wrong ? `${wrong} ${wrong === 1 ? 'claim does' : 'claims do'} not match the back` : claims.length ? 'The front matches the back' : 'No claim could be read on the front';
  $('#foodresult').replaceChildren(el('h2', { className: wrong ? 'bad' : claims?.length ? 'good' : '', textContent: title }),
    el('div', { className: 'sides' }, ...['front', 'back'].filter(k => sides[k]).map(k => el('img', { src: sides[k], alt: k === 'front' ? 'Front of the pack' : 'Back of the pack' }))),
    ...(claims || []).map(c => el('div', { className: 'claim ' + VERDICT[c.verdict] }, el('h3', { textContent: c.claim }), el('p', { className: 'verdict', textContent: cap(c.verdict) }), el('p', { textContent: cap(c.why) + '.' }))),
    ...(d.conflicts.length ? [el('h3', { textContent: 'The back disagrees with itself' }), list(d.conflicts)] : []), ...(d.unread.length ? [el('h3', { textContent: 'Fill these in yourself' }), list(d.unread)] : []),
    el('p', { className: 'hint', textContent: 'Patram filled in the form. Correct anything that is wrong, name the product, then add it to compare prices.' }));
}

async function bothSides() {
  const { claims } = await post('/api/claims', { ...foodForm(), front: { text: front.text, fields: front.fields }, back_text: back.raw.text });
  return claims;
}
function side(input, kind, take) {
  $(input).onchange = e => {
    const f = e.target.files[0];
    e.target.value = '';
    if (!f) return;
    if (sample) { back = front = null; sides = {}; sample = false; }       // a sample's other side must not be checked against this photo
    const url = URL.createObjectURL(f);
    run($('#foodresult'), () => readPhoto(f, kind), async d => {
      take(d, url);
      try {
        if (back) drawPack(back, front && await bothSides());
        else $('#foodresult').replaceChildren(el('h2', { textContent: 'Now add the back' }), el('div', { className: 'sides' }, el('img', { src: url, alt: 'Front of the pack' })));
      } catch (err) { $('#foodresult').replaceChildren(el('p', { className: 'error', textContent: err.message })); }
    }, 'Patram is reading the label.', url);
  };
}
side('#foodphoto', 'food', (d, url) => { back = d; sides.back = url; fillFood(d); });
side('#frontphoto', 'front', (d, url) => { front = d.raw; sides.front = url; });

$('#foodform').onsubmit = async e => {
  e.preventDefault();
  const { product, ingredients, ...values } = Object.fromEntries(new FormData(e.target));
  try {
    foods.push({ product, ingredients, values, label: await post('/api/food', { values, ingredients }) });
    e.target.reset();
    back = front = null;
    sides = {};
    refreshFoods();
  } catch (err) { $('#foodresult').replaceChildren(el('p', { className: 'error', textContent: err.message })); }
};

$('#bagform').elements.start.oninput = bagHint;
$('#bagform').onsubmit = e => {
  e.preventDefault();
  keep();
  run($('#bagresult'), () => post('/api/bag', { start: e.target.elements.start.value, items: bag }), drawBagResult, 'Checking');
};

// A real answer to look at before the visitor adds anything. It is labelled, not counted, and never enters their list or form.
const EXAMPLES = {
  medicine: ['#result', 'Amlong 5', () => post('/api/medicine', { text: 'Amlong 5' }, false), d => drawMedicine(d)],
  bag: ['#bagresult', 'a word written by a real doctor', () => post('/api/word', { id: status.words[0] }, false), d => { drawWord(d, `/api/example/${status.words[0]}`); $('#bagresult .choices button').click(); }],
  food: ['#foodresult', 'a sample pack', () => post('/api/pack', { id: 'ev01.jpg' }, false), d => {
    const mine = sides;
    sides = { front: '/api/example/front-ev01.jpg', back: '/api/example/back-ev01.jpg' };
    drawPack(d.back, d.claims);
    sides = mine;
    $('#foodresult > .hint').remove();
  }],
};
async function example(tab) {
  if (!EXAMPLES[tab] || !status.products) return;
  const [box, name, job, draw] = EXAMPLES[tab], idle = () => $(box + ' > .empty') && !(tab === 'bag' && bag.length) && !(tab === 'food' && foods.length);
  if (!idle()) return;
  try {
    const d = await job();
    if (!idle()) return;
    draw(d);
    $(box).prepend(el('p', { className: 'example', textContent: `Example: ${name}` }));
  } catch { /* the page still works without it */ }
}

(async () => {
  emptyFood();
  whoAmI().catch(() => {});
  const now = new Date();
  $('#bagform').elements.start.value = new Date(now - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  drawBag();
  status = await (await fetch('/api/status')).json();
  if (!$('#result').childNodes.length) $('#result').replaceChildren(el('p', { className: 'empty', textContent: `${status.products.toLocaleString('en-IN')} government prices, from the list of ${status.list_date}.` }));
  if (!status.patram) {
    for (const id of ['photo', 'foodphoto', 'frontphoto', 'rxphoto']) { $('#' + id).disabled = true; $('#' + id).parentElement.classList.add('off'); }
    $('#modelnote').textContent = $('#foodnote').textContent = $('#rxnote').textContent = 'Photo reading is off here because Patram needs a GPU. Type a medicine, or try a page Patram has already read.';
    $('#typed').open = true;
  }
  example(document.querySelector('nav [data-tab][aria-pressed=true]').dataset.tab);
  if (!status.examples.length) $('#typed').open = true;
  if (status.pages.length) {
    $('#pages').hidden = false;
    $('#pages .thumbs').append(...status.pages.map((id, n) => el('button', { type: 'button', className: 'page', onclick: () => run($('#bagresult'), () => post('/api/page', { id }), d => drawPrescription(d, `/api/example/${id}`), 'Reading') },
      el('img', { src: `/api/example/${id}`, alt: `Made-up prescription ${n + 1}`, loading: 'lazy' }))));
  }
  if (status.words.length) {
    $('#words').hidden = false;
    const word = id => el('button', { type: 'button', className: 'scribble', onclick: () => { asGuest(); go('bag'); run($('#bagresult'), () => post('/api/word', { id }), d => drawWord(d, `/api/example/${id}`), 'Reading'); } },
      el('img', { src: `/api/example/${id}`, alt: 'A medicine name written by a doctor' }));
    $('#words .thumbs').append(...status.words.map(word));
    $('#scribbles').append(...status.words.slice(0, 4).map(word));
  }
  if (status.packs.length) {
    $('#packs').hidden = false;
    $('#packs .thumbs').append(...status.packs.map((id, n) => el('button', { type: 'button', className: 'page', onclick: () => run($('#foodresult'), () => post('/api/pack', { id }), d => {
      sample = true;
      back = d.back; front = d.front; sides = { front: `/api/example/front-${id}`, back: `/api/example/back-${id}` };
      fillFood(d.back);
      $('#foodform').elements.product.value = ['Atta Biscuits', 'Mango Drink', 'Besan Sev', 'Ragi Cookies'][id.startsWith('ev') ? id[3] - 1 : -1] || `Sample protein ${id.slice(2, 4) * 1}`;
      drawPack(d.back, d.claims);
    }, 'Reading') }, el('img', { src: `/api/example/front-${id}`, alt: `Made-up pack ${n + 1}`, loading: 'lazy' }))));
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
