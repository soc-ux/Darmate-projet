import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../../environments/environment';
import { toParams } from '../../../core/http-params';
import { AdminProperty, AdminStats, AdminUser, Page, Payment, Ref } from '../../../models';

@Injectable({ providedIn: 'root' })
export class AdminService {
  private http = inject(HttpClient);
  private u = `${environment.apiUrl}/admin`;

  users(q: string, page: number, status?: string, role?: string, size = 12): Observable<Page<AdminUser>> {
    return this.http.get<Page<AdminUser>>(`${this.u}/users`, { params: toParams({ q, page, status, role, size }) });
  }

  setStatus(id: number, status: string): Observable<AdminUser> {
    return this.http.patch<AdminUser>(`${this.u}/users/${id}/status`, { status });
  }

  properties(q: string, page: number, status?: string, size = 12): Observable<Page<AdminProperty>> {
    return this.http.get<Page<AdminProperty>>(`${this.u}/properties`, { params: toParams({ q, page, status, size }) });
  }

  moderateProperty(id: number, status: 'AVAILABLE' | 'REJECTED' | 'SUSPENDED', reason?: string): Observable<AdminProperty> {
    return this.http.patch<AdminProperty>(`${this.u}/properties/${id}/moderation`, { status, reason });
  }

  stats(): Observable<AdminStats> {
    return this.http.get<AdminStats>(`${this.u}/stats`);
  }

  payments(q: string, page: number, status?: string, size = 15): Observable<Page<Payment>> {
    return this.http.get<Page<Payment>>(`${this.u}/payments`, { params: toParams({ q, page, status, size }) });
  }

  settings(): Observable<Record<string, string>> {
    return this.http.get<Record<string, string>>(`${this.u}/settings`);
  }

  saveSettings(b: Record<string, string>): Observable<Record<string, string>> {
    return this.http.put<Record<string, string>>(`${this.u}/settings`, b);
  }

  create(kind: 'regions' | 'cities' | 'categories', b: Partial<Ref>): Observable<Ref> {
    return this.http.post<Ref>(`${this.u}/${kind}`, b);
  }

  update(kind: 'regions' | 'cities' | 'categories', id: number, b: Partial<Ref>): Observable<Ref> {
    return this.http.put<Ref>(`${this.u}/${kind}/${id}`, b);
  }

  remove(kind: 'regions' | 'cities' | 'categories', id: number): Observable<void> {
    return this.http.delete<void>(`${this.u}/${kind}/${id}`);
  }
}
