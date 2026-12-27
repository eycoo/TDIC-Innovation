import { statuses, regulations, names, percent, esc, value, counts, prepare, draftData } from './review.js';

const main = document.querySelector('main');
const nav = document.querySelector('nav');
const dialog = document.querySelector('dialog');
const routes = { ringkasan: 'Ringkasan', pasal: 'Pasal', data: 'Data & Draf' };
const icons = {
  ringkasan: '<path d="M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z"/>',
  pasal: '<path d="M4 3h12l4 4v14H4zM8 10h8M8 14h8M8 18h5"/>',
  data: '<path d="M4 3h16v18H4zM8 8h8M8 12h8M8 16h5"/>',
  chevron: '<path d="m6 9 6 6 6-6"/>',
  close: '<path d="M5 5l14 14M19 5 5 19"/>',
};
const icon = (key) =>
  `<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${icons[key]}</svg>`;
const more = (title, body) =>
  `<details><summary>${title}${icon('chevron')}</summary><div class="more">${body}</div></details>`;
const repo = 'https://github.com/eycoo/TDIC-Innovation';
const overviewTitle = (p) =>
  `<span class="desktop-heading">Perbandingan varian</span><span class="phone-title">${p.title}</span>`;
const external = (href, text) =>
  `<a class="link" href="${href}" target="_blank" rel="noreferrer">${text}</a>`;
const law = 'https://peraturan.go.id/files/';
const home = (p) => `#${p.slug}`;
const href = (p, route) => (route === 'ringkasan' ? home(p) : `${home(p)}/${route}`);
const cta = (url, label, style = '') => `<a class="button ${style}" href="${url}">${label}</a>`;
const choose = '<button class="button" data-popup="choose">Ganti varian</button>';
const info = '<button class="button info" data-popup="info">Info</button>';
const photo = (kind) =>
  `<img class="vehicle" width="1000" height="564" src="assets/${kind}.webp" alt="Ilustrasi ${kind} yang ditandai dengan warna biru" title="Ilustrasi komponen, bukan gambar teknik pabrikan">`;
const stat = (n, label, color = '') =>
  `<div class="stat ${color}"><strong>${n}</strong><span>${label}</span></div>`;
const dot = (tone) => `<i class="dot ${tone}" aria-hidden="true"></i>`;
const badge = (text, tone) => `<span class="badge ${tone}">${text}</span>`;
const pill = (key) => badge(...statuses[key]);
const titleRow = (heading, action = '') => `<div class="section-title"><h2>${heading}</h2>${action}</div>`;
const sourceList = () =>
  `<p>${external('https://www.toyota.astra.co.id/product/avanza', 'Toyota Avanza')} &nbsp; ${external('https://www.toyota.astra.co.id/product/veloz-hybrid-ev', 'Toyota Veloz Hybrid')}</p>`;
const voltage =
  'Kedua uji berlaku untuk tegangan di atas 60 hingga 1.500 volt arus searah, atau di atas 30 hingga 1.000 volt arus bolak-balik.';
const voltageLink = external(
  'https://peraturan.bpk.go.id/Download/162316/Permenhub%20Nomor%2086%20Tahun%202020.pdf',
  'PM 86 Tahun 2020, Pasal 2 ayat (5)',
);
const statusOrder = ['DIFF', 'UNKNOWN', 'SAME', 'SUPPORT_DIFF', 'NA'];
const unOrder = ['NEW_APPROVAL', 'TYPE_CHANGE', 'EXPERT_REVIEW', 'UNKNOWN', 'NOT_APPLICABLE'];
const draftOrder = ['V', 'H', 'I', 'missing'];
let plans, draft, veloz, active, route;

function bar(tally, order) {
  const keys = order.filter((k) => tally[k]);
  const description = keys.map((k) => `${tally[k]} ${statuses[k][0]}`).join(', ');
  return `<div class="bar" role="img" aria-label="${description}" title="${description}">${keys.map((k) => `<i class="${statuses[k][1]}" style="flex:${tally[k]}"></i>`).join('')}</div>`;
}

function ring(total, tally, order, caption) {
  let n = 0;
  const stops = order
    .filter((k) => tally[k])
    .map((k) => {
      const start = n;
      n += (tally[k] / total) * 100;
      return `var(--${statuses[k][1]}-bar) ${start}% ${n}%`;
    });
  return `<div class="ring" style="background:conic-gradient(${stops.join(',')})"><span>${caption}</span></div>`;
}

function shell(p, title, stats, body, back = '') {
  const backLink = cta(home(p), 'Kembali', 'back');
  return `<div class="mobile-top">${back ? backLink : '<span class="brand"><b>HG</b>HomoloGuard</span>'}${choose}</div>
    <header><div class="page-title">${back ? backLink : ''}<h1>${title}</h1>${back ? info : ''}</div>
    <div class="stats">${stats}</div></header>
    ${p.example ? '<p class="notice">Contoh simulasi. Varian pembanding bukan pengumuman produk Toyota.</p>' : ''}
    ${body}<button class="button phone-info" data-popup="info">Lihat informasi tambahan</button>`;
}

function summaryStats(p) {
  return (
    stat(p.changed, 'Spesifikasi berbeda', p.changed ? 'red' : '') +
    stat(`${p.missing} dari ${p.primary.length}`, 'Spesifikasi tanpa data')
  );
}

function pairLink(p) {
  const description = `<small>${p === veloz ? `${draft.filled} dari ${draft.total} kolom draf terisi` : p.headline}</small>`;
  return `<a class="pair ${p === active ? 'selected' : ''}" href="${home(p)}" ${p === active ? 'aria-current="true"' : ''}><b>${p.title}</b>${description}</a>`;
}

function matrix() {
  const rows = plans
    .map((p) => {
      const heat = p.simulation
        .map((r) => {
          const label = `${regulations[r.id]}, ${statuses[r.status][0]}`;
          return `<i class="${statuses[r.status][1]}" title="${label}" aria-label="${label}" role="img"></i>`;
        })
        .join('');
      return `<a href="${home(p)}" class="matrix-row ${p.example ? 'example' : ''} ${p === active ? 'selected' : ''}" ${p === active ? 'aria-current="true"' : ''}>
      <span>${p.title}</span><span class="profile">${bar(p.tally, statusOrder)}<b>${p.gaps.length ? 'Cek setir' : `${p.changed} berbeda`}</b></span>
      ${pill(p.extra)}<span class="heat">${heat}</span></a>`;
    })
    .join('');
  return `<section class="panel matrix"><div class="section-title"><h2>Perbandingan tersimpan</h2>
    <div class="legend">${['DIFF', 'EXPERT_REVIEW', 'UNKNOWN', 'SAME', 'NA'].map((k) => `<span>${dot(statuses[k][1])}${k === 'UNKNOWN' ? 'Data kurang' : statuses[k][0]}</span>`).join('')}</div></div>
    <div class="matrix-row columns"><span>Varian mobil</span><span>29 spesifikasi utama</span><span>Uji tambahan</span><span>7 aturan PBB</span></div>${rows}</section>`;
}

function comparison(p) {
  const field =
    p.gaps[0] ?? p.dimensions.find((d) => !p.changed && d.field === 'length_mm') ?? p.focus.fields[0];
  const part =
    p.vehicles[1] === 'avanza_15G_MT' ? 'transmisi' : p.tests.length && !p.gaps.length ? 'baterai' : null;
  const same = p.vehicles[0] === p.vehicles[1];
  const values = ['ref', 'cand']
    .map(
      (side, i) =>
        `<div><span>${p.labels[i]}</span><strong>${same ? (i ? 'Pembanding' : 'Acuan') : value(field.field, field[side])}</strong></div>`,
    )
    .join('');
  let reason = `Belum ada bukti bahwa kedua varian satu tipe. Data ${p.missing} spesifikasi utama belum tersedia.`;
  if (p.changed)
    reason =
      'Perbedaan spesifikasi utama bisa mewajibkan uji tipe baru. Cocokkan spesifikasi kedua varian dengan data pabrikan.';
  if (part === 'transmisi')
    reason =
      'Jenis transmisi termasuk spesifikasi utama. Periksa jenis transmisi kedua varian karena perbedaan ini bisa mewajibkan uji tipe baru. Mode perpindahan gigi manual belum ikut dinilai.';
  if (p.gaps.length)
    reason =
      'Aturan yang diperiksa belum mencakup posisi setir. Minta tim teknis menilai perubahan ini secara terpisah.';
  if (p === veloz)
    reason =
      'Panjang dan lebar kedua varian berbeda. Tim teknis perlu menilai perubahan ini karena ketentuan dimensi di Pasal 55 ayat (3) huruf c tidak mencakup mobil penumpang kategori M1.';
  return `<section class="panel comparison"><div class="section-title"><h2>${p.headline}</h2>${badge(p.changed ? 'Cek syarat uji tipe' : 'Data belum cukup', p.changed ? 'red' : 'amber')}${info}</div>
    <div class="compare-body ${part ? '' : 'text-only'}">${part ? photo(part) : ''}<div class="compare-text">
      ${!same && field.field !== 'transmission_operation' ? `<p>${names[field.field]}</p>` : ''}<div class="values">${values}</div>
      ${more('Mengapa perlu diperiksa?', reason)}</div></div>
      ${cta(href(p, 'pasal'), 'Lihat dasar aturan', 'primary phone-cta')}</section>`;
}

function breakdown(p) {
  const labels = statusOrder
    .filter((k) => p.tally[k])
    .map((k) => {
      const label = k === 'DIFF' && p.changed === 1 ? p.headline : statuses[k][0];
      return `<a class="line" href="${home(p)}/pasal/${k.toLowerCase()}">${dot(statuses[k][1])}${label}<b class="${statuses[k][1]}">${p.tally[k]}</b></a>`;
    })
    .join('');
  return `<section class="panel breakdown"><h2>${p.primary.length} spesifikasi utama</h2>${bar(p.tally, statusOrder)}${labels}</section>`;
}

function international(p) {
  const tally = counts(p.simulation);
  const groups = unOrder
    .filter((k) => tally[k])
    .map((k) => {
      const buttons = p.simulation
        .filter((r) => r.status === k)
        .map(
          (r) => `<button class="tag ${statuses[k][1]}" data-popup="${r.id}">${regulations[r.id]}</button>`,
        )
        .join('');
      return `<div><div class="line">${dot(statuses[k][1])}${statuses[k][0]}<b>${tally[k]}</b></div><div class="tags">${buttons}</div></div>`;
    })
    .join('');
  return `<section id="simulasi" class="panel international" tabindex="-1">${titleRow('Simulasi aturan PBB', badge('Opsional', 'gray'))}
    <div class="chart">${ring(p.simulation.length, tally, unOrder, `<strong>${p.simulation.length}</strong>aturan`)}<div>${groups}</div></div></section>`;
}

function draftLegend() {
  return `<div class="legend">${['dari data publik', 'dihitung', 'perlu dicek', 'kosong']
    .map((label, i) => {
      const k = draftOrder[i];
      return `<span>${dot(statuses[k][1])}${draft.tally[k]} ${label}</span>`;
    })
    .join('')}</div>`;
}
function draftCard() {
  return `<section class="panel draft-card"><h2>Draf formulir Veloz Hybrid</h2><div class="mini">
    <div><strong>${percent(draft.filled, draft.total)}</strong> <b>${draft.filled} dari ${draft.total} kolom terisi</b>${bar(draft.tally, draftOrder)}${draftLegend()}</div>${photo('baterai')}</div>
    ${cta(href(veloz, 'data'), 'Lihat isi draf Veloz')}</section>`;
}

function overview(p) {
  return shell(
    p,
    overviewTitle(p),
    summaryStats(p),
    `
    <div class="panel tools"><button class="picker" data-popup="choose">${p.title}${icon('chevron')}</button>
      <div class="switch"><button aria-pressed="true" data-target="indonesia">Aturan Indonesia</button><button aria-pressed="false" data-target="simulasi">Simulasi aturan PBB</button></div>
      ${cta(href(p, 'pasal'), 'Lihat dasar aturan', 'primary')}${cta(href(veloz, 'data'), 'Buka draf Veloz')}</div>
    <div class="layout" id="indonesia"><div class="column">${comparison(p)}${matrix()}</div><div class="column">${breakdown(p)}${draftCard()}${international(p)}</div></div>`,
  );
}

function differences(p) {
  const entries = [...p.dimensions, ...p.gaps];
  if (!entries.length) return '';
  return `<section class="panel"><h2>Perubahan yang perlu ditinjau</h2>${entries.map((f) => `<div class="line">${names[f.field]}<b>${value(f.field, f.ref)} dan ${value(f.field, f.cand)}</b></div>`).join('')}
    <p>${p.gaps.length ? 'Posisi setir belum tercakup dalam aturan yang diperiksa.' : 'Pasal 55 ayat (3) huruf c tidak mencakup dimensi kategori M1. Minta tim teknis memeriksanya.'}</p></section>`;
}

function facts(p, item) {
  const raw = p.changes.find((d) => d.field === 'transmission_label');
  return `<div class="facts">${['ref', 'cand']
    .map(
      (side, i) =>
        `<div><b>${p.labels[i]}</b>${
          item.fields
            .map((f) => {
              const extra = item.id === '52.7.c.1' && raw ? `<p>${esc(raw[side])}</p>` : '';
              return `${extra}<p>${item.fields.length > 1 ? `${names[f.field]} ` : ''}<strong>${value(f.field, f[side])}</strong></p>`;
            })
            .join('') || '<p>Tidak berlaku</p>'
        }</div>`,
    )
    .join('')}</div>`;
}

function criterion(p, item) {
  const transmission = item.id === '52.7.c.1';
  const mainDiff = item.status === 'DIFF' && item.class === 'main';
  const note =
    item.status === 'SUPPORT_DIFF'
      ? 'Pastikan perubahan jarak antarroda berasal dari perubahan ukuran ban atau pelek.'
      : item.status === 'UNKNOWN' && item.id === '52.7.i.5'
        ? 'Diameter ban saja belum cukup. Periksa juga indeks bebannya.'
        : item.status === 'UNKNOWN'
          ? 'Lengkapi data kedua varian sebelum menyimpulkan hasil.'
          : transmission
            ? 'Cocokkan jenis transmisi dengan data pabrikan. Kategori otomatis dan manual merupakan penafsiran dari spesifikasi publik.'
            : mainDiff
              ? 'Cocokkan perbedaan ini dengan spesifikasi pabrikan.'
              : '';
  const tolerance = item.fields.find((f) => f.tolerance)?.tolerance;
  return `<section class="panel focus-title">${titleRow(item.title, pill(item.status))}${transmission ? photo('transmisi') : ''}<p>${esc(item.clause)}</p></section>
    <section class="panel"><h2>Perbandingan spesifikasi</h2>${facts(p, item)}${tolerance ? `<p>Toleransi ${esc(tolerance)}</p>` : ''}${note ? `<p>${note}</p>` : ''}</section>
    <section class="panel law"><h2>Dasar aturan dan dampaknya</h2>
      <div>${external(law + 'bn646-2021.pdf', 'PM 23 Tahun 2021, ' + esc(item.clause))}<p>${esc(item.quote)}</p></div>
      ${mainDiff ? `<div class="consequence">${external(law + 'bn547-2018.pdf', 'PM 33 Tahun 2018, Pasal 54 ayat (2)')}<p>Jika perbedaan spesifikasi utama terkonfirmasi, kendaraan wajib menjalani uji tipe baru.</p></div>` : ''}
      ${more('Sumber dan batas penilaian', sourceList() + 'Hasil ini berasal dari data publik, bukan persetujuan resmi. Periksa aturan terbaru sebelum mengajukan dokumen.')}</section>
    ${differences(p)}<section class="panel next"><h2>Yang perlu diperiksa</h2><p>${p.missing} spesifikasi utama belum dapat dibandingkan.</p>${cta(href(p, 'data'), 'Lihat kebutuhan data', 'primary')}</section>`;
}

function clauses(p, filter, selected) {
  const keys = ['all', ...statusOrder.filter((k) => p.tally[k])];
  const current = keys.find((k) => k.toLowerCase() === filter) ?? 'all';
  const items = current === 'all' ? p.criteria : p.primary.filter((c) => c.status === current);
  const item = selected ? items.find((c) => p.criteria.indexOf(c) + 1 === Number(selected)) : null;
  const chosen = item ?? (items.includes(p.focus) ? p.focus : items[0]);
  const filters = keys
    .map(
      (k) =>
        `<option value="${k.toLowerCase()}" ${current === k ? 'selected' : ''}>${k === 'all' ? `Semua spesifikasi (${p.criteria.length})` : `${statuses[k][0]} (${p.tally[k] ?? 0})`}</option>`,
    )
    .join('');
  const list = ['main', 'support']
    .map((group) => {
      const rows = items.filter((c) => c.class === group);
      if (group === 'main') {
        rows.sort((a, b) => statusOrder.indexOf(a.status) - statusOrder.indexOf(b.status));
      }
      if (!rows.length) return '';
      return `<h3>${group === 'main' ? 'Spesifikasi utama' : 'Spesifikasi lain'}</h3>${rows.map((c) => `<a href="${home(p)}/pasal/${current.toLowerCase()}/${p.criteria.indexOf(c) + 1}" ${c === chosen ? 'class="selected" aria-current="true"' : ''}>${c.title}${pill(c.status)}</a>`).join('')}`;
    })
    .join('');
  return shell(
    p,
    'Dasar aturan',
    summaryStats(p),
    `<button class="context" data-popup="choose">${p.title}${icon('chevron')}</button>
    <div class="layout clause-grid"><aside class="panel"><label for="filter">Pilih spesifikasi</label><select id="filter">${filters}</select><div class="criteria">${list}</div></aside>
    <div class="column" id="detail">${chosen ? criterion(p, chosen) : '<section class="panel">Belum ada hasil. Pilih semua spesifikasi untuk melihat data lain.</section>'}</div></div>`,
    true,
  );
}

function additional(p) {
  if (!p.tests.length)
    return `<section class="panel"><h2>Uji kendaraan listrik</h2><p>Tidak berlaku. Varian pembanding tidak memakai penggerak listrik.</p></section>`;
  const tests = p.tests.map(
    (t) =>
      `<div class="test"><span>${esc(t.name)}<small>${esc(t.clause)}</small></span>${pill(t.status)}</div>`,
  );
  return `<section class="panel battery"><h2>Dua uji yang bergantung pada tegangan baterai</h2><div class="battery-body">${photo('baterai')}<div>
    ${tests.filter((_, i) => p.tests[i].data_needed === 'battery_voltage_class').join('')}${more('Kapan kedua uji ini diperlukan?', `<p>${voltage}</p>${voltageLink}`)}</div></div></section>
    <section class="panel">${titleRow('Uji tambahan lainnya', pill(p.extra))}${tests.filter((_, i) => p.tests[i].data_needed !== 'battery_voltage_class').join('')}${external(law + 'bn653-2020.pdf', 'PM 44 Tahun 2020')}</section>`;
}

function requests(p) {
  const list = [...p.evidence]
    .map(([key, citations]) => more(names[key], [...citations].map((c) => `<p>${esc(c)}</p>`).join('')))
    .join('');
  const tyre = p.criteria.find((c) => c.id === '52.7.i.5' && c.status === 'UNKNOWN');
  return `<section class="panel requests"><h2>Data yang perlu dilengkapi</h2><p>${p.evidence.size} permintaan untuk aturan Indonesia. Buka setiap baris untuk melihat pasalnya.</p>${list}
    ${tyre ? `<h3>Pemeriksaan terpisah</h3><p>Diameter ban sudah tersedia. Periksa juga indeks beban ban sesuai ${esc(tyre.clause)}.</p>` : ''}</section>`;
}

function formTable(cells) {
  return `<table><thead><tr><th>Kolom formulir</th><th>Isi draf</th><th>Sumber</th></tr></thead><tbody>${cells.map((c) => `<tr><th scope="row">${esc(c.label)}${c.variant ? ` (${c.variant})` : ''}</th><td>${esc(c.text ?? 'Belum diisi')}</td><td>${pill(c.status)}</td></tr>`).join('')}</tbody></table>`;
}
function draftPanel() {
  const charts = Object.entries(draft.forms)
    .map(
      ([id, f]) =>
        `<div><div class="line">${id === 'PM44-L1' ? 'Formulir baterai' : 'Formulir kendaraan'}<b>${f.filled} dari ${f.needed} terisi</b></div><progress value="${f.filled}" max="${f.needed}" aria-label="Kolom terisi"></progress></div>`,
    )
    .join('');
  const preview = [
    'id.4',
    'eng.8',
    'id.3',
    'trans.2',
    'id.1',
    'steer.2',
    'bat.1.9',
    'bat.1.4.1',
    'bat.1.2.3',
  ].flatMap((id) => draft.cells.filter((c) => c.id === id));
  return `<section class="panel form">${titleRow('Isi formulir', badge('Belum siap diajukan', 'amber'))}
    <div class="coverage"><div class="chart">${ring(draft.total, draft.tally, draftOrder, `<strong>${percent(draft.filled, draft.total)}</strong>terisi`)}<div>${charts}</div></div>${draftLegend()}</div>
    ${formTable(preview)}<div class="actions"><button class="button" data-popup="form">Lihat semua kolom</button><a class="button primary" href="draf-veloz.docx" download>Unduh draf Word</a></div></section>`;
}
function dataPage(p) {
  const hasDraft = p === veloz;
  const title = hasDraft ? 'Draf formulir Veloz Hybrid' : 'Kebutuhan data';
  const stats = hasDraft
    ? stat(`${draft.filled} dari ${draft.total}`, 'Kolom terisi') +
      stat(draft.tally.missing, 'Kolom kosong', 'amber')
    : summaryStats(p);
  return shell(
    p,
    title,
    stats,
    `<button class="context" data-popup="choose">${p.title}${icon('chevron')}</button>
    <p class="notice">${p.changed ? `${p.changed} spesifikasi utama berbeda.` : 'Belum terlihat perbedaan utama. Ini bukan persetujuan tipe yang sama.'} Masih ada ${p.missing} spesifikasi utama yang belum bisa dibandingkan.</p>
    <div class="layout data-grid"><div class="column">${additional(p)}${differences(p)}${!hasDraft ? draftCard() : requests(p)}</div><div class="column">${hasDraft ? draftPanel() : requests(p)}</div></div>`,
    true,
  );
}

function showPopup(key) {
  let title, body;
  if (key === 'choose') {
    title = 'Pilih perbandingan';
    body = [false, true]
      .map(
        (example) =>
          `<h3>${example ? 'Contoh simulasi' : 'Data publik'}</h3>${plans
            .filter((p) => p.example === example)
            .map((p) => pairLink(p))
            .join('')}`,
      )
      .join('');
  } else if (key === 'form') {
    title = 'Semua kolom draf';
    body = `<label for="fields">Tampilkan</label><select id="fields"><option value="all">Semua (${draft.total})</option>${draftOrder.map((k) => `<option value="${k}">${statuses[k][0]} (${draft.tally[k]})</option>`).join('')}</select><div id="rows">${formTable(draft.cells)}</div>`;
  } else if (key === 'info') {
    title = 'Tentang hasil ini';
    body = `<h3>Kapan perlu uji tipe baru?</h3><p>Perbedaan spesifikasi utama bisa mewajibkan uji tipe baru. Periksa data pabrikan dan aturan terbaru.</p>
      <h3>Batas tegangan baterai</h3><p>${voltage}</p>${voltageLink}
      <h3>Bukan persetujuan resmi</h3><p>Prototipe ini menggunakan data publik. Simulasi aturan PBB terpisah dari penilaian Indonesia. Gambar kendaraan hanya ilustrasi, bukan gambar teknik Toyota.</p>
      ${sourceList()}${external(repo + '/blob/main/sources/INDEX.md', 'Daftar sumber dan versi aturan')}`;
  } else {
    const rule = active.simulation.find((r) => r.id === key);
    title = regulations[rule.id];
    const items = rule.items ?? [];
    const rows = items.map((item) => {
      const fields = [...new Set(item.fields.map((f) => names[f.field]))].join(', ');
      return `<div class="test">${fields}${pill(item.status)}</div>`;
    });
    body = `${pill(rule.status)}<p>Simulasi aturan PBB ${rule.id}. Hasil ini bukan syarat pengajuan di Indonesia.</p>
      ${rows.length ? `<h3>Spesifikasi yang diperiksa</h3>${rows.join('')}` : '<p>Mobil pembanding tidak memakai penggerak listrik.</p>'}
      <h3>Dokumen rujukan</h3><p>${esc(rule.doc)}</p>${external(repo + '/blob/main/sources/INDEX.md', 'Buka daftar sumber')}`;
  }
  dialog.classList.toggle('wide', key === 'form');
  dialog.innerHTML = `<div class="section-title"><h2 id="dialog-title">${title}</h2><button class="close" aria-label="Tutup" autofocus>${icon('close')}</button></div><div class="dialog-body">${body}</div>`;
  dialog.showModal();
}

function render() {
  const [slug, page, filter, selected] = location.hash.slice(1).split('/');
  active = plans.find((p) => p.slug === slug) ?? plans[2];
  route = Object.hasOwn(routes, page) ? page : 'ringkasan';
  document.title = `${routes[route]} | ${active.title} | HomoloGuard`;
  nav.innerHTML = `<a class="logo" href="${home(active)}" aria-label="HomoloGuard">HG</a>${Object.entries(
    routes,
  )
    .map(
      ([key, label]) =>
        `<a href="${href(active, key)}" ${key === route ? 'aria-current="page"' : ''}>${icon(key)}${label}</a>`,
    )
    .join('')}`;
  main.innerHTML =
    route === 'pasal'
      ? clauses(active, filter, selected)
      : route === 'data'
        ? dataPage(active)
        : overview(active);
  main.focus({ preventScroll: true });
  window.scrollTo(0, 0);
  const current = main.querySelector('.criteria .selected');
  if (current) {
    const list = current.closest('.criteria');
    if (current.offsetTop + current.offsetHeight > list.clientHeight) list.scrollTop = current.offsetTop - 12;
    if (selected && matchMedia('(max-width: 760px)').matches)
      document.getElementById('detail').scrollIntoView();
    else if (selected) current.focus({ preventScroll: true });
  }
}

document.addEventListener('click', (event) => {
  const control = event.target.closest('a,button');
  if (!control) {
    if (event.target === dialog) dialog.close();
    return;
  }
  if (control.matches('.skip')) {
    event.preventDefault();
    main.focus();
  } else if (control.dataset.popup) showPopup(control.dataset.popup);
  else if (control.matches('.close, dialog a.pair')) dialog.close();
  else if (control.dataset.target) {
    const simulation = control.dataset.target === 'simulasi';
    for (const b of document.querySelectorAll('.switch button'))
      b.setAttribute('aria-pressed', String(b === control));
    const section = document.getElementById(control.dataset.target);
    if (simulation) section.focus({ preventScroll: true });
    if (simulation) section.scrollIntoView({ block: 'center' });
    else window.scrollTo(0, 0);
  }
});

document.addEventListener('change', ({ target }) => {
  if (target.id === 'filter') location.hash = `${home(active)}/pasal/${target.value}`;
  if (target.id === 'fields') {
    const rows = draft.cells.filter((c) => target.value === 'all' || c.status === target.value);
    document.getElementById('rows').innerHTML = formTable(rows);
  }
});

async function start() {
  let data;
  try {
    const response = await fetch('review.json');
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    data = await response.json();
  } catch (error) {
    console.error(error);
    main.innerHTML =
      '<section class="panel loading" role="alert"><h1>Data tidak dapat dimuat</h1><p>Periksa koneksi internet lalu coba lagi.</p><button class="button primary">Coba lagi</button></section>';
    main.querySelector('button').onclick = () => location.reload();
    return;
  }
  plans = data.plans.map(prepare);
  draft = draftData(data);
  veloz = plans.find((p) => p.slug === 'veloz-hybrid');
  window.addEventListener('hashchange', () => {
    dialog.close();
    render();
  });
  render();
}
start();
