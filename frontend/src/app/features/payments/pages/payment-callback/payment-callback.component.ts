import { DecimalPipe } from '@angular/common';
import { Component, inject, OnInit, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';

import { Payment } from '../../../../models';
import { IconComponent } from '../../../../shared/components/icon/icon.component';
import { PaymentService } from '../../services/payment.service';

@Component({
  selector: 'app-payment-callback',
  standalone: true,
  imports: [RouterLink, IconComponent, DecimalPipe],
  templateUrl: './payment-callback.component.html',
  styleUrl: './payment-callback.component.css',
})
export class PaymentCallbackComponent implements OnInit {
  private route = inject(ActivatedRoute);
  private svc = inject(PaymentService);

  loading = signal(true);
  payment = signal<Payment | null>(null);
  error = signal('');

  ngOnInit(): void {
    const qp = this.route.snapshot.queryParamMap;
    const ref = qp.get('payment_ref') || qp.get('paymentRef') || '';
    const failed = qp.get('outcome') === 'fail' || qp.get('status') === 'fail';

    if (!ref) {
      this.error.set('Référence de paiement Konnect manquante.');
      this.loading.set(false);
      return;
    }

    this.svc.verify(ref, failed).subscribe({
      next: (p) => {
        this.payment.set(p);
        this.loading.set(false);
      },
      error: (err) => {
        this.error.set(
          err?.error?.detail ?? 'Impossible de vérifier le paiement auprès de Konnect.',
        );
        this.loading.set(false);
      },
    });
  }
}
