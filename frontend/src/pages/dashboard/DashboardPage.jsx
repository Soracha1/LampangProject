import { useEffect, useMemo, useState } from 'react';
import PageIntro from '@/components/layout/PageIntro';
import EmptyState from '@/components/ui/EmptyState';
import { ChartColumn, Database, Info, Layers, RefreshCw, Sprout, Target, TriangleAlert, TreePine } from 'lucide-react';
import { BarList, Heatmap, Histogram, Kpi, fmt } from '@/pages/dashboard/charts';
import { SkeletonCards } from '@/components/ui/Skeleton';
import { IMAGES } from '@/data/images';
import { loadDashboard } from '@/services/modelService';

const VAR_INFO = {
  pH_top_mid: { name: 'pH ดินชั้นบน', x: 'ค่า pH (ต่ำ = ดินเปรี้ยว · 7 = กลาง · สูง = ดินด่าง)', what: 'ความเป็นกรด–ด่างของดิน พืชส่วนใหญ่ชอบ pH ราว 5.5–7' },
  slope_mid: { name: 'ความลาดชัน', x: 'ความลาดชันของพื้นที่ (%) · ยิ่งมากยิ่งชัน', what: 'พื้นที่ชันปลูกยากและดินพังง่าย' },
  depth_mid: { name: 'ความลึกของดิน', x: 'ความลึกดินก่อนถึงชั้นหินหรือชั้นแข็ง (ซม.)', what: 'ดินลึกรากพืชหยั่งได้ดี ดินตื้นปลูกพืชรากลึกไม่ได้' },
  Gravel_mid: { name: 'กรวด/ก้อนหินในดิน', x: 'สัดส่วนกรวดหรือก้อนหินในดิน (%)', what: 'มีกรวดมากดินเก็บน้ำและธาตุอาหารได้น้อย' },
  drainage_ord: { name: 'การระบายน้ำของดิน', x: 'ระดับการระบายน้ำ', what: 'ดินระบายน้ำไม่ดีน้ำขัง เหมาะกับข้าว แต่ไม่เหมาะกับพืชที่รากกลัวน้ำขัง' },
  fertility_ord: { name: 'ความอุดมสมบูรณ์ของดิน', x: 'ระดับความอุดมสมบูรณ์', what: 'ปริมาณธาตุอาหารที่ดินเก็บไว้ให้พืช' },
  tex_top_ord: { name: 'เนื้อดินชั้นบน', x: 'ชนิดเนื้อดิน (จากทรายมากไปเหนียวมาก)', what: 'เนื้อดินมีผลต่อการอุ้มน้ำและการระบายน้ำ' },
};

const NAV = [
  ['overview', 'ภาพรวม'],
  ['crops', 'พืชที่เหมาะ'],
  ['soil', 'ข้อมูลดิน'],
  ['trust', 'ความน่าเชื่อถือ'],
  ['sources', 'ที่มาของข้อมูล'],
];

function SectionHead({ title, desc }) {
  return <div className="dash-head"><h2>{title}</h2>{desc && <p>{desc}</p>}</div>;
}

function Overview({ eda, fin }) {
  const o = eda.overview;
  return (
    <div className="dashboard-kpis four">
      <Kpi icon={TreePine} tone="soil" label="พื้นที่ที่วิเคราะห์" value={`${(o.areaRai / 1e6).toFixed(2)} ล้านไร่`} hint={`${o.tambons} ตำบล · ${o.amphoes} อำเภอ`} />
      <Kpi icon={Layers} tone="water" label="แปลงดินในข้อมูล" value={fmt(o.rows)} hint={`${o.crops} พืชที่ประเมิน`} />
      <Kpi icon={Sprout} label="พืชที่เหมาะที่สุดมากสุด" value={fin.kpi.topCrop} hint={`${fin.kpi.topCropPct}% ของพื้นที่`} />
      <Kpi icon={TriangleAlert} tone="warn" label="ไม่เหมาะกับพืชใดเลย" value={`${fin.kpi.noCropPct}%`} hint="คะแนนสูงสุด < 0.4" />
    </div>
  );
}

function Crops({ fin }) {
  const [amphoe, setAmphoe] = useState('ทั้งหมด');
  const [crop, setCrop] = useState(fin.crops[0].name);
  const ci = fin.crops.findIndex((c) => c.name === crop);
  const judge = fin.crops[ci]?.judgeable;
  const ranking = useMemo(() => {
    const rows = fin.tambons.filter((t) => amphoe === 'ทั้งหมด' || t.amphoe === amphoe)
      .map((t) => ({ label: `${t.tambon} (${t.amphoe})`, v: Math.round(t.scores[ci] * 100) }));
    rows.sort((a, b) => b.v - a.v);
    return rows.slice(0, 10);
  }, [fin, amphoe, ci]);
  return (
    <>
      <div className="dash-grid">
        <section className="panel chart-panel" data-reveal>
          <div className="chart-heading"><h3>พืชที่เหมาะที่สุด แยกตามสัดส่วนพื้นที่</h3></div>
          <BarList rows={fin.bestCropArea} valueKey="pct" labelKey="crop" muted={(r) => r.id === 'none'} />
          <p className="chart-note">นับพื้นที่ที่พืชนั้น "ชนะ" พืชอื่นและได้คะแนน ≥ 0.4 · 0% = ไม่เคยเป็นพืชที่ดีที่สุดในพื้นที่ใด ไม่ได้แปลว่าปลูกไม่ได้</p>
        </section>
        <section className="panel chart-panel" data-reveal>
          <div className="chart-heading"><h3>พื้นที่ที่ “เหมาะ” (คะแนน ≥ 0.6)</h3></div>
          <BarList rows={fin.suitableShare} valueKey="pct" labelKey="crop" muted={(r) => !r.judgeable} display={(r) => (r.judgeable ? null : 'ตัดสินไม่ได้')} />
          <p className="chart-note">พืชสีจาง (ลำไย อ้อย กาแฟ) ตามกฎที่ใช้ ไม่มีแปลงใดผ่านเกณฑ์ จึง "ตัดสินไม่ได้" ไม่ได้แปลว่าลำปางปลูกไม่ได้</p>
        </section>
      </div>

      <section className="panel chart-panel" data-reveal>
        <div className="chart-heading"><h3>คะแนนเฉลี่ยรายอำเภอ แยกตามพืช</h3><span className="chart-sub">ยิ่งเขียวเข้มยิ่งเหมาะ (0–1)</span></div>
        <Heatmap rows={fin.heat.amphoes} cols={fin.heat.crops} matrix={fin.heat.matrix} />
        <p className="chart-note">คะแนนเฉลี่ยถ่วงน้ำหนักด้วยพื้นที่</p>
      </section>

      <section className="panel chart-panel" data-reveal>
        <div className="chart-heading"><h3>10 ตำบลที่เหมาะที่สุด</h3><span className="chart-sub">เลือกพืชและอำเภอที่สนใจ</span></div>
        <div className="dash-filters">
          <label className="field"><span>พืช</span>
            <select value={crop} onChange={(e) => setCrop(e.target.value)}>{fin.crops.map((c) => <option key={c.id}>{c.name}</option>)}</select></label>
          <label className="field"><span>อำเภอ</span>
            <select value={amphoe} onChange={(e) => setAmphoe(e.target.value)}><option>ทั้งหมด</option>{fin.heat.amphoes.map((a) => <option key={a}>{a}</option>)}</select></label>
        </div>
        {!judge && <p className="chart-note">พืชนี้ไม่มีพื้นที่ผ่านเกณฑ์ในกฎเดิม คะแนนจึงต่ำทั้งจังหวัด ใช้เทียบกันเองได้เท่านั้น</p>}
        <BarList key={`${crop}-${amphoe}`} rows={ranking} valueKey="v" labelKey="label" suffix="" max={100} />
        <p className="chart-note">คะแนนเฉลี่ยถ่วงพื้นที่ของตำบล (0–100)</p>
      </section>
    </>
  );
}

function Soil({ eda }) {
  const [dist, setDist] = useState(eda.distributions[0].key);
  const d = eda.distributions.find((x) => x.key === dist);
  const info = VAR_INFO[dist];
  const tb = d.bins.reduce((a, b) => (b.count > a.count ? b : a), d.bins[0]);
  const top = `พบมากที่สุดที่ "${tb.label}" (${Math.round(tb.count / d.bins.reduce((s, b) => s + b.count, 0) * 100)}% ของแปลง)`;
  return (
    <>
      <section className="panel chart-panel" data-reveal>
        <div className="chart-heading"><h3>การกระจายของข้อมูลดิน</h3><span className="chart-sub">เลือกหัวข้อเพื่อดูกราฟ</span></div>
        <div className="filter-pills">
          {eda.distributions.map((x) => (
            <button key={x.key} className={`filter-pill${dist === x.key ? ' selected' : ''}`} onClick={() => setDist(x.key)}>{x.label}</button>
          ))}
        </div>
        <p className="hist-intro"><Info aria-hidden="true" /><span><b>{info.name}</b> — {info.what}</span></p>
        <Histogram key={dist} bins={d.bins} xTitle={info.x} />
        <p className="chart-note">อ่านกราฟ: แท่งยิ่งสูง = มีแปลงดินที่ค่านั้นมาก · ตัวเลขบนแท่งคือจำนวนแปลง และ % ของแปลงทั้งหมด · {top}</p>
      </section>
      <section className="panel chart-panel" data-reveal>
        <div className="chart-heading"><h3>ความสัมพันธ์ระหว่างข้อมูลดินแต่ละด้าน</h3></div>
        <Heatmap rows={eda.correlation.labels} cols={eda.correlation.labels} matrix={eda.correlation.matrix} diverging />
        <p className="chart-note">เขียว = เปลี่ยนไปทางเดียวกัน · แดง = สวนทางกัน</p>
      </section>
    </>
  );
}

function Trust({ fin }) {
  const m = fin.model;
  return (
    <>
      <div className="alert alert--warn caveat" role="note"><TriangleAlert aria-hidden="true" /><span>{fin.caveat}</span></div>
      <div className="dashboard-kpis two">
        <Kpi icon={ChartColumn} tone="water" label="ความคลาดเคลื่อนของโมเดล (MAE)" value={m.mae} hint={`ถ้าเดาแบบไม่ใช้โมเดล = ${m.baselineMae}`} />
        <Kpi icon={Target} tone="sun" label="เลือก 3 พืชที่เหมาะได้ตรงกฎ" value={`${Math.round(m.top3 * 100)}%`} hint="วัดเทียบกับกฎ ไม่ใช่ผลผลิตจริง" />
      </div>
    </>
  );
}

function Sources({ sources }) {
  return (
    <ul className="src-list">
      {sources.map((s) => (
        <li key={s.name}><Database aria-hidden="true" /><div><b>{s.name}</b><span>{s.detail}</span></div></li>
      ))}
    </ul>
  );
}

export default function DashboardPage() {
  const [data, setData] = useState(null);
  const [err, setErr] = useState('');
  const [attempt, setAttempt] = useState(0);
  useEffect(() => { setErr(''); loadDashboard().then(setData).catch((e) => setErr(e.message)); }, [attempt]);
  const go = (id) => document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  return (
    <>
      <PageIntro eyebrow="Dashboard" title="ภาพรวมพืชที่เหมาะกับลำปาง" image={IMAGES.aerial}
        description="สรุปข้อมูลดินและฝนทั้งจังหวัด พร้อมผลประเมินความเหมาะสมของพืช 10 ชนิด คำนวณจากข้อมูลจริงของลำปาง" />
      <div className="wrap dashboard-wrap">
        <nav className="dash-nav" aria-label="ไปยังหัวข้อ">
          {NAV.map(([id, label]) => <button key={id} type="button" className="dash-nav-btn" onClick={() => go(id)}>{label}</button>)}
        </nav>
        {err && <div className="panel"><EmptyState tone="error" icon={TriangleAlert} title="โหลดข้อมูลไม่สำเร็จ" description={`${err} (ตรวจว่ารัน backend อยู่)`} action={<button type="button" className="btn btn-o btn-sm" onClick={() => setAttempt((n) => n + 1)}><RefreshCw aria-hidden="true" />ลองอีกครั้ง</button>} /></div>}
        {!data && !err && <div role="status" aria-label="กำลังโหลดข้อมูล"><div className="dashboard-kpis four">{[0, 1, 2, 3].map((i) => <div className="kpi" key={i}><span className="skeleton" style={{ height: 14, width: '60%' }} /><span className="skeleton" style={{ height: 30, width: '45%', marginTop: 8 }} /></div>)}</div><SkeletonCards count={2} h={220} /></div>}
        {data && <>
          <section id="overview" className="dash-section"><Overview eda={data.eda} fin={data.final} /></section>
          <section id="crops" className="dash-section"><SectionHead title="พืชที่เหมาะกับลำปาง" desc="ดูว่าพืชชนิดไหนเหมาะกับพื้นที่ส่วนใหญ่ และอำเภอ/ตำบลไหนเหมาะกับพืชที่สนใจ" /><Crops fin={data.final} /></section>
          <section id="soil" className="dash-section"><SectionHead title="ข้อมูลดินของลำปาง" desc="ลักษณะดินในแปลงทั้งหมดที่ใช้ประเมิน" /><Soil eda={data.eda} /></section>
          <section id="trust" className="dash-section"><SectionHead title="ผลนี้เชื่อถือได้แค่ไหน" /><Trust fin={data.final} /></section>
          <section id="sources" className="dash-section"><SectionHead title="ที่มาของข้อมูล" /><Sources sources={data.eda.sources} /></section>
        </>}
      </div>
    </>
  );
}