import { DatePipe, DecimalPipe } from '@angular/common';
import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { AuthService } from '../../../../core/auth.service';
import { ToastService } from '../../../../core/toast.service';
import { AdminProperty, AdminStats, AdminUser, Page, Payment } from '../../../../models';
import { IconComponent } from '../../../../shared/components/icon/icon.component';
import { PaginationComponent } from '../../../../shared/components/pagination/pagination.component';
import { mediaUrls } from '../../../../shared/media-url';
import { StatusLabelPipe } from '../../../../shared/pipes/status-label.pipe';
import { AdminService } from '../../services/admin.service';

const ROLE_LABELS: Record<string, string> = {
  SEEKER: 'Chercheur',
  OWNER: 'Propriétaire',
  ADMIN: 'Admin',
};

@Component({
  selector: 'app-admin-dashboard',
  standalone: true,
  imports: [FormsModule, RouterLink, IconComponent, PaginationComponent, StatusLabelPipe, DatePipe, DecimalPipe],
  templateUrl: './admin-dashboard.component.html',
  styleUrl: './admin-dashboard.component.css',
})
export class AdminDashboardComponent implements OnInit {
  private svc = inject(AdminService);
  private toast = inject(ToastService);
  auth = inject(AuthService);

  section = signal<'overview' | 'properties' | 'users' | 'payments'>('overview');
  sidebarCollapsed = signal(false);
  mobileNavOpen = signal(false);
  loading = signal(false);

  // US-58: Global Stats
  stats = signal<AdminStats | null>(null);
  recentProperties = signal<AdminProperty[]>([]);

  // US-56 & US-57: Users
  users = signal<Page<AdminUser> | null>(null);
  userQuery = '';
  userStatus = signal('');
  userRole = signal('');
  userPage = signal(1);
  busyUsers = signal<number[]>([]);
  confirmBanId = signal<number | null>(null);

  // US-59: Property Moderation
  properties = signal<Page<AdminProperty> | null>(null);
  propQuery = '';
  propStatus = signal('');
  propPage = signal(1);
  busyProps = signal<number[]>([]);
  rejectingId = signal<number | null>(null);
  rejectReason = '';

  readonly rejectPresets = [
    'Photos manquantes ou de mauvaise qualité',
    'Description incomplète ou imprécise',
    'Loyer ou informations incohérentes',
    'Annonce non conforme aux règles DarMate',
  ];

  // Payment Audit Trail (read-only)
  payments = signal<Page<Payment> | null>(null);
  paymentQuery = '';
  paymentStatus = signal('');
  paymentPage = signal(1);
  selectedPayment = signal<Payment | null>(null);

  pendingCount = computed(() => this.stats()?.pending_properties ?? 0);

  sectionTitle = computed(() => {
    switch (this.section()) {
      case 'overview': return "Vue d'ensemble";
      case 'properties': return 'Modération des annonces';
      case 'users': return 'Supervision des comptes';
      case 'payments': return 'Journal des paiements';
    }
  });

  sectionSubtitle = computed(() => {
    switch (this.section()) {
      case 'overview': return 'Indicateurs clés, activité de la plateforme et aperçu opérationnel.';
      case 'properties': return 'Validez ou rejetez les annonces soumises par les propriétaires.';
      case 'users': return 'Consultez les membres inscrits, suspendez ou réactivez un compte.';
      case 'payments': return 'Historique en lecture seule des paiements entre locataires et propriétaires (traçabilité et sécurité).';
    }
  });

  adminInitial = computed(() => (this.auth.user()?.email?.[0] ?? 'A').toUpperCase());

  userBreakdown = computed(() => {
    const s = this.stats();
    if (!s || !s.users) return [];
    const total = Math.max(1, s.users);
    return [
      { key: 'ACTIVE', label: 'Actifs', count: s.active_users, pct: Math.round((s.active_users / total) * 100) },
      { key: 'SUSPENDED', label: 'Suspendus', count: s.suspended_users ?? 0, pct: Math.round(((s.suspended_users ?? 0) / total) * 100) },
      { key: 'BANNED', label: 'Bannis', count: s.banned_users ?? 0, pct: Math.round(((s.banned_users ?? 0) / total) * 100) },
    ];
  });

  propertyBreakdown = computed(() => {
    const s = this.stats();
    if (!s) return [];
    const total = Math.max(1, s.properties);
    return [
      { key: 'AVAILABLE', label: 'Disponibles', count: s.available_properties, pct: Math.round((s.available_properties / total) * 100) },
      { key: 'PENDING', label: 'En attente', count: s.pending_properties ?? 0, pct: Math.round(((s.pending_properties ?? 0) / total) * 100) },
      { key: 'RENTED', label: 'Louées', count: s.rented_properties ?? 0, pct: Math.round(((s.rented_properties ?? 0) / total) * 100) },
      { key: 'DRAFT', label: 'Brouillons', count: s.draft_properties ?? 0, pct: Math.round(((s.draft_properties ?? 0) / total) * 100) },
      { key: 'SUSPENDED', label: 'Suspendues', count: s.suspended_properties ?? 0, pct: Math.round(((s.suspended_properties ?? 0) / total) * 100) },
      { key: 'REJECTED', label: 'Rejetées', count: s.rejected_properties ?? 0, pct: Math.round(((s.rejected_properties ?? 0) / total) * 100) },
    ];
  });

  ngOnInit(): void {
    this.refreshAll();
  }

  refreshAll(): void {
    this.loadStats();
    this.loadUsers();
    this.loadProperties();
    this.loadRecentProperties();
    this.loadPayments();
  }

  openSection(s: 'overview' | 'properties' | 'users' | 'payments', propFilter?: string): void {
    this.section.set(s);
    this.mobileNavOpen.set(false);
    this.selectedPayment.set(null);
    if (propFilter !== undefined) {
      this.propStatus.set(propFilter);
      this.propPage.set(1);
      this.loadProperties();
    } else if (s === 'properties' && this.propStatus() === '' && this.pendingCount() > 0) {
      this.propStatus.set('PENDING');
      this.propPage.set(1);
      this.loadProperties();
    } else if (s === 'payments') {
      this.loadPayments();
    }
  }

  loadStats(): void {
    this.svc.stats().subscribe({
      next: s => this.stats.set(s),
      error: () => this.toast.show('Impossible de charger les statistiques globales.', true),
    });
  }

  loadRecentProperties(): void {
    this.svc.properties('', 1, undefined, 5).subscribe({
      next: p => this.recentProperties.set(p.items),
    });
  }

  loadUsers(): void {
    this.loading.set(true);
    this.svc.users(this.userQuery.trim(), this.userPage(), this.userStatus() || undefined, this.userRole() || undefined, 10).subscribe({
      next: u => { this.users.set(u); this.loading.set(false); },
      error: () => this.loading.set(false),
    });
  }

  setUserStatusFilter(status: string): void {
    this.userStatus.set(status);
    this.userPage.set(1);
    this.loadUsers();
  }

  setUserRoleFilter(role: string): void {
    this.userRole.set(role);
    this.userPage.set(1);
    this.loadUsers();
  }

  goUserPage(page: number): void {
    this.userPage.set(page);
    this.loadUsers();
  }

  isAdminAccount(u: AdminUser): boolean {
    return u.roles.includes('ADMIN');
  }

  displayName(u: AdminUser): string {
    const full = [u.first_name, u.last_name].filter(Boolean).join(' ').trim();
    return full || u.email.split('@')[0];
  }

  roleLabel(role: string): string {
    return ROLE_LABELS[role] ?? role;
  }

  setStatus(u: AdminUser, status: 'ACTIVE' | 'SUSPENDED' | 'BANNED'): void {
    this.busyUsers.update(l => [...l, u.id]);
    this.svc.setStatus(u.id, status).subscribe({
      next: () => {
        this.busyUsers.update(l => l.filter(id => id !== u.id));
        this.confirmBanId.set(null);
        const msg = status === 'ACTIVE' ? 'Compte réactivé.' : status === 'SUSPENDED' ? 'Compte suspendu.' : 'Compte banni.';
        this.toast.show(msg);
        this.loadUsers();
        this.loadStats();
      },
      error: () => this.busyUsers.update(l => l.filter(id => id !== u.id)),
    });
  }

  loadProperties(): void {
    this.loading.set(true);
    this.svc.properties(this.propQuery.trim(), this.propPage(), this.propStatus() || undefined, 10).subscribe({
      next: p => { this.properties.set(p); this.loading.set(false); },
      error: () => this.loading.set(false),
    });
  }

  setPropFilter(status: string): void {
    this.propStatus.set(status);
    this.propPage.set(1);
    this.rejectingId.set(null);
    this.loadProperties();
  }

  goPropPage(page: number): void {
    this.propPage.set(page);
    this.loadProperties();
  }

  propCover(p: AdminProperty): string | null {
    return mediaUrls(p.images)[0] ?? null;
  }

  validateProperty(p: AdminProperty): void {
    this.busyProps.update(l => [...l, p.id]);
    this.svc.moderateProperty(p.id, 'AVAILABLE').subscribe({
      next: () => {
        this.busyProps.update(l => l.filter(id => id !== p.id));
        this.rejectingId.set(null);
        this.toast.show('Annonce validée et mise en ligne.');
        this.loadProperties();
        this.loadRecentProperties();
        this.loadStats();
      },
      error: () => this.busyProps.update(l => l.filter(id => id !== p.id)),
    });
  }

  suspendProperty(p: AdminProperty): void {
    this.busyProps.update(l => [...l, p.id]);
    this.svc.moderateProperty(p.id, 'SUSPENDED', 'Suspendue par la modération').subscribe({
      next: () => {
        this.busyProps.update(l => l.filter(id => id !== p.id));
        this.toast.show('Annonce suspendue.');
        this.loadProperties();
        this.loadRecentProperties();
        this.loadStats();
      },
      error: () => this.busyProps.update(l => l.filter(id => id !== p.id)),
    });
  }

  openReject(p: AdminProperty): void {
    this.rejectingId.set(p.id);
    this.rejectReason = '';
  }

  confirmReject(p: AdminProperty): void {
    const reason = this.rejectReason.trim();
    if (!reason) {
      this.toast.show('Veuillez préciser le motif du rejet.', true);
      return;
    }
    this.busyProps.update(l => [...l, p.id]);
    this.svc.moderateProperty(p.id, 'REJECTED', reason).subscribe({
      next: () => {
        this.busyProps.update(l => l.filter(id => id !== p.id));
        this.rejectingId.set(null);
        this.rejectReason = '';
        this.toast.show('Annonce rejetée et propriétaire notifié.');
        this.loadProperties();
        this.loadRecentProperties();
        this.loadStats();
      },
      error: () => this.busyProps.update(l => l.filter(id => id !== p.id)),
    });
  }

  loadPayments(): void {
    this.loading.set(true);
    this.svc.payments(this.paymentQuery.trim(), this.paymentPage(), this.paymentStatus() || undefined, 15).subscribe({
      next: p => { this.payments.set(p); this.loading.set(false); },
      error: () => {
        this.loading.set(false);
        this.toast.show('Impossible de charger le journal des paiements.', true);
      },
    });
  }

  setPaymentStatusFilter(status: string): void {
    this.paymentStatus.set(status);
    this.paymentPage.set(1);
    this.selectedPayment.set(null);
    this.loadPayments();
  }

  goPaymentPage(page: number): void {
    this.paymentPage.set(page);
    this.selectedPayment.set(null);
    this.loadPayments();
  }

  paymentMethodLabel(method?: string | null): string {
    if (!method) return 'Konnect';
    const labels: Record<string, string> = {
      bank_card: 'Carte bancaire',
      'e-DINAR': 'e-DINAR',
      wallet: 'Wallet Konnect',
      konnect: 'Konnect',
    };
    return labels[method] ?? method;
  }

  inspectPayment(p: Payment): void {
    this.selectedPayment.set(this.selectedPayment()?.id === p.id ? null : p);
  }
}