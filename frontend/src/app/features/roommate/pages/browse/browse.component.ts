import { Router } from '@angular/router';
import { MessagingService } from '../../../messaging/services/messaging.service';
import { DecimalPipe } from '@angular/common';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { RouterLink, RouterLinkActive } from '@angular/router';
import { ToastService } from '../../../../core/toast.service';
import { Ref, RoommateMatch } from '../../../../models';
import { RoommateService } from '../../services/roommate.service';
import { SCHEDULES, initials } from '../../roommate.utils';
import { IconComponent } from '../../../../shared/components/icon/icon.component';

@Component({
  selector: 'app-roommate-browse', standalone: true,
  imports: [DecimalPipe, RouterLink, RouterLinkActive, IconComponent],
  templateUrl: './browse.component.html', styleUrl: './browse.component.css'
})
export class BrowseComponent implements OnInit {
  private api = inject(RoommateService);
  private toast = inject(ToastService);
  private chat = inject(MessagingService);
  private router = inject(Router);
  contacting = signal<number | null>(null);

  readonly schedules = SCHEDULES;
  readonly levels = [1, 2, 3, 4, 5];
  readonly initials = initials;

  hasProfile = signal<boolean | null>(null);
  matches = signal<RoommateMatch[]>([]);
  cities = signal<Ref[]>([]);
  loading = signal(true);

  city = signal<number | undefined>(undefined);
  minScore = signal(0);
  kind = signal<'' | 'ROOM' | 'HOUSE'>('');
  private timer?: ReturnType<typeof setTimeout>;

  target = signal<RoommateMatch | null>(null);
  msg = '';
  sending = signal(false);

  // "room / house" filter is applied in the browser
  visible = computed(() => this.kind()
    ? this.matches().filter(m => m.profile.looking_for === this.kind())
    : this.matches());

  ngOnInit() {
    this.api.cities().subscribe(c => this.cities.set(c));
    this.api.mine().subscribe({
      next: p => { this.hasProfile.set(!!p); if (p) this.load(); else this.loading.set(false); },
      error: () => this.loading.set(false)
    });
  }

  load() {
    this.loading.set(true);
    this.api.search(this.city(), this.minScore()).subscribe({
      next: r => { this.matches.set(r); this.loading.set(false); },
      error: () => this.loading.set(false)
    });
  }

  setCity(v: string) { this.city.set(v ? +v : undefined); this.load(); }
  setScore(v: string) { this.minScore.set(+v); clearTimeout(this.timer); this.timer = setTimeout(() => this.load(), 300); }
  setKind(k: '' | 'ROOM' | 'HOUSE') { this.kind.set(k); }

  cityName(id?: number | null) { return this.cities().find(c => c.id === id)?.name ?? ''; }

  contact(userId: number): void {
  this.contacting.set(userId);
  this.chat.open(userId).subscribe({
    next: c => this.router.navigate(['/messages'], { queryParams: { c: c.id } }),
    error: () => this.contacting.set(null),
  });
}
  send() {
    const m = this.target(); if (!m) return;
    this.sending.set(true);
    this.api.send(m.profile.user_id, this.msg).subscribe({
      next: () => { this.toast.show('Demande envoyée'); this.target.set(null); this.sending.set(false); },
      error: () => this.sending.set(false)
    });
  }
}