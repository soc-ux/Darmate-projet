// import { Component, inject, OnInit, signal } from '@angular/core';
// import { PropertyCard } from '../../../../models';
// import { PropertyCardComponent } from '../../../properties/components/property-card/property-card.component';
// import { FavoriteService } from '../../services/favorite.service';
// @Component({ selector: 'app-favorite-list', standalone: true, imports: [PropertyCardComponent], templateUrl: './favorite-list.component.html', styleUrl: './favorite-list.component.css' })
// export class FavoriteListComponent implements OnInit {
//   private svc = inject(FavoriteService); items = signal<PropertyCard[]>([]);
//   ngOnInit(): void { this.load(); }
//   load(): void { this.svc.list().subscribe(i => this.items.set(i.map(p => ({ ...p, is_favorite: true })))); }
//   remove(p: PropertyCard): void { this.svc.remove(p.id).subscribe(() => this.load()); }
// }

import { DecimalPipe } from '@angular/common';
import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { ToastService } from '../../../../core/toast.service';
import { Img, PropertyCard } from '../../../../models';
import { IconComponent } from '../../../../shared/components/icon/icon.component';
import { mediaUrls } from '../../../../shared/media-url';
import { FavoriteService } from '../../services/favorite.service';
type Sort = 'default' | 'asc' | 'desc';
@Component({ selector: 'app-favorite-list', standalone: true, imports: [RouterLink, IconComponent, DecimalPipe], templateUrl: './favorite-list.component.html', styleUrl: './favorite-list.component.css' })
export class FavoriteListComponent implements OnInit {
  private svc = inject(FavoriteService); private toast = inject(ToastService);
  items = signal<PropertyCard[]>([]); loading = signal(true); skeletons = [1, 2, 3];
  leaving = signal<number[]>([]);
  sort = signal<Sort>('default'); city = signal('');
  cities = computed(() => [...new Set(this.items().map(p => p.city_name).filter((c): c is string => !!c))]);
  visible = computed(() => {
    let l = this.items().filter(p => !this.city() || p.city_name === this.city());
    if (this.sort() !== 'default') l = [...l].sort((a, b) => (Number(a.price) - Number(b.price)) * (this.sort() === 'asc' ? 1 : -1));
    return l;
  });
  cheapest = computed(() => this.items().length ? Math.min(...this.items().map(p => Number(p.price))) : 0);
  ngOnInit(): void { this.load(); }
  load(): void {
    this.svc.list().subscribe({
      next: i => { this.items.set(i.map(p => ({ ...p, is_favorite: true }))); this.loading.set(false); },
      error: () => this.loading.set(false),
    });
  }
  cover(p: PropertyCard): string | null {
    const r = p as unknown as Record<string, unknown>;
    const first = mediaUrls(r['images'] as Img[] | undefined)[0];
    if (first) return first;
    const c = (r['cover_url'] ?? r['image_url'] ?? r['cover'] ?? r['main_image'] ?? r['thumbnail']) as string | undefined;
    return c ? mediaUrls([{ id: 0, url: c }])[0] ?? null : null;
  }
  remove(p: PropertyCard, e: Event): void {
    e.preventDefault(); e.stopPropagation();
    this.leaving.update(l => [...l, p.id]);
    setTimeout(() => {
      this.items.update(l => l.filter(x => x.id !== p.id));
      this.leaving.update(l => l.filter(id => id !== p.id));
      if (this.city() && !this.items().some(x => x.city_name === this.city())) this.city.set('');
    }, 340);
    this.svc.remove(p.id).subscribe({
      next: () => this.toast.show('Retiré de vos favoris.'),
      error: () => { this.leaving.update(l => l.filter(id => id !== p.id)); this.load(); },
    });
  }
  onSort(e: Event): void { this.sort.set((e.target as HTMLSelectElement).value as Sort); }
}