import { DecimalPipe } from '@angular/common';
import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { Observable } from 'rxjs';

import { AuthService } from '../../../../core/auth.service';
import { ToastService } from '../../../../core/toast.service';
import { Img, PaymentPreview, RentalRequest } from '../../../../models';
import { IconComponent } from '../../../../shared/components/icon/icon.component';
import { mediaUrls } from '../../../../shared/media-url';
import { StatusLabelPipe } from '../../../../shared/pipes/status-label.pipe';
import { PaymentService } from '../../../payments/services/payment.service';
import { RentalService } from '../../services/rental.service';

@Component({
  selector: 'app-rental-list',
  standalone: true,
  imports: [
    RouterLink,
    IconComponent,
    StatusLabelPipe,
    DecimalPipe,
  ],
  templateUrl: './rental-list.component.html',
  styleUrl: './rental-list.component.css',
})
export class RentalListComponent implements OnInit {
  private svc = inject(RentalService);
  private payments = inject(PaymentService);
  private toast = inject(ToastService);
  private router = inject(Router);

  auth = inject(AuthService);

  canSent = computed(() => this.auth.isSeeker());
  canReceived = computed(() => this.auth.isOwner());
  both = computed(() => this.canSent() && this.canReceived());

  heading = computed(() =>
    this.both()
      ? 'Demandes de location'
      : this.canReceived()
        ? 'Demandes reçues'
        : 'Mes demandes',
  );

  box = signal<'sent' | 'received'>(this.auth.isSeeker() ? 'sent' : 'received');

  items = signal<RentalRequest[]>([]);
  loading = signal(true);
  loadError = signal('');
  busy = signal<number[]>([]);
  filter = signal('');
  reviewing = signal<number | null>(null);

  // Modal de confirmation & paiement Konnect
  payModalReq = signal<RentalRequest | null>(null);
  payPreview = signal<PaymentPreview | null>(null);
  payLoading = signal(false);
  paying = signal(false);

  skeletons = [1, 2, 3];

  counts = computed(() => {
    const m = new Map<string, number>();
    for (const r of this.items()) {
      m.set(r.status, (m.get(r.status) ?? 0) + 1);
    }
    return [...m];
  });

  visible = computed(() =>
    this.items().filter((r) => !this.filter() || r.status === this.filter()),
  );

  pending = computed(() => this.items().filter((r) => r.status === 'PENDING').length);

  accepted = computed(
    () => this.items().filter((r) => r.status === 'ACCEPTED' || r.status === 'CONFIRMED').length,
  );

  ngOnInit(): void {
    if (this.box() === 'sent' && !this.canSent() && this.canReceived()) {
      this.box.set('received');
    } else if (this.box() === 'received' && !this.canReceived() && this.canSent()) {
      this.box.set('sent');
    }
    this.load();
  }

  setBox(b: 'sent' | 'received'): void {
    if (b === this.box()) return;
    if ((b === 'sent' && !this.canSent()) || (b === 'received' && !this.canReceived())) return;
    this.box.set(b);
    this.filter.set('');
    this.reviewing.set(null);
    this.load();
  }

  load(): void {
    this.loading.set(true);
    this.loadError.set('');
    this.svc.list(this.box()).subscribe({
      next: (i) => {
        this.items.set(i);
        this.loading.set(false);
      },
      error: (err) => {
        this.loading.set(false);
        const detail = err?.error?.detail ?? 'Impossible de charger les demandes.';
        const debug = err?.error?.debug;
        this.loadError.set(debug ? `${detail} (${debug})` : detail);
      },
    });
  }

  propId(r: RentalRequest): number | undefined {
    return r.property?.id ?? r.property_id;
  }

  propTitle(r: RentalRequest): string {
    return r.property?.title ?? r.property_title ?? `Demande n°${r.id}`;
  }

  propCity(r: RentalRequest): string | undefined {
    return r.property?.city_name ?? r.property_city ?? undefined;
  }

  propPrice(r: RentalRequest): number | null {
    const val = r.property?.price ?? r.property_price;
    return val !== undefined && val !== null ? Number(val) : null;
  }

  cover(r: RentalRequest): string | null {
    if (r.property_cover) {
      return mediaUrls([{ id: 0, url: r.property_cover }])[0] ?? null;
    }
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
    return c ? mediaUrls([{ id: 0, url: c }])[0] ?? null : null;
  }

  private run(r: RentalRequest, call: Observable<unknown>, ok: string): void {
    this.busy.update((l) => [...l, r.id]);
    call.subscribe({
      next: () => {
        this.busy.update((l) => l.filter((id) => id !== r.id));
        this.toast.show(ok);
        this.load();
      },
      error: () => {
        this.busy.update((l) => l.filter((id) => id !== r.id));
        this.toast.show('Une erreur est survenue.', true);
      },
    });
  }

  setStatus(r: RentalRequest, s: string, ok: string): void {
    this.run(r, this.svc.setStatus(r.id, s), ok);
  }

  openPayment(r: RentalRequest): void {
    this.payModalReq.set(r);
    this.payPreview.set(null);
    this.payLoading.set(true);
    this.payments.preview(r.id).subscribe({
      next: (pv) => {
        this.payPreview.set(pv);
        this.payLoading.set(false);
      },
      error: () => {
        this.payLoading.set(false);
        this.payModalReq.set(null);
        this.toast.show('Impossible de préparer le paiement.', true);
      },
    });
  }

  closePayment(): void {
    if (this.paying()) return;
    this.payModalReq.set(null);
    this.payPreview.set(null);
  }

  startKonnectPayment(): void {
    const r = this.payModalReq();
    if (!r || this.paying()) return;
    this.paying.set(true);
    this.payments.init(r.id).subscribe({
      next: (res) => {
        this.paying.set(false);
        this.payModalReq.set(null);
        if (res.pay_url.startsWith(window.location.origin)) {
          this.router.navigateByUrl(res.pay_url.slice(window.location.origin.length));
        } else if (res.pay_url.startsWith('/')) {
          this.router.navigateByUrl(res.pay_url);
        } else {
          window.location.href = res.pay_url;
        }
      },
      error: () => {
        this.paying.set(false);
        this.toast.show('Impossible d’initialiser le paiement Konnect.', true);
      },
    });
  }
}
