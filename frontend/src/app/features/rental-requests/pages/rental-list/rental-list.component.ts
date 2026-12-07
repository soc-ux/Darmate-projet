// import { Component, inject, OnInit, signal } from '@angular/core';
// import { RouterLink } from '@angular/router';
// import { RentalRequest } from '../../../../models';
// import { StatusLabelPipe } from '../../../../shared/pipes/status-label.pipe';
// import { RentalService } from '../../services/rental.service';
// @Component({ selector: 'app-rental-list', standalone: true, imports: [RouterLink, StatusLabelPipe], templateUrl: './rental-list.component.html', styleUrl: './rental-list.component.css' })
// export class RentalListComponent implements OnInit {
//   private svc = inject(RentalService);
//   box = signal<'sent' | 'received'>('sent'); items = signal<RentalRequest[]>([]);
//   ngOnInit(): void { this.load(); }
//   setBox(b: 'sent' | 'received'): void { this.box.set(b); this.load(); }
//   load(): void { this.svc.list(this.box()).subscribe(i => this.items.set(i)); }
//   setStatus(r: RentalRequest, s: string): void { this.svc.setStatus(r.id, s).subscribe(() => this.load()); }
//   confirm(r: RentalRequest): void { this.svc.confirm(r.id).subscribe(() => this.load()); }
// }

import { DecimalPipe } from '@angular/common';
import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { Observable } from 'rxjs';

import { AuthService } from '../../../../core/auth.service';
import { ToastService } from '../../../../core/toast.service';
import { Img, RentalRequest } from '../../../../models';
import { IconComponent } from '../../../../shared/components/icon/icon.component';
import { mediaUrls } from '../../../../shared/media-url';
import { StatusLabelPipe } from '../../../../shared/pipes/status-label.pipe';
import { RentalService } from '../../services/rental.service';

@Component({
  selector: 'app-rental-list',
  standalone: true,
  imports: [
    RouterLink,
    IconComponent,
    StatusLabelPipe,
    DecimalPipe
  ],
  templateUrl: './rental-list.component.html',
  styleUrl: './rental-list.component.css'
})
export class RentalListComponent implements OnInit {

  private svc = inject(RentalService);
  private toast = inject(ToastService);

  auth = inject(AuthService);

  // Permissions selon le rôle
  canSent = computed(() => this.auth.isSeeker());
  canReceived = computed(() => this.auth.isOwner());

  both = computed(() => this.canSent() && this.canReceived());

  heading = computed(() =>
    this.both()
      ? 'Demandes de location'
      : this.canReceived()
        ? 'Demandes reçues'
        : 'Mes demandes'
  );

  // Onglet sélectionné par défaut
  box = signal<'sent' | 'received'>(
    this.auth.isSeeker() ? 'sent' : 'received'
  );

  // Données et états
  items = signal<RentalRequest[]>([]);
  loading = signal(true);
  busy = signal<number[]>([]);
  filter = signal('');
  reviewing = signal<number | null>(null);

  skeletons = [1, 2, 3];

  // Statistiques
  counts = computed(() => {
    const m = new Map<string, number>();

    for (const r of this.items()) {
      m.set(r.status, (m.get(r.status) ?? 0) + 1);
    }

    return [...m];
  });

  visible = computed(() =>
    this.items().filter(
      r => !this.filter() || r.status === this.filter()
    )
  );

  pending = computed(() =>
    this.items().filter(r => r.status === 'PENDING').length
  );

  accepted = computed(() =>
    this.items().filter(
      r => r.status === 'ACCEPTED' || r.status === 'CONFIRMED'
    ).length
  );

  ngOnInit(): void {
    this.load();
  }

  // Changement entre demandes envoyées et reçues
  setBox(b: 'sent' | 'received'): void {
    if (b === this.box()) return;

    if (
      (b === 'sent' && !this.canSent()) ||
      (b === 'received' && !this.canReceived())
    ) {
      return;
    }

    this.box.set(b);
    this.filter.set('');
    this.reviewing.set(null);
    this.load();
  }

  // Chargement des demandes
  load(): void {
    this.loading.set(true);

    this.svc.list(this.box()).subscribe({
      next: (i) => {
        this.items.set(i);
        this.loading.set(false);
      },
      error: () => {
        this.loading.set(false);
        this.toast.show('Impossible de charger les demandes.');
      }
    });
  }

  // Récupération de l'image du logement
  cover(r: RentalRequest): string | null {
    const p = r.property as unknown as Record<string, unknown> | undefined;

    if (!p) return null;

    const first = mediaUrls(p['images'] as Img[] | undefined)[0];

    if (first) return first;

    const c = (
      p['cover_url'] ??
      p['image_url'] ??
      p['cover'] ??
      p['main_image'] ??
      p['thumbnail']
    ) as string | undefined;

    return c
      ? mediaUrls([{ id: 0, url: c }])[0] ?? null
      : null;
  }

  // Exécution d'une action sur une demande
  private run(
    r: RentalRequest,
    call: Observable<unknown>,
    ok: string
  ): void {
    this.busy.update(l => [...l, r.id]);

    call.subscribe({
      next: () => {
        this.busy.update(l => l.filter(id => id !== r.id));
        this.toast.show(ok);
        this.load();
      },
      error: () => {
        this.busy.update(l => l.filter(id => id !== r.id));
        this.toast.show('Une erreur est survenue.');
      }
    });
  }

  // Accepter ou refuser une demande
  setStatus(r: RentalRequest, s: string, ok: string): void {
    this.run(r, this.svc.setStatus(r.id, s), ok);
  }

  // Confirmer une location
  confirm(r: RentalRequest): void {
    this.run(
      r,
      this.svc.confirm(r.id),
      'Location confirmée.'
    );
  }
}
