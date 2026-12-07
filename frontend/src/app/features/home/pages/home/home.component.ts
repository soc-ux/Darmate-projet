import { AfterViewInit, Component, inject, effect, OnInit, signal, untracked } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { ReferenceService } from '../../../../core/reference.service';
import { PropertyCard, Ref , PropertyFilters} from '../../../../models';
import { IconComponent, IconName } from '../../../../shared/components/icon/icon.component';
import { PropertyCardComponent } from '../../../properties/components/property-card/property-card.component';
import { PropertyService } from '../../../properties/services/property.service';
import { FavoriteService } from '../../../favorites/services/favorite.service';
import { AuthService } from '../../../../core/auth.service';
import { ToastService } from '../../../../core/toast.service';

interface Win { x: number; y: number; lit: boolean; }

@Component({
  selector: 'app-home',
  standalone: true,
  imports: [RouterLink, IconComponent, PropertyCardComponent],
  templateUrl: './home.component.html',
  styleUrl: './home.component.css',
})

export class HomeComponent implements OnInit, AfterViewInit {
  private svc = inject(PropertyService);
  private ref = inject(ReferenceService);
  private router = inject(Router);
  private auth = inject(AuthService);
  private favs = inject(FavoriteService);
  budget = '';
  searching = signal(false);
  filtered = signal(false);
  total = signal(0);
  private applied: PropertyFilters = { sort: 'recent' };
  private toast = inject(ToastService); 

  cities = signal<Ref[]>([]);
  categories = signal<Ref[]>([]);
  featured = signal<PropertyCard[]>([]);

  tower = this.grid(264, 92, 3, 5, 38, 44, 1);
  annex = this.grid(414, 190, 2, 4, 34, 40, 2);

  q = '';
  city = '';
  cat = '';

  // Contact form model
  contact = { name: '', email: '', message: '' };
  contactSent = signal(false);

  ngOnInit(): void {
    this.ref.cities().subscribe((c) => this.cities.set(c));
    this.ref.categories().subscribe((c) => this.categories.set(c));
    this.svc.search({ sort: 'recent' }, 1, 6).subscribe((r) => this.featured.set(r.items));
  }

  ngAfterViewInit(): void {
    // Smooth scroll for in-page anchors
    document.querySelectorAll<HTMLAnchorElement>('a[href^="#"]').forEach((a) => {
      a.addEventListener('click', (e) => {
        const id = a.getAttribute('href')?.slice(1);
        if (!id) return;
        const el = document.getElementById(id);
        if (!el) return;
        e.preventDefault();
        const top = el.getBoundingClientRect().top + window.scrollY - 80;
        window.scrollTo({ top, behavior: 'smooth' });
      });
    });
  }

  private grid(x0: number, y0: number, cols: number, rows: number, dx: number, dy: number, seed: number): Win[] {
    const out: Win[] = [];
    for (let r = 0; r < rows; r++)
      for (let c = 0; c < cols; c++)
        out.push({ x: x0 + c * dx, y: y0 + r * dy, lit: (r * 5 + c * 3 + seed) % 4 === 0 });
    return out;
  }

  catIcon(name: string): IconName {
    const n = name.toLowerCase();
    if (n.includes('chambre')) return 'bed';
    if (n.includes('appart') || n.includes('studio') || n.includes('duplex')) return 'building';
    return 'home';
  }

  submitContact(event: Event): void {
    event.preventDefault();
    if (!this.contact.name || !this.contact.email || !this.contact.message) return;
    // TODO: wire to your backend / mail service
    this.contactSent.set(true);
    this.contact = { name: '', email: '', message: '' };
  }
  constructor() {
    // recharge les annonces (et leurs favoris) à chaque connexion / déconnexion
    effect(() => { this.auth.user(); untracked(() => this.loadFeatured()); });
  }

  loadFeatured(scroll = false): void {
  this.searching.set(true);
  this.svc.search(this.applied, 1, this.filtered() ? 12 : 6).subscribe({
    next: (r) => {
      this.featured.set(r.items); this.total.set(r.total); this.searching.set(false);
      if (scroll) setTimeout(() => document.getElementById('logements')?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 50);
    },
    error: () => this.searching.set(false),
  });
}

search(event: Event): void {
  event.preventDefault();
  const f: PropertyFilters = { sort: 'recent' };
  if (this.city) f.city_id = this.city;
  if (this.cat) f.category_id = this.cat;
  const max = Number(this.budget);
  if (max > 0) f.max_price = Math.round(max);
  this.applied = f;
  this.filtered.set(!!(f.city_id || f.category_id || f.max_price));
  this.loadFeatured(true);
}

reset(form: HTMLFormElement): void {
  form.reset();
  this.city = this.cat = this.budget = '';
  this.applied = { sort: 'recent' };
  this.filtered.set(false);
  this.loadFeatured();
}

allParams(): Record<string, string> {
  const p: Record<string, string> = {};
  if (this.applied.city_id) p['city_id'] = String(this.applied.city_id);
  if (this.applied.category_id) p['category_id'] = String(this.applied.category_id);
  if (this.applied.max_price) p['max_price'] = String(this.applied.max_price);
  return p;
}
  toggleFav(p: PropertyCard): void {
    if (!this.auth.isLoggedIn()) { this.router.navigate(['/auth/login']); return; }
    const next = !p.is_favorite;
    const set = (v: boolean) => this.featured.update(l => l.map(x => x.id === p.id ? { ...x, is_favorite: v } : x));
    set(next);
    (next ? this.favs.add(p.id) : this.favs.remove(p.id)).subscribe({ error: () => set(!next) });
  }

  publishLink(): string {
  return this.auth.isLoggedIn() && this.auth.isOwner() ? '/properties/new' : '/auth/register';
}

onPublish(event: Event): void {
  // connecté mais sans rôle propriétaire : l’inscription n’a pas de sens, on explique
  if (this.auth.isLoggedIn() && !this.auth.isOwner()) {
    event.preventDefault();
    this.toast.show('Votre compte n’a pas le rôle propriétaire. Contactez-nous pour l’activer.', true);
  }
}
}