import { Routes } from '@angular/router';

export const PAYMENT_ROUTES: Routes = [
  {
    path: '',
    loadComponent: () =>
      import('./pages/payment-history/payment-history.component').then(
        (m) => m.PaymentHistoryComponent,
      ),
  },
  {
    path: 'callback',
    loadComponent: () =>
      import('./pages/payment-callback/payment-callback.component').then(
        (m) => m.PaymentCallbackComponent,
      ),
  },
  {
    path: 'konnect-checkout',
    loadComponent: () =>
      import('./pages/konnect-checkout/konnect-checkout.component').then(
        (m) => m.KonnectCheckoutComponent,
      ),
  },
  {
    path: ':id/ticket',
    loadComponent: () =>
      import('./pages/payment-ticket/payment-ticket.component').then(
        (m) => m.PaymentTicketComponent,
      ),
  },
];
