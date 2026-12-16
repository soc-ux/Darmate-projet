import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { ToastService } from '../../../../core/toast.service';
import { AppNotification } from '../../../../models';
import { IconComponent, IconName } from '../../../../shared/components/icon/icon.component';
import { NotificationService } from '../../services/notification.service';
const ICONS: Record<string, IconName> = { MESSAGE: 'message', RENTAL_REQUEST: 'key', RENTAL_RESPONSE: 'key', GROUP_INVITATION: 'users', ROOMMATE_REQUEST: 'users', VISIT: 'calendar', NEW_PROPERTY: 'home', PROPERTY_MODERATION: 'shield', PAYMENT: 'card' };
@Component({ selector: 'app-notification-list', standalone: true, imports: [RouterLink, IconComponent], templateUrl: './notification-list.component.html', styleUrl: './notification-list.component.css' })
export class NotificationListComponent implements OnInit {
  private svc = inject(NotificationService); private router = inject(Router); private toast = inject(ToastService);
  items = signal<AppNotification[]>([]); loading = signal(true); tab = signal<'all' | 'unread'>('all'); skeletons = [1, 2, 3, 4];
  unread = computed(() => this.items().filter(n => !n.is_read).length);
  visible = computed(() => this.tab() === 'unread' ? this.items().filter(n => !n.is_read) : this.items());
  ngOnInit(): void { this.load(); }
  load(): void { this.svc.list().subscribe({ next: r => { this.items.set(r.items); this.loading.set(false); }, error: () => this.loading.set(false) }); }
  icon(n: AppNotification): IconName { return (n.type && ICONS[n.type]) || 'bell'; }
  // open(n: AppNotification): void {
  //   if (!n.is_read) {
  //     this.items.update(l => l.map(x => x.id === n.id ? { ...x, is_read: true } : x));
  //     this.svc.read(n.id).subscribe({ error: () => this.load() });
  //   }
  //   if (n.link && n.link.startsWith('/')) this.router.navigateByUrl(n.link);
  // }
  open(n: AppNotification): void {
  if (!n.is_read) {
    this.items.update(l => l.map(x => x.id === n.id ? { ...x, is_read: true } : x));
    this.svc.read(n.id).subscribe({ error: () => this.load() });
  }
  const target = this.targetOf(n);
  if (target) this.router.navigateByUrl(target);
}

private targetOf(n: AppNotification): string | null {
  const link = (n.link ?? '').trim();
  if (link) {
    try {
      const u = new URL(link, window.location.origin);               // accepte « /messages?c=3 » et « http://… »
      if (u.origin === window.location.origin) return u.pathname + u.search + u.hash;
    } catch { /* lien illisible : on passe au type */ }
  }
  switch (n.type) {
    case 'MESSAGE': return '/messages';
    case 'RENTAL_REQUEST': case 'RENTAL_RESPONSE': return '/rental-requests';
    case 'VISIT': return '/rental-requests';
    case 'ROOMMATE_REQUEST': return '/roommates/requests';
    case 'GROUP_INVITATION': return '/roommates';
    case 'NEW_PROPERTY': case 'PROPERTY_MODERATION': return '/properties/mine';
    default: return null;
  }
}
  readAll(): void {
    this.items.update(l => l.map(x => ({ ...x, is_read: true })));
    this.svc.readAll().subscribe({ next: () => this.toast.show('Toutes les notifications sont lues.'), error: () => this.load() });
  }
  ago(iso?: string): string {
    if (!iso) return '';
    const d = new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : iso + 'Z'); const s = Math.max(0, (Date.now() - d.getTime()) / 1000);
    if (s < 60) return 'à l’instant'; if (s < 3600) return `il y a ${Math.floor(s / 60)} min`; if (s < 86400) return `il y a ${Math.floor(s / 3600)} h`;
    if (s < 7 * 86400) return `il y a ${Math.floor(s / 86400)} j`; return d.toLocaleDateString('fr-FR');
  }
}