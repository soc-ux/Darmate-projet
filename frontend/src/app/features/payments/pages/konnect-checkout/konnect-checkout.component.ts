import { DecimalPipe } from '@angular/common';
import { Component, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';

import { ToastService } from '../../../../core/toast.service';
import { PaymentPreview } from '../../../../models';
import { IconComponent } from '../../../../shared/components/icon/icon.component';
import { PaymentService } from '../../services/payment.service';

@Component({
  selector: 'app-konnect-checkout',
  standalone: true,
  imports: [RouterLink, ReactiveFormsModule, IconComponent, DecimalPipe],
  templateUrl: './konnect-checkout.component.html',
  styleUrl: './konnect-checkout.component.css',
})
export class KonnectCheckoutComponent implements OnInit {
  private route = inject(ActivatedRoute);
  private router = inject(Router);
  private svc = inject(PaymentService);
  private toast = inject(ToastService);
  private fb = inject(FormBuilder);

  paymentRef = '';
  rentalRequestId = 0;
  method = signal<'bank_card' | 'e-DINAR' | 'wallet'>('bank_card');
  preview = signal<PaymentPreview | null>(null);
  busy = signal(false);
  showSecret = signal(false);

  cardForm = this.fb.nonNullable.group({
    holderName: ['', [Validators.required, Validators.minLength(3)]],
    cardNumber: ['', [Validators.required, Validators.pattern(/^[0-9 ]{16,23}$/)]],
    expiry: ['', [Validators.required, Validators.pattern(/^(0[1-9]|1[0-2])\/[0-9]{2}$/)]],
    cvv: ['', [Validators.required, Validators.pattern(/^[0-9]{3,4}$/)]],
    password3ds: ['', [Validators.required, Validators.minLength(4)]],
  });

  edinarForm = this.fb.nonNullable.group({
    cardNumber: ['', [Validators.required, Validators.pattern(/^[0-9 ]{12,23}$/)]],
    pin: ['', [Validators.required, Validators.pattern(/^[0-9]{4,8}$/)]],
  });

  walletForm = this.fb.nonNullable.group({
    account: ['', [Validators.required, Validators.minLength(6)]],
    password: ['', [Validators.required, Validators.minLength(4)]],
  });

  ngOnInit(): void {
    const qp = this.route.snapshot.queryParamMap;
    this.paymentRef = qp.get('payment_ref') || '';
    this.rentalRequestId = Number(qp.get('rental_request_id') || 0);
    if (this.rentalRequestId) {
      this.svc.preview(this.rentalRequestId).subscribe({
        next: (p) => this.preview.set(p),
      });
    }
  }

  formatCardNumber(event: Event): void {
    const input = event.target as HTMLInputElement;
    const digits = input.value.replace(/\D/g, '').slice(0, 16);
    const formatted = digits.replace(/(\d{4})(?=\d)/g, '$1 ');
    if (this.method() === 'bank_card') {
      this.cardForm.controls.cardNumber.setValue(formatted, { emitEvent: false });
    } else {
      this.edinarForm.controls.cardNumber.setValue(formatted, { emitEvent: false });
    }
  }

  formatExpiry(event: Event): void {
    const input = event.target as HTMLInputElement;
    const digits = input.value.replace(/\D/g, '').slice(0, 4);
    const formatted = digits.length > 2 ? `${digits.slice(0, 2)}/${digits.slice(2)}` : digits;
    this.cardForm.controls.expiry.setValue(formatted, { emitEvent: false });
  }

  cardBrand(): string {
    const num = this.cardForm.controls.cardNumber.value.replace(/\s+/g, '');
    if (num.startsWith('4')) return 'VISA';
    if (/^5[1-5]/.test(num)) return 'Mastercard';
    if (num.length >= 4) return 'CIB';
    return '';
  }

  pay(): void {
    if (!this.paymentRef || this.busy()) return;

    if (this.method() === 'bank_card') {
      const digits = this.cardForm.controls.cardNumber.value.replace(/\s+/g, '');
      if (this.cardForm.invalid || digits.length < 16) {
        this.cardForm.markAllAsTouched();
        this.toast.show('Veuillez remplir correctement les informations de votre carte.', true);
        return;
      }
    } else if (this.method() === 'e-DINAR') {
      const digits = this.edinarForm.controls.cardNumber.value.replace(/\s+/g, '');
      if (this.edinarForm.invalid || digits.length < 12) {
        this.edinarForm.markAllAsTouched();
        this.toast.show('Veuillez saisir votre numéro e-DINAR et votre code PIN.', true);
        return;
      }
    } else if (this.walletForm.invalid) {
      this.walletForm.markAllAsTouched();
      this.toast.show('Veuillez saisir vos identifiants Wallet Konnect.', true);
      return;
    }

    this.busy.set(true);
    this.svc.simulateSandbox(this.paymentRef, 'complete', this.method()).subscribe({
      next: () => {
        this.router.navigate(['/payments/callback'], {
          queryParams: { payment_ref: this.paymentRef, outcome: 'success' },
        });
      },
      error: () => {
        this.busy.set(false);
        this.toast.show('Erreur lors du traitement du paiement.', true);
      },
    });
  }

  fail(): void {
    if (!this.paymentRef || this.busy()) return;
    this.busy.set(true);
    this.svc.simulateSandbox(this.paymentRef, 'fail', this.method()).subscribe({
      next: () => {
        this.router.navigate(['/payments/callback'], {
          queryParams: { payment_ref: this.paymentRef, outcome: 'fail' },
        });
      },
      error: () => {
        this.busy.set(false);
        this.router.navigate(['/payments/callback'], {
          queryParams: { payment_ref: this.paymentRef, outcome: 'fail' },
        });
      },
    });
  }
}
