import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { RouterLink } from '@angular/router';

import { AuthService } from '../../../../core/auth.service';
import { ToastService } from '../../../../core/toast.service';
import { Slot, Visit } from '../../../../models';
import { IconComponent } from '../../../../shared/components/icon/icon.component';
import { StatusLabelPipe } from '../../../../shared/pipes/status-label.pipe';
import { VisitService } from '../../services/visit.service';

@Component({
  selector: 'app-visit-list',
  standalone: true,
  imports: [RouterLink, ReactiveFormsModule, IconComponent, StatusLabelPipe],
  templateUrl: './visit-list.component.html',
  styleUrl: './visit-list.component.css',
})
export class VisitListComponent implements OnInit {
  private svc = inject(VisitService);
  private toast = inject(ToastService);
  private fb = inject(FormBuilder);
  auth = inject(AuthService);

  items = signal<Visit[]>([]);
  loading = signal(true);
  loadError = signal('');
  busy = signal<number[]>([]);
  filter = signal('');
  proposingFor = signal<number | null>(null);
  rejectingFor = signal<number | null>(null);
  rebookingFor = signal<number | null>(null);
  skeletons = [1, 2, 3];

  nowLocal = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 16);

  slotForm = this.fb.nonNullable.group({
    starts_at: ['', Validators.required],
    ends_at: ['', Validators.required],
  });

  rejectForm = this.fb.nonNullable.group({
    reason: ['', [Validators.required, Validators.minLength(3), Validators.maxLength(500)]],
  });

  rebookForm = this.fb.nonNullable.group({
    starts_at: ['', Validators.required],
    ends_at: ['', Validators.required],
    note: [''],
  });

  myId = computed(() => this.auth.user()?.id ?? 0);
  proposedCount = computed(() => this.items().filter((v) => v.status === 'PROPOSED').length);
  acceptedCount = computed(() => this.items().filter((v) => v.status === 'ACCEPTED').length);
  rejectedCount = computed(() => this.items().filter((v) => v.status === 'REJECTED').length);
  cancelledCount = computed(() => this.items().filter((v) => v.status === 'CANCELLED').length);
  visible = computed(() => this.items().filter((v) => !this.filter() || v.status === this.filter()));

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.loading.set(true);
    this.loadError.set('');
    this.svc.calendar(undefined, undefined, true).subscribe({
      next: (rows) => {
        this.items.set(rows);
        this.loading.set(false);
      },
      error: () => {
        this.loadError.set('Impossible de charger les demandes de visite.');
        this.loading.set(false);
      },
    });
  }

  isRequester(v: Visit): boolean {
    return v.requester_id === this.myId();
  }

  rejectionReason(v: Visit): string | null {
    const note = v.note || '';
    const m = note.match(/(?:^|\n)Motif du refus\s*:\s*(.+)$/s);
    return m ? m[1].trim() : null;
  }

  userNote(v: Visit): string | null {
    const note = v.note || '';
    const cleaned = note.replace(/(?:^|\n)Motif du refus\s*:\s*.+$/s, '').trim();
    return cleaned || null;
  }

  canAcceptSlot(v: Visit, s: Slot): boolean {
    if (v.status !== 'PROPOSED') return false;
    if (s.proposed_by_id === this.myId()) return false;
    return this.parseUtc(s.starts_at).getTime() > Date.now();
  }

  isPast(s: Slot): boolean {
    return this.parseUtc(s.starts_at).getTime() <= Date.now();
  }

  formatSlot(s: Slot): string {
    const start = this.parseUtc(s.starts_at);
    const end = this.parseUtc(s.ends_at);
    const date = start.toLocaleDateString('fr-FR', { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' });
    const t1 = start.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
    const t2 = end.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
    return `${date} · ${t1} – ${t2}`;
  }

  respond(v: Visit, action: 'accept' | 'reject' | 'cancel', slotId?: number, reason?: string): void {
    if (this.busy().includes(v.id)) return;
    this.busy.update((l) => [...l, v.id]);
    this.svc.respond(v.id, action, slotId, reason).subscribe({
      next: (updated) => {
        this.busy.update((l) => l.filter((id) => id !== v.id));
        this.rejectingFor.set(null);
        this.proposingFor.set(null);
        this.items.update((list) => list.map((x) => (x.id === v.id ? updated : x)));
        if (action === 'cancel') {
          this.toast.show('Visite annulée.');
        } else {
          this.toast.show(action === 'accept' ? 'Créneau confirmé.' : 'Visite refusée avec motif.');
        }
      },
      error: () => {
        this.busy.update((l) => l.filter((id) => id !== v.id));
      },
    });
  }

  togglePropose(v: Visit): void {
    this.rejectingFor.set(null);
    if (this.proposingFor() === v.id) {
      this.proposingFor.set(null);
      return;
    }
    this.slotForm.reset();
    this.proposingFor.set(v.id);
  }

  toggleReject(v: Visit): void {
    this.proposingFor.set(null);
    if (this.rejectingFor() === v.id) {
      this.rejectingFor.set(null);
      return;
    }
    this.rejectForm.reset();
    this.rejectingFor.set(v.id);
  }

  submitReject(v: Visit): void {
    if (this.rejectForm.invalid) {
      this.rejectForm.markAllAsTouched();
      return;
    }
    const reason = this.rejectForm.getRawValue().reason.trim();
    this.respond(v, 'reject', undefined, reason);
  }

  toggleRebook(v: Visit): void {
    if (this.rebookingFor() === v.id) {
      this.rebookingFor.set(null);
      return;
    }
    this.rebookForm.reset();
    this.rebookingFor.set(v.id);
  }

  submitRebook(v: Visit): void {
    if (!v.property_id) return;
    if (this.rebookForm.invalid) {
      this.rebookForm.markAllAsTouched();
      return;
    }
    const raw = this.rebookForm.getRawValue();
    const start = new Date(raw.starts_at);
    const end = new Date(raw.ends_at);
    if (end <= start) {
      this.toast.show('L’heure de fin doit être après le début.', true);
      return;
    }
    this.busy.update((l) => [...l, v.id]);
    this.svc
      .request({
        property_id: v.property_id,
        slots: [{ starts_at: start.toISOString(), ends_at: end.toISOString() }],
        note: raw.note.trim() || null,
        rental_request_id: null,
      })
      .subscribe({
        next: (created) => {
          this.busy.update((l) => l.filter((id) => id !== v.id));
          this.rebookingFor.set(null);
          this.items.update((list) => [created, ...list]);
          this.toast.show('Nouveau créneau réservé !');
        },
        error: () => {
          this.busy.update((l) => l.filter((id) => id !== v.id));
        },
      });
  }

  submitSlot(v: Visit): void {
    if (this.slotForm.invalid) {
      this.slotForm.markAllAsTouched();
      return;
    }
    const raw = this.slotForm.getRawValue();
    const start = new Date(raw.starts_at);
    const end = new Date(raw.ends_at);
    if (end <= start) {
      this.toast.show('L’heure de fin doit être après le début.', true);
      return;
    }
    this.busy.update((l) => [...l, v.id]);
    this.svc.proposeSlots(v.id, [{ starts_at: start.toISOString(), ends_at: end.toISOString() }]).subscribe({
      next: (updated) => {
        this.busy.update((l) => l.filter((id) => id !== v.id));
        this.proposingFor.set(null);
        this.items.update((list) => list.map((x) => (x.id === v.id ? updated : x)));
        this.toast.show('Nouveau créneau envoyé.');
      },
      error: () => {
        this.busy.update((l) => l.filter((id) => id !== v.id));
      },
    });
  }

  private parseUtc(iso: string): Date {
    return new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : `${iso}Z`);
  }
}
