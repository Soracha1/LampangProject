import { useEffect, useRef, useState } from 'react';
import { Bell, BellOff, CheckCheck, CircleCheck, CircleX, Inbox, Trash2, X } from 'lucide-react';
import ConfirmDialog from '@/components/ui/ConfirmDialog';

const ICON = { new_report: Inbox, report_approved: CircleCheck, report_rejected: CircleX, report_deleted: Trash2 };

function timeAgo(iso) {
  const sec = Math.max(0, (Date.now() - new Date(iso).getTime()) / 1000);
  if (sec < 60) return 'เมื่อสักครู่';
  if (sec < 3600) return `${Math.floor(sec / 60)} นาทีที่แล้ว`;
  if (sec < 86400) return `${Math.floor(sec / 3600)} ชั่วโมงที่แล้ว`;
  if (sec < 86400 * 7) return `${Math.floor(sec / 86400)} วันที่แล้ว`;
  try { return new Date(iso).toLocaleDateString('th-TH', { dateStyle: 'medium' }); } catch { return ''; }
}

/** กระดิ่งแจ้งเตือนบนแถบเมนู: จำนวนที่ยังไม่อ่าน + รายการ (อ่าน / ลบ / ล้างทั้งหมด) */
export default function NotificationBell({ notif }) {
  const { items, unread, open, setOpen, openItem, markAllRead, remove, clearAll } = notif;
  const [askClear, setAskClear] = useState(false);
  const [clearing, setClearing] = useState(false);
  const ref = useRef(null);
  useEffect(() => {
    if (!open) return undefined;
    const onDown = e => { if (!ref.current?.contains(e.target) && !e.target.closest?.('.confirm-backdrop')) setOpen(false); };
    const onKey = e => { if (e.key === 'Escape') setOpen(false); };
    document.addEventListener('pointerdown', onDown);
    window.addEventListener('keydown', onKey);
    return () => { document.removeEventListener('pointerdown', onDown); window.removeEventListener('keydown', onKey); };
  }, [open, setOpen]);
  async function confirmClear() {
    setClearing(true);
    try { await clearAll(); } finally { setClearing(false); setAskClear(false); }
  }
  return <div className={`notif-menu ${open ? 'is-open' : ''}`} ref={ref}>
    <button type="button" className="icon-btn notif-trigger" onClick={() => setOpen(v => !v)} aria-haspopup="dialog" aria-expanded={open}
      aria-label={unread ? `การแจ้งเตือน ยังไม่อ่าน ${unread} รายการ` : 'การแจ้งเตือน'}>
      <Bell aria-hidden="true" />
      {unread > 0 && <span className="notif-badge" aria-hidden="true">{unread > 99 ? '99+' : unread}</span>}
    </button>
    <div className="notif-panel" role="dialog" aria-label="การแจ้งเตือน">
      <div className="notif-head">
        <strong>การแจ้งเตือน{unread > 0 && <span className="count-pill">{unread} ใหม่</span>}</strong>
        <div className="notif-head-actions">
          <button type="button" onClick={markAllRead} disabled={!unread}><CheckCheck aria-hidden="true" />อ่านทั้งหมด</button>
          <button type="button" className="danger" onClick={() => setAskClear(true)} disabled={!items.length}><Trash2 aria-hidden="true" />ล้าง</button>
        </div>
      </div>
      {items.length ? <ul className="notif-list">
        {items.map(n => { const Icon = ICON[n.type] || Bell; return <li key={n.id} className={`notif-item notif-item--${n.type} ${n.read ? '' : 'is-unread'}`}>
          <button type="button" className="notif-open" onClick={() => openItem(n)}>
            <span className="notif-icon" aria-hidden="true"><Icon /></span>
            <span className="notif-text"><strong>{n.title}</strong><span>{n.message}</span><small>{timeAgo(n.createdAt)}</small></span>
          </button>
          <button type="button" className="icon-btn icon-btn--sm notif-del" onClick={() => remove(n.id)} aria-label={`ลบการแจ้งเตือน ${n.title}`}><X /></button>
        </li>; })}
      </ul> : <div className="notif-empty"><BellOff aria-hidden="true" /><p>ยังไม่มีการแจ้งเตือน</p></div>}
    </div>
    <ConfirmDialog open={askClear} icon={Trash2} tone="danger" title="ล้างการแจ้งเตือนทั้งหมด?" message="การแจ้งเตือนทั้งหมดจะถูกลบและกู้คืนไม่ได้ (รายงานไม่ถูกลบ)" confirmText="ล้างทั้งหมด" busy={clearing} onConfirm={confirmClear} onCancel={() => !clearing && setAskClear(false)} />
  </div>;
}
