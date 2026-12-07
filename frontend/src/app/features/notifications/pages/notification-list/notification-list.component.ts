// import { Component, inject, OnInit, signal } from '@angular/core';
// import { AppNotification } from '../../../../models';
// import { NotificationService } from '../../services/notification.service';
// @Component({ selector: 'app-notification-list', standalone: true, templateUrl: './notification-list.component.html', styleUrl: './notification-list.component.css' })
// export class NotificationListComponent implements OnInit {
//   private svc = inject(NotificationService);
//   items = signal<AppNotification[]>([]); unread = signal(0);
//   ngOnInit(): void { this.load(); }
//   load(): void { this.svc.list().subscribe(r => { this.items.set(r.items); this.unread.set(r.unread_count); }); }
//   read(n: AppNotification): void { if (!n.is_read) this.svc.read(n.id).subscribe(() => this.load()); }
//   readAll(): void { this.svc.readAll().subscribe(() => this.load()); }
// }


import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { ToastService } from '../../../../core/toast.service';
import { AppNotification } from '../../../../models';
import { IconComponent, IconName } from '../../../../shared/components/icon/icon.component';
import { NotificationService } from '../../services/notification.service';
const ICONS: Record<string, IconName> = { MESSAGE: 'message', RENTAL_REQUEST: 'key', RENTAL_RESPONSE: 'key', GROUP_INVITATION: 'users', ROOMMATE_REQUEST: 'users', VISIT: 'calendar', NEW_PROPERTY: 'home', PROPERTY_MODERATION: 'shield' };
@Component({ selector: 'app-notification-list', standalone: true, imports: [RouterLink, IconComponent], templateUrl: './notification-list.component.html', styleUrl: './notification-list.component.css' })
export class NotificationListComponent implements OnInit {
  private svc = inject(NotificationService); private router = inject(Router); private toast = inject(ToastService);
  items = signal<AppNotification[]>([]); loading = signal(true); tab = signal<'all' | 'unread'>('all'); skeletons = [1, 2, 3, 4];
  unread = computed(() => this.items().filter(n => !n.is_read).length);
  visible = computed(() => this.tab() === 'unread' ? this.items().filter(n => !n.is_read) : this.items());
  ngOnInit(): void { this.load(); }
  load(): void { this.svc.list().subscribe({ next: r => { this.items.set(r.items); this.loading.set(false); }, error: () => this.loading.set(false) }); }
  icon(n: AppNotification): IconName { return (n.type && ICONS[n.type]) || 'bell'; }
  open(n: AppNotification): void {
    if (!n.is_read) {
      this.items.update(l => l.map(x => x.id === n.id ? { ...x, is_read: true } : x));
      this.svc.read(n.id).subscribe({ error: () => this.load() });
    }
    if (n.link && n.link.startsWith('/')) this.router.navigateByUrl(n.link);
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