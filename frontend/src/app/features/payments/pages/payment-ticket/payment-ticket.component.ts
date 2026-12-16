import { DatePipe, DecimalPipe } from '@angular/common';
import { Component, computed, inject, input, OnInit, signal } from '@angular/core';
import { RouterLink } from '@angular/router';

import { AuthService } from '../../../../core/auth.service';
import { ToastService } from '../../../../core/toast.service';
import { PaymentTicket } from '../../../../models';
import { IconComponent } from '../../../../shared/components/icon/icon.component';
import { PaymentService } from '../../services/payment.service';

@Component({
  selector: 'app-payment-ticket',
  standalone: true,
  imports: [RouterLink, IconComponent, DatePipe, DecimalPipe],
  templateUrl: './payment-ticket.component.html',
  styleUrl: './payment-ticket.component.css',
})
export class PaymentTicketComponent implements OnInit {
  id = input.required<string>();
  private svc = inject(PaymentService);
  private toast = inject(ToastService);
  auth = inject(AuthService);

  ticket = signal<PaymentTicket | null>(null);
  loading = signal(true);
  error = signal('');

  showOwnerBreakdown = computed(
    () => this.auth.isOwner() || this.auth.isAdmin(),
  );

  ngOnInit(): void {
    const pid = Number(this.id());
    if (!pid) {
      this.error.set('Ticket introuvable.');
      this.loading.set(false);
      return;
    }
    this.svc.getTicket(pid).subscribe({
      next: (t) => {
        this.ticket.set(t);
        this.loading.set(false);
      },
      error: () => {
        this.error.set('Ticket introuvable ou paiement non finalisé.');
        this.loading.set(false);
      },
    });
  }

  printTicket(): void {
    window.print();
  }

  downloadHtml(): void {
    const t = this.ticket();
    if (!t) return;
    this.svc.downloadTicketHtml(t.payment_id).subscribe({
      next: (blob) => {
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `ticket-${t.ticket_number}.html`;
        a.click();
        URL.revokeObjectURL(url);
      },
      error: () => this.toast.show('Impossible de télécharger le reçu.', true),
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
