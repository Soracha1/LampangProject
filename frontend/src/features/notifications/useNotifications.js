import { useCallback, useEffect, useRef, useState } from 'react';
import { communityRequest } from '@/features/community/communityApi';

const POLL_MS = 20000;   // เช็กการแจ้งเตือนใหม่ทุก 20 วินาที (และทุกครั้งที่กลับมาที่แท็บ)

/** หน้าที่ควรไปเมื่อกดการแจ้งเตือน */
export const targetOf = n => (n.type === 'new_report' ? '/admin' : '/community');
/** ชนิดของ toast ตามประเภทการแจ้งเตือน */
export const toneOf = n => (n.type === 'report_approved' ? 'success' : n.type === 'new_report' ? 'info' : 'error');

/**
 * ดึงการแจ้งเตือนของผู้ใช้ที่ล็อกอินอยู่ + เด้ง popup เมื่อมีรายการใหม่
 * - เข้าสู่ระบบ/เปิดเว็บครั้งแรก: สรุปว่ามีข้อความใหม่กี่รายการ
 * - ระหว่างใช้งาน: เด้งทีละรายการเมื่อมีการแจ้งเตือนใหม่เข้ามา
 * - ส่ง event "lp:notifications" ให้หน้าชุมชน/แอดมินโหลดรายการใหม่
 */
export default function useNotifications(user, toast, onNavigate) {
  const [items, setItems] = useState([]);
  const [open, setOpen] = useState(false);
  const known = useRef(null);            // id ที่เคยเห็นแล้ว (null = ยังไม่เคยโหลด)
  const userId = user?.id;

  const openItem = useCallback(n => {
    setOpen(false);
    if (!n.read) {
      setItems(list => list.map(x => (x.id === n.id ? { ...x, read: true } : x)));
      communityRequest('/notifications/read', 'POST', { ids: [n.id] }).catch(() => {});
    }
    onNavigate(targetOf(n));
  }, [onNavigate]);

  const load = useCallback(async () => {
    let data;
    try { data = await communityRequest('/notifications'); } catch { return; }
    const list = data.notifications || [];
    const unread = list.filter(n => !n.read);
    if (known.current === null) {                        // โหลดครั้งแรกหลังล็อกอิน
      if (unread.length === 1) {
        const n = unread[0];
        toast(n.message, toneOf(n), { title: `มีข้อความใหม่ 1 ข้อความ · ${n.title}`, duration: 8000, action: { label: 'ดูรายละเอียด', onClick: () => openItem(n) } });
      } else if (unread.length > 1) {
        toast(`ล่าสุด: ${unread[0].title}`, 'info', { title: `มีข้อความใหม่ ${unread.length} ข้อความ`, duration: 8000, action: { label: 'เปิดการแจ้งเตือน', onClick: () => setOpen(true) } });
      }
    } else {
      const fresh = unread.filter(n => !known.current.has(n.id));
      fresh.slice(0, 3).reverse().forEach(n => toast(n.message, toneOf(n), { title: n.title, duration: 8000, action: { label: 'ดูรายละเอียด', onClick: () => openItem(n) } }));
      if (fresh.length) window.dispatchEvent(new CustomEvent('lp:notifications', { detail: fresh }));
    }
    known.current = new Set(list.map(n => n.id));
    setItems(list);
  }, [toast, openItem]);

  useEffect(() => {
    known.current = null;
    setItems([]); setOpen(false);
    if (!userId) return undefined;
    load();
    const timer = window.setInterval(() => { if (!document.hidden) load(); }, POLL_MS);
    const onVisible = () => { if (!document.hidden) load(); };
    document.addEventListener('visibilitychange', onVisible);
    return () => { window.clearInterval(timer); document.removeEventListener('visibilitychange', onVisible); };
  }, [userId, load]);

  const markAllRead = useCallback(() => {
    setItems(list => list.map(n => ({ ...n, read: true })));
    communityRequest('/notifications/read', 'POST', {}).catch(() => {});
  }, []);
  const remove = useCallback(id => {
    setItems(list => list.filter(n => n.id !== id));
    communityRequest(`/notifications/${id}`, 'DELETE').catch(() => {});
  }, []);
  const clearAll = useCallback(async () => {
    await communityRequest('/notifications', 'DELETE');
    setItems([]);
  }, []);

  return { items, unread: items.filter(n => !n.read).length, open, setOpen, openItem, markAllRead, remove, clearAll, reload: load };
}
