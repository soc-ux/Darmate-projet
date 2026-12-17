import { Component, computed, inject, OnInit, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router, RouterLink, RouterLinkActive } from '@angular/router';

import { AuthService } from '../../../../core/auth.service';
import { ToastService } from '../../../../core/toast.service';
import { Group, Invitation, RoommateMatch } from '../../../../models';
import { IconComponent } from '../../../../shared/components/icon/icon.component';
import { GroupService } from '../../../groups/services/group.service';
import { RoommateService } from '../../services/roommate.service';

@Component({
  selector: 'app-roommate-groups',
  standalone: true,
  imports: [RouterLink, RouterLinkActive, ReactiveFormsModule, IconComponent],
  templateUrl: './groups.component.html',
  styleUrl: './groups.component.css',
})
export class GroupsComponent implements OnInit {
  private svc = inject(GroupService);
  private roommates = inject(RoommateService);
  private toast = inject(ToastService);
  private router = inject(Router);
  private fb = inject(FormBuilder);
  auth = inject(AuthService);

  groups = signal<Group[]>([]);
  invitations = signal<Invitation[]>([]);
  candidates = signal<RoommateMatch[]>([]);
  loading = signal(true);
  busy = signal(false);

  form = this.fb.nonNullable.group({
    name: ['', [Validators.required, Validators.minLength(2), Validators.maxLength(100)]],
    max_members: [4, [Validators.required, Validators.min(2), Validators.max(10)]],
  });

  inviteTargets = signal<Record<number, string>>({});

  myId = computed(() => this.auth.user()?.id ?? 0);
  pendingInvitations = computed(() => this.invitations().filter((i) => i.status === 'PENDING'));

  ngOnInit(): void {
    this.load();
    this.roommates.search(undefined, 0).subscribe({
      next: (rows) => this.candidates.set(rows),
      error: () => { /* profil colocation non requis pour gérer les groupes */ },
    });
  }

  load(): void {
    this.loading.set(true);
    this.svc.mine().subscribe({
      next: (g) => {
        this.groups.set(g);
        this.loading.set(false);
      },
      error: () => this.loading.set(false),
    });
    this.svc.invitations().subscribe({
      next: (inv) => this.invitations.set(inv),
      error: () => { /* ignore */ },
    });
  }

  createGroup(): void {
    if (this.form.invalid || this.busy()) {
      this.form.markAllAsTouched();
      return;
    }
    const { name, max_members } = this.form.getRawValue();
    this.busy.set(true);
    this.svc.create(name.trim(), Number(max_members)).subscribe({
      next: (created) => {
        this.busy.set(false);
        this.form.reset({ name: '', max_members: 4 });
        this.groups.update((list) => [created, ...list]);
        this.toast.show('Groupe créé avec son chat de discussion.');
      },
      error: () => this.busy.set(false),
    });
  }

  respondInvitation(inv: Invitation, accept: boolean): void {
    if (this.busy()) return;
    this.busy.set(true);
    this.svc.respond(inv.id, accept).subscribe({
      next: () => {
        this.busy.set(false);
        this.toast.show(accept ? 'Vous avez rejoint le groupe.' : 'Invitation refusée.');
        this.load();
      },
      error: () => this.busy.set(false),
    });
  }

  setInviteTarget(groupId: number, userId: string): void {
    this.inviteTargets.update((m) => ({ ...m, [groupId]: userId }));
  }

  sendInvite(g: Group): void {
    const uid = Number(this.inviteTargets()[g.id] || 0);
    if (!uid || this.busy()) return;
    this.busy.set(true);
    this.svc.invite(g.id, uid).subscribe({
      next: () => {
        this.busy.set(false);
        this.inviteTargets.update((m) => ({ ...m, [g.id]: '' }));
        this.toast.show('Invitation envoyée.');
      },
      error: () => this.busy.set(false),
    });
  }

  isGroupAdmin(g: Group): boolean {
    return g.members?.some((m) => m.user_id === this.myId() && m.role === 'ADMIN') ?? g.creator_id === this.myId();
  }

  availableCandidates(g: Group): RoommateMatch[] {
    const memberIds = new Set((g.members ?? []).map((m) => m.user_id));
    return this.candidates().filter((c) => !memberIds.has(c.profile.user_id));
  }

  openChat(g: Group): void {
    if (g.conversation_id) {
      this.router.navigate(['/messages'], { queryParams: { c: g.conversation_id } });
    }
  }

  leaveGroup(g: Group): void {
    if (this.busy()) return;
    this.busy.set(true);
    this.svc.removeMember(g.id, this.myId()).subscribe({
      next: () => {
        this.busy.set(false);
        this.groups.update((list) => list.filter((x) => x.id !== g.id));
        this.toast.show('Vous avez quitté le groupe.');
      },
      error: () => this.busy.set(false),
    });
  }

  deleteGroup(g: Group): void {
    if (this.busy()) return;
    this.busy.set(true);
    this.svc.remove(g.id).subscribe({
      next: () => {
        this.busy.set(false);
        this.groups.update((list) => list.filter((x) => x.id !== g.id));
        this.toast.show('Groupe supprimé.');
      },
      error: () => this.busy.set(false),
    });
  }
}
