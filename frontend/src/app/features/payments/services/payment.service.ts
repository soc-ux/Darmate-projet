import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../../environments/environment';
import { toParams } from '../../../core/http-params';
import { Payment, PaymentInitOut, PaymentPreview, PaymentTicket } from '../../../models';

@Injectable({ providedIn: 'root' })
export class PaymentService {
  private http = inject(HttpClient);
  private u = `${environment.apiUrl}/payments`;

  preview(rentalRequestId: number): Observable<PaymentPreview> {
    return this.http.get<PaymentPreview>(`${this.u}/preview/${rentalRequestId}`);
  }

  init(rentalRequestId: number, acceptedMethods?: string[]): Observable<PaymentInitOut> {
    return this.http.post<PaymentInitOut>(`${this.u}/init`, {
      rental_request_id: rentalRequestId,
      accepted_payment_methods: acceptedMethods ?? null,
    });
  }

  verify(paymentRef: string, failed = false): Observable<Payment> {
    return this.http.post<Payment>(`${this.u}/verify`, {
      payment_ref: paymentRef,
      failed,
    });
  }

  simulateSandbox(
    paymentRef: string,
    action: 'complete' | 'fail',
    paymentMethod = 'bank_card',
  ): Observable<void> {
    return this.http.post<void>(`${this.u}/sandbox/simulate`, {
      payment_ref: paymentRef,
      action,
      payment_method: paymentMethod,
    });
  }

  list(scope: 'mine' | 'owner' = 'mine', status?: string): Observable<Payment[]> {
    return this.http.get<Payment[]>(this.u, { params: toParams({ scope, status }) });
  }

  get(paymentId: number): Observable<Payment> {
    return this.http.get<Payment>(`${this.u}/${paymentId}`);
  }

  getTicket(paymentId: number): Observable<PaymentTicket> {
    return this.http.get<PaymentTicket>(`${this.u}/${paymentId}/ticket`);
  }

  downloadTicketHtml(paymentId: number): Observable<Blob> {
    return this.http.get(`${this.u}/${paymentId}/ticket/html`, { responseType: 'blob' });
  }
}
