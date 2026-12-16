import { DatePipe, DecimalPipe } from '@angular/common';
import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { Router, RouterLink } from '@angular/router';

import { AuthService } from '../../../../core/auth.service';
import { ToastService } from '../../../../core/toast.service';
import { Payment } from '../../../../models';
import { IconComponent } from '../../../../shared/components/icon/icon.component';
import { StatusLabelPipe } from '../../../../shared/pipes/status-label.pipe';
import { PaymentService } from '../../services/payment.service';

@Component({
  selector: 'app-payment-history',
  standalone: true,
  imports: [RouterLink, IconComponent, StatusLabelPipe, DatePipe, DecimalPipe],
  templateUrl: './payment-history.component.html',
  styleUrl: './payment-history.component.css',
})
export class PaymentHistoryComponent implements OnInit {
  private svc = inject(PaymentService);
  private toast = inject(ToastService);
  private router = inject(Router);
  auth = inject(AuthService);

  items = signal<Payment[]>([]);
  loading = signal(true);
  filter = signal('');

  isOwner = computed(() => this.auth.isOwner());
  isSeeker = computed(() => this.auth.isSeeker());

  visible = computed(() =>
    this.items().filter((p) => !this.filter() || p.status === this.filter()),
  );

  paidItems = computed(() => this.items().filter((p) => p.status === 'PAID'));

  totalPaid = computed(() =>
    this.paidItems().reduce((acc, p) => acc + Number(p.total_amount || 0), 0),
  );

  totalCommission = computed(() =>
    this.paidItems().reduce(
      (acc, p) => acc + Number(p.platform_commission || 0),
      0,
    ),
  );

  totalOwnerNet = computed(() =>
    this.paidItems().reduce(
      (acc, p) => acc + Number(p.owner_net_amount || 0),
      0,
    ),
  );

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.loading.set(true);
    const scope = this.isOwner() && !this.isSeeker() ? 'owner' : 'mine';
    this.svc.list(scope).subscribe({
      next: (rows) => {
        this.items.set(rows);
        this.loading.set(false);
      },
      error: () => {
        this.loading.set(false);
        this.toast.show("Impossible de charger l'historique des paiements.", true);
      },
    });
  }

  resumeCheckout(p: Payment): void {
    if (!p.pay_url) return;
    if (p.pay_url.startsWith(window.location.origin)) {
      this.router.navigateByUrl(p.pay_url.slice(window.location.origin.length));
    } else if (p.pay_url.startsWith('/')) {
      this.router.navigateByUrl(p.pay_url);
    } else {
      window.location.href = p.pay_url;
    }
  }

  downloadTicket(p: Payment): void {
    this.svc.downloadTicketHtml(p.id).subscribe({
      next: (blob) => {
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `ticket-${p.ticket_number ?? p.id}.html`;
        a.click();
        URL.revokeObjectURL(url);
      },
      error: () => this.toast.show('Impossible de télécharger le ticket.', true),
    });
  }

  methodLabel(m: string | null | undefined): string {
    if (!m) return 'Konnect';
    const map: Record<string, string> = {
      bank_card: 'Carte bancaire',
      'e-DINAR': 'e-DINAR',
      wallet: 'Wallet Konnect',
      konnect: 'Konnect',
    };
    return map[m] ?? m;
  }
}
