import { DecimalPipe } from '@angular/common';
import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { ToastService } from '../../../../core/toast.service';
import { Img, OwnerPropertyStat, OwnerStats, Page, PropertyCard } from '../../../../models';
import { IconComponent } from '../../../../shared/components/icon/icon.component';
import { PaginationComponent } from '../../../../shared/components/pagination/pagination.component';
import { mediaUrl, mediaUrls } from '../../../../shared/media-url';
import { StatusLabelPipe } from '../../../../shared/pipes/status-label.pipe';
import { PropertyService } from '../../services/property.service';

type StatMetric = 'views' | 'favorites' | 'rental_requests' | 'visits';

@Component({
  selector: 'app-my-properties',
  standalone: true,
  imports: [RouterLink, IconComponent, PaginationComponent, StatusLabelPipe, DecimalPipe],
  templateUrl: './my-properties.component.html',
  styleUrl: './my-properties.component.css',
})
export class MyPropertiesComponent implements OnInit {
  private svc = inject(PropertyService);
  private toast = inject(ToastService);
  private route = inject(ActivatedRoute);

  data = signal<Page<PropertyCard> | null>(null);
  ownerStats = signal<OwnerStats | null>(null);
  loading = signal(true);
  statsLoading = signal(true);
  page = signal(1);
  view = signal<'list' | 'stats'>('list');
  metric = signal<StatMetric>('views');
  filter = signal('');
  busy = signal<number[]>([]);
  confirming = signal<number | null>(null);
  skeletons = [1, 2, 3];

  items = computed(() => this.data()?.items ?? []);
  counts = computed(() => {
    const m = new Map<string, number>();
    for (const p of this.items()) m.set(p.status ?? '', (m.get(p.status ?? '') ?? 0) + 1);
    return [...m];
  });
  visible = computed(() => this.items().filter(p => !this.filter() || p.status === this.filter()));
  online = computed(() => this.ownerStats()?.summary.by_status['AVAILABLE'] ?? this.items().filter(p => p.status === 'AVAILABLE').length);
  pending = computed(() => this.ownerStats()?.summary.by_status['PENDING'] ?? this.items().filter(p => p.status === 'PENDING').length);
  paused = computed(() => this.ownerStats()?.summary.by_status['SUSPENDED'] ?? this.items().filter(p => p.status === 'SUSPENDED').length);

  statsMap = computed(() => {
    const map = new Map<number, OwnerPropertyStat>();
    for (const item of this.ownerStats()?.items ?? []) map.set(item.id, item);
    return map;
  });

  statItems = computed(() => {
    const m = this.metric();
    return [...(this.ownerStats()?.items ?? [])].sort((a, b) => b[m] - a[m]);
  });

  maxMetric = computed(() => {
    const m = this.metric();
    return Math.max(1, ...this.statItems().map(i => i[m]));
  });

  statusBreakdown = computed(() => {
    const bs = this.ownerStats()?.summary.by_status ?? {};
    const order = ['AVAILABLE', 'PENDING', 'DRAFT', 'SUSPENDED', 'REJECTED', 'RENTED'];
    return order.filter(k => (bs[k] ?? 0) > 0).map(k => ({ status: k, count: bs[k] }));
  });

  ngOnInit(): void {
    const tab = this.route.snapshot.queryParamMap.get('tab');
    if (tab === 'stats') this.view.set('stats');
    this.load();
    this.loadStats();
  }

  load(): void {
    this.svc.mine(this.page()).subscribe({
      next: d => { this.data.set(d); this.loading.set(false); },
      error: () => this.loading.set(false),
    });
  }

  loadStats(): void {
    this.statsLoading.set(true);
    this.svc.myStats().subscribe({
      next: s => { this.ownerStats.set(s); this.statsLoading.set(false); },
      error: () => this.statsLoading.set(false),
    });
  }

  go(p: number): void {
    this.page.set(p);
    this.filter.set('');
    this.confirming.set(null);
    this.loading.set(true);
    this.load();
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  cover(p: PropertyCard): string | null {
    const r = p as unknown as Record<string, unknown>;
    const first = mediaUrls(r['images'] as Img[] | undefined)[0];
    if (first) return first;
    const c = (r['cover'] ?? r['cover_url'] ?? r['image_url'] ?? r['main_image'] ?? r['thumbnail']) as string | undefined;
    return c ? mediaUrl({ id: 0, path: c }) : null;
  }

  statCover(path?: string | null): string | null {
    return path ? mediaUrl({ id: 0, path }) : null;
  }

  statOf(id: number): OwnerPropertyStat | undefined {
    return this.statsMap().get(id);
  }

  barPct(item: OwnerPropertyStat): number {
    return Math.round((item[this.metric()] / this.maxMetric()) * 100);
  }

  metricLabel(): string {
    return { views: 'vues', favorites: 'favoris', rental_requests: 'demandes', visits: 'visites' }[this.metric()];
  }

  private done(p: PropertyCard): void {
    this.busy.update(l => l.filter(id => id !== p.id));
  }

  setStatus(p: PropertyCard, next: string, msg: string): void {
    this.busy.update(l => [...l, p.id]);
    this.svc.setStatus(p.id, next).subscribe({
      next: () => {
        this.done(p);
        this.toast.show(msg);
        this.load();
        this.loadStats();
      },
      error: () => this.done(p),
    });
  }

  toggle(p: PropertyCard): void {
    if (p.status === 'DRAFT' || p.status === 'REJECTED') {
      this.setStatus(p, 'PENDING', 'Annonce soumise pour validation.');
    } else if (p.status === 'PENDING') {
      this.setStatus(p, 'DRAFT', 'Annonce retirée en brouillon.');
    } else if (p.status === 'AVAILABLE') {
      this.setStatus(p, 'SUSPENDED', 'Annonce suspendue.');
    } else {
      this.setStatus(p, 'AVAILABLE', 'Annonce remise en ligne.');
    }
  }

  remove(p: PropertyCard): void {
    this.busy.update(l => [...l, p.id]);
    this.svc.remove(p.id).subscribe({
      next: () => {
        this.done(p);
        this.confirming.set(null);
        this.toast.show('Annonce supprimée.');
        if (this.items().length === 1 && this.page() > 1) this.page.update(n => n - 1);
        this.load();
        this.loadStats();
      },
      error: () => this.done(p),
    });
  }
}
