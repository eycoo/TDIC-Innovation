// Display names are separate from the planner identifiers and the public URL slugs.
const vehicles = {
  avanza_15G_CVT: 'Avanza 1.5 G CVT',
  avanza_15G_MT: 'Avanza 1.5 G M/T',
  avanza_13E_CVT: 'Avanza 1.3 E CVT',
  veloz_hev_V: 'Veloz Hybrid V',
  veloz_hev_Q_modellista: 'Veloz Hybrid Q Modellista',
  HYP_avanza_hybrid_concept: 'Avanza versi hybrid',
  HYP_veloz_hev_V_LHD: 'Veloz Hybrid setir kiri',
};

const pairs = [
  ['veloz-v', 'Veloz Hybrid V (varian yang sama)', 'Varian yang sama'],
  ['avanza-veloz', 'Avanza 1.5 G CVT dan Veloz Hybrid V', 'Penggerak berbeda'],
  ['avanza-transmisi', 'Avanza 1.5 G CVT dan 1.5 G M/T', 'Transmisi berbeda'],
  ['avanza-mesin', 'Avanza 1.5 G CVT dan 1.3 E CVT', 'Kapasitas mesin berbeda'],
  ['veloz-hybrid', 'Veloz Hybrid V dan Q Modellista', 'Ukuran mobil berbeda'],
  ['simulasi-hybrid', 'Simulasi Avanza versi hybrid', 'Penggerak berbeda'],
  ['simulasi-setir', 'Simulasi Veloz Hybrid dengan setir kiri', 'Posisi setir berbeda'],
];

export const statuses = {
  DIFF: ['Berbeda', 'red'],
  UNKNOWN: ['Belum ada data', 'amber'],
  SAME: ['Sama', 'green'],
  NA: ['Tidak berlaku', 'gray'],
  SUPPORT_DIFF: ['Perlu ditinjau', 'blue'],
  NOT_APPLICABLE: ['Tidak berlaku', 'gray'],
  NEW_TESTS: ['Uji baru', 'red'],
  NEW_APPROVAL: ['Persetujuan baru', 'wine'],
  EXPERT_REVIEW: ['Perlu ditinjau', 'blue'],
  TYPE_CHANGE: ['Tipe berubah', 'red'],
  REQUIRED: ['Wajib', 'red'],
  CHECK: ['Periksa', 'blue'],
  CONDITIONAL: ['Bersyarat', 'amber'],
  V: ['Data publik', 'green'],
  H: ['Dihitung', 'blue'],
  I: ['Perlu dicek', 'amber'],
  missing: ['Kosong', 'gray'],
};
export const regulations = {
  R100: 'Penggerak listrik',
  R94: 'Benturan',
  R51: 'Suara',
  R83: 'Emisi',
  R101: 'Konsumsi energi',
  R10: 'Elektromagnetik',
  R13H: 'Rem',
};
export const names = {
  frame_type: 'Jenis rangka',
  engine_model: 'Model mesin',
  engine_construction: 'Konstruksi mesin',
  powertrain: 'Sistem penggerak',
  displacement_cc: 'Kapasitas mesin',
  motor_power_ps: 'Daya motor listrik',
  engine_power_ps: 'Daya maksimum mesin',
  engine_power_rpm: 'Putaran mesin',
  engine_torque_nm: 'Torsi mesin',
  engine_position: 'Letak mesin',
  battery_capacity_kwh: 'Kapasitas baterai',
  transmission_operation: 'Jenis transmisi',
  power_transfer: 'Penyaluran tenaga',
  suspension_front: 'Suspensi depan',
  suspension_rear: 'Suspensi belakang',
  brake_type: 'Jenis rem',
  brake_control: 'Pengendalian rem',
  parking_brake_operation: 'Cara kerja rem parkir',
  brake_auxiliary: 'Rem bantu',
  brake_axles: 'Sumbu pengereman',
  wheelbase_mm: 'Jarak sumbu roda',
  tread_front_mm: 'Jarak antarroda depan',
  tread_rear_mm: 'Jarak antarroda belakang',
  curb_mass_kg: 'Berat kosong',
  axle_config: 'Susunan sumbu',
  drive: 'Roda penggerak',
  steering_axles: 'Jumlah sumbu kemudi',
  tyre_diameter_mm: 'Diameter ban',
  axle_capacity_kg: 'Batas beban sumbu',
  rear_wheel_steering: 'Kemudi roda belakang',
  gvw_kg: 'Batas berat kendaraan',
  gear_count: 'Jumlah gigi transmisi',
  stabilizer: 'Batang penstabil',
  headlamp_design: 'Desain lampu depan',
  speedometer_type: 'Pengukur kecepatan',
  wiper_layout: 'Penyeka kaca',
  door_layout: 'Pintu',
  seat_layout: 'Tempat duduk',
  horn: 'Klakson',
  final_drive_ratio: 'Rasio gigi akhir',
  steering_side: 'Posisi setir',
  length_mm: 'Panjang',
  width_mm: 'Lebar',
  height_mm: 'Tinggi',
  ground_clearance_mm: 'Jarak terendah ke tanah',
  battery_voltage_class: 'Tegangan baterai',
  battery_electrolyte: 'Jenis elektrolit baterai',
  body_material: 'Bahan bodi',
  electrical_architecture: 'Sistem kelistrikan',
  engine_compartment: 'Ruang mesin',
  hv_installation: 'Instalasi tegangan tinggi',
  mass_distribution: 'Distribusi berat',
  max_design_speed_kmh: 'Kecepatan maksimum',
  optional_fittings: 'Perlengkapan tambahan',
  reess_location: 'Lokasi baterai',
  silencer: 'Peredam suara',
  tyre_size: 'Ukuran ban',
  system_power_ps: 'Daya gabungan',
  airbag_config: 'Kantong udara',
};
const titles = {
  '52.7.b.4-EV': 'Kapasitas motor listrik',
  '52.7.b.5': 'Jumlah dan susunan silinder',
  '52.7.b.9': 'Kapasitas baterai',
  '52.7.d': 'Suspensi',
  '52.7.g': 'Jarak antarroda',
  '55.3.f-h': 'Penyeka kaca, pintu dan kursi',
};
const displayValues = {
  'ICE (gasoline)': 'Bensin',
  'HEV (gasoline engine + electric motor)': 'Bensin dan motor listrik',
  otomatis: 'Otomatis',
  manual: 'Manual',
  RHD: 'Kanan',
  LHD: 'Kiri',
  absent: 'Tidak terpasang',
  'Fr + Rr': 'Depan dan belakang',
  'driver+passenger': 'Pengemudi dan penumpang',
  FWD: 'Roda depan',
};
const units = { cc: 'cc', rpm: 'rpm', ps: 'PS', nm: 'Nm', mm: 'mm', kg: 'kg', kwh: 'kWh', kmh: 'km/jam' };
const decimal = new Intl.NumberFormat('id-ID', { maximumFractionDigits: 2 });
const percentage = new Intl.NumberFormat('id-ID', { style: 'percent', maximumFractionDigits: 1 });
export const percent = (n, total) => percentage.format(n / total);
export const esc = (s) =>
  String(s)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;');

export function value(field, v) {
  if (v == null) return 'Belum ada data';
  if (typeof v === 'number') {
    const unit = units[field.split('_').at(-1)];
    return decimal.format(v) + (unit ? ` ${unit}` : '');
  }
  if (typeof v === 'object') {
    return (
      `${v.cylinders} silinder segaris` +
      (v.valves ? `, ${v.valves} katup, ${esc(v.camshaft)}, ${esc(v.vvt)}` : '')
    );
  }
  return esc(displayValues[v] ?? v);
}

export function counts(items) {
  const result = {};
  for (const { status } of items) result[status] = (result[status] ?? 0) + 1;
  return result;
}

export function prepare(plan, index) {
  const [slug, title, headline] = pairs[index];
  const labels = plan.vehicles.map((id) => vehicles[id]);
  for (const c of plan.criteria) {
    c.title = titles[c.id] ?? names[c.fields[0].field];
    c.clause = c.clause.replace(' with ', ' dan ');
  }
  const primary = plan.criteria.filter((c) => c.class === 'main');
  const tally = counts(primary);
  const focus = primary.find((c) => c.status === 'DIFF') ?? primary.find((c) => c.status === 'UNKNOWN');
  const evidence = new Map();
  function add(key, source) {
    if (!evidence.has(key)) evidence.set(key, new Set());
    evidence.get(key).add(source);
  }
  for (const item of plan.criteria) {
    if (item.status !== 'UNKNOWN') continue;
    // An unresolved clause can still have both values, e.g. tyre diameter without a load index.
    for (const field of item.fields) {
      if (field.ref == null || field.cand == null) add(field.field, item.clause);
    }
  }
  for (const test of plan.tests) if (test.data_needed) add(test.data_needed, test.clause);
  return {
    ...plan,
    slug,
    title,
    headline,
    labels,
    primary,
    tally,
    focus,
    evidence,
    changed: tally.DIFF ?? 0,
    missing: tally.UNKNOWN ?? 0,
  };
}

const formNames = {
  'id.4': 'Nama kendaraan',
  'eng.8': 'Daya maksimum',
  'trans.2': 'Jenis transmisi',
  'bat.1.9': 'Kategori di lembar baterai',
  'bat.1.4.1': 'Tegangan baterai (V)',
  'bat.1.2.3': 'Kapasitas sel (Ah)',
  'steer.2': 'Posisi kemudi',
  'id.3': 'Jenis kendaraan',
};
export function draftData({ rows, forms }) {
  const cells = [];
  for (const [key, group] of Object.entries(rows)) {
    for (const row of group) {
      row.cells.forEach((cell, i) => {
        if (row.status[i] === 'na') return;
        const variant = row.cells.length > 1 ? ['V', 'Q Modellista'][i] : '';
        const label = formNames[row.id] ?? row.label.replaceAll(': ', ' ');
        cells.push({
          id: row.id,
          label,
          variant,
          section: key === 'PM44-L1' ? 'Baterai' : 'Kendaraan',
          text: cell?.text,
          status: cell?.label ?? 'missing',
        });
      });
    }
  }
  const tally = counts(cells);
  return { cells, tally, forms, total: cells.length, filled: cells.length - tally.missing };
}
