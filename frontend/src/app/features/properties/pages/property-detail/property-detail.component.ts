import { DatePipe } from '@angular/common';
import { Component, computed, inject, OnInit, input, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { AuthService } from '../../../../core/auth.service';
import { ToastService } from '../../../../core/toast.service';
import { Conversation, Group, PropertyDetail, PropertyStats, RentalRequest, ReviewList } from '../../../../models';
import { IconComponent } from '../../../../shared/components/icon/icon.component';
import { mediaUrls } from '../../../../shared/media-url';
import { GroupService } from '../../../groups/services/group.service';
import { MessagingService } from '../../../messaging/services/messaging.service';
import { RentalService } from '../../../rental-requests/services/rental.service';
import { VisitService } from '../../../visits/services/visit.service';
import { PropertyService } from '../../services/property.service';

@Component({
  selector: 'app-property-detail',
  standalone: true,
  imports: [ReactiveFormsModule, RouterLink, IconComponent, DatePipe],
  templateUrl: './property-detail.component.html',
  styleUrl: './property-detail.component.css',
})
export class PropertyDetailComponent implements OnInit {
  id = input.required<string>();
  auth = inject(AuthService);
  private svc = inject(PropertyService);
  private rentals = inject(RentalService);
  private visits = inject(VisitService);
  private chat = inject(MessagingService);
  private groupsSvc = inject(GroupService);
  private router = inject(Router);
  private toast = inject(ToastService);

  property = signal<PropertyDetail | null>(null);
  reviews = signal<ReviewList | null>(null);
  ownerStats = signal<PropertyStats | null>(null);
  existingRental = signal<RentalRequest | null>(null);
  myGroups = signal<Group[]>([]);
  conversations = signal<Conversation[]>([]);
  shareOpen = signal(false);
  sharing = signal(false);
  sendingRent = signal(false);

  sel = signal(0);
  tab = signal<'rent' | 'visit'>('rent');
  sentRent = signal(false);
  sentVisit = signal(false);
  gallery = computed(() => mediaUrls(this.property()?.images));
  stars = [1, 2, 3, 4, 5];
  today = new Date().toISOString().slice(0, 10);
  nowLocal = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  rentalForm = inject(FormBuilder).nonNullable.group({
    message: ['', [Validators.required, Validators.minLength(10)]],
    desired_move_in: '',
    group_id: [null as number | null],
  });
  visitForm = inject(FormBuilder).nonNullable.group({
    starts_at: ['', Validators.required],
    ends_at: ['', Validators.required],
    note: '',
  });

  ngOnInit(): void {
    const n = Number(this.id());
    this.svc.get(n).subscribe((p) => {
      this.property.set(p);
      if (this.isOwnerView(p)) {
        this.svc.stats(n).subscribe((s) => this.ownerStats.set(s));
      } else if (this.canAct(p)) {
        this.loadExistingRental(n);
        if (this.coliving(p)) {
          this.groupsSvc.mine().subscribe({ next: (gs) => this.myGroups.set(gs), error: () => { /* ignore */ } });
        }
      }
    });
    this.svc.reviews(n).subscribe((r) => this.reviews.set(r));
  }

  private loadExistingRental(propertyId: number): void {
    this.rentals.list('sent').subscribe({
      next: (list) => {
        const active = list.find(
          (r) =>
            (r.property_id ?? r.property?.id) === propertyId &&
            (r.status === 'PENDING' || r.status === 'ACCEPTED' || r.status === 'CONFIRMED'),
        );
        this.existingRental.set(active ?? null);
      },
      error: () => {
        // Ignorer silencieusement si non disponible
      },
    });
  }

  coliving(p: PropertyDetail): boolean {
    return (p.coliving_allowed ?? p.coliving) === true;
  }

  isOwnerView(p: PropertyDetail): boolean {
    return this.auth.isOwner() && p.owner_id === this.auth.user()?.id;
  }

  // Seul un chercheur peut louer, visiter ou contacter, et jamais pour sa propre annonce
  canAct(p: PropertyDetail): boolean {
    return this.auth.isSeeker() && p.owner_id !== this.auth.user()?.id;
  }

  move(d: number): void {
    const n = this.gallery().length;
    this.sel.set((this.sel() + d + n) % n);
  }

  private needLogin(): boolean {
    if (this.auth.isLoggedIn()) return false;
    this.router.navigate(['/auth/login']);
    return true;
  }

  private notAllowed(): boolean {
    const p = this.property();
    if (p && this.canAct(p)) return false;
    this.toast.show('Cette action est réservée aux chercheurs de logement.', true);
    return true;
  }

  requestRental(): void {
    if (this.needLogin() || this.notAllowed() || this.sendingRent()) return;
    if (this.rentalForm.invalid) {
      this.rentalForm.markAllAsTouched();
      return;
    }
    const propertyId = Number(this.id());
    const v = this.rentalForm.getRawValue();
    this.sendingRent.set(true);
    this.rentals
      .create({
        property_id: propertyId,
        message: v.message,
        desired_move_in: v.desired_move_in || null,
        group_id: v.group_id ? Number(v.group_id) : null,
      })
      .subscribe({
        next: (created) => {
          this.sendingRent.set(false);
          this.existingRental.set(created);
          this.sentRent.set(true);
          this.rentalForm.reset();
        },
        error: (err) => {
          this.sendingRent.set(false);
          if (err?.status === 409) {
            this.loadExistingRental(propertyId);
          }
        },
      });
  }

  requestVisit(): void {
    if (this.needLogin() || this.notAllowed()) return;
    if (this.visitForm.invalid) {
      this.visitForm.markAllAsTouched();
      return;
    }
    const v = this.visitForm.getRawValue();
    if (new Date(v.ends_at) <= new Date(v.starts_at)) {
      this.toast.show('L’heure de fin doit être après le début.', true);
      return;
    }
    this.visits
      .request({
        property_id: Number(this.id()),
        slots: [
          {
            starts_at: new Date(v.starts_at).toISOString(),
            ends_at: new Date(v.ends_at).toISOString(),
          },
        ],
        note: v.note || null,
        rental_request_id: null,
      })
      .subscribe({
        next: () => {
          this.sentVisit.set(true);
          this.visitForm.reset();
        },
        error: () => {
          // Géré par errorInterceptor
        },
      });
  }

  contact(): void {
    const owner = this.property()?.owner_id;
    if (this.needLogin() || this.notAllowed() || !owner) return;
    this.chat
      .open(owner)
      .subscribe((c) => this.router.navigate(['/messages'], { queryParams: { c: c.id } }));
  }

  toggleShare(): void {
    if (this.needLogin() || this.notAllowed()) return;
    const next = !this.shareOpen();
    this.shareOpen.set(next);
    if (next) {
      const ownerId = this.property()?.owner_id;
      this.chat.list({ shareableOnly: true, excludeUserId: ownerId }).subscribe({
        next: (list) =>
          this.conversations.set(
            list.filter((c) => c.type === 'GROUP' || !ownerId || !(c.member_ids ?? []).includes(ownerId)),
          ),
        error: () => { /* ignore */ },
      });
    }
  }

  shareInChat(convId: number): void {
    const p = this.property();
    if (!p || this.sharing()) return;
    this.sharing.set(true);
    this.chat.send(convId, `Je te partage ce logement : ${p.title} (${p.price} DT/mois)`, p.id).subscribe({
      next: () => {
        this.sharing.set(false);
        this.shareOpen.set(false);
        this.toast.show('Logement partagé dans la discussion !');
        this.router.navigate(['/messages'], { queryParams: { c: convId } });
      },
      error: () => this.sharing.set(false),
    });
  }
}
