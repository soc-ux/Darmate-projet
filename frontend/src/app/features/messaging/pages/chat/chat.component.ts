import { DatePipe } from '@angular/common';
import { Component, computed, ElementRef, inject, OnDestroy, OnInit, signal, ViewChild } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { Subscription } from 'rxjs';
import { AuthService } from '../../../../core/auth.service';
import { ToastService } from '../../../../core/toast.service';
import { ChatAttachment, ChatMessage, Conversation } from '../../../../models';
import { IconComponent } from '../../../../shared/components/icon/icon.component';
import { NotificationService } from '../../../notifications/services/notification.service';
import { MessagingService } from '../../services/messaging.service';
import { RealtimeService } from '../../services/realtime.service';

const ALLOWED_MIMES = new Set(['image/jpeg', 'image/png', 'image/webp', 'application/pdf']);
const MAX_FILE_BYTES = 10 * 1024 * 1024;

@Component({
  selector: 'app-chat',
  standalone: true,
  imports: [ReactiveFormsModule, DatePipe, IconComponent, RouterLink],
  templateUrl: './chat.component.html',
  styleUrl: './chat.component.css',
})
export class ChatComponent implements OnInit, OnDestroy {
  private svc = inject(MessagingService);
  private rt = inject(RealtimeService);
  private notifs = inject(NotificationService);
  private toast = inject(ToastService);
  private route = inject(ActivatedRoute);
  private router = inject(Router);

  @ViewChild('threadBox') private threadBox?: ElementRef<HTMLDivElement>;

  me = inject(AuthService).user;
  conversations = signal<Conversation[]>([]);
  messages = signal<ChatMessage[]>([]);
  current = signal<number | null>(null);
  uploading = signal(false);
  blobUrls = signal<Record<number, string>>({});

  activeConversation = computed(() =>
    this.conversations().find((c) => c.id === this.current()) ?? null,
  );

  form = inject(FormBuilder).nonNullable.group({ body: ['', Validators.required] });
  private sub = new Subscription();

  ngOnInit(): void {
    this.rt.connect();
    this.sub.add(
      this.rt.events.subscribe((raw) => {
        const ev = raw as { type?: string; conversation_id?: number };
        this.refresh();
        this.notifs.refreshUnread();
        if (ev.conversation_id && ev.conversation_id !== this.current()) return;
        if (ev.type === 'read') {
          this.loadMessages(false, false);
        } else if (ev.type === 'message') {
          this.loadMessages(true, this.isNearBottom());
        }
      }),
    );
    this.sub.add(
      this.route.paramMap.subscribe((p) => {
        const id = Number(p.get('id')) || null;
        if (id && id !== this.current()) {
          this.current.set(id);
          this.loadMessages(true, true);
        }
      }),
    );
    this.sub.add(
      this.route.queryParamMap.subscribe((p) => {
        const c = Number(p.get('c')) || Number(this.route.snapshot.paramMap.get('id')) || null;
        if (c !== this.current()) {
          this.current.set(c);
          if (c) this.loadMessages(true, true);
        }
      }),
    );
    this.refresh();
  }

  ngOnDestroy(): void {
    this.sub.unsubscribe();
    for (const url of Object.values(this.blobUrls())) {
      URL.revokeObjectURL(url);
    }
  }

  refresh(): void {
    this.svc.list().subscribe((c) => {
      const activeId = this.current();
      this.conversations.set(
        c.map((conv) => (conv.id === activeId && conv.unread_count ? { ...conv, unread_count: 0 } : conv)),
      );
    });
  }

  open(id: number): void {
    this.conversations.update((list) =>
      list.map((c) => (c.id === id ? { ...c, unread_count: 0 } : c)),
    );
    this.router.navigate(['/messages'], { queryParams: { c: id } });
  }

  private loadMessages(markAsRead = true, forceScroll = true): void {
    const id = this.current();
    if (!id) return;
    if (markAsRead) {
      this.conversations.update((list) =>
        list.map((c) => (c.id === id ? { ...c, unread_count: 0 } : c)),
      );
    }
    const shouldScroll = forceScroll || this.isNearBottom();
    this.svc.messages(id).subscribe((m) => {
      const sorted = [...m].sort((a, b) => a.id - b.id);
      this.messages.set(sorted);
      this.preloadImageAttachments(sorted);
      if (shouldScroll) this.scrollToBottom();
      if (markAsRead) {
        this.svc.markRead(id).subscribe(() => {
          this.refresh();
          this.notifs.refreshUnread();
        });
      }
    });
  }

  private preloadImageAttachments(msgs: ChatMessage[]): void {
    const cached = this.blobUrls();
    for (const m of msgs) {
      for (const att of m.attachments ?? []) {
        if (att.mime_type.startsWith('image/') && !cached[att.id]) {
          this.svc.downloadAttachment(att.id).subscribe({
            next: (blob) => {
              const keepAtBottom = this.isNearBottom(160);
              const objUrl = URL.createObjectURL(blob);
              this.blobUrls.update((map) => ({ ...map, [att.id]: objUrl }));
              if (keepAtBottom) this.scrollToBottom();
            },
          });
        }
      }
    }
  }

  private isNearBottom(threshold = 120): boolean {
    const el = this.threadBox?.nativeElement;
    if (!el) return true;
    return el.scrollHeight - el.scrollTop - el.clientHeight <= threshold;
  }

  private scrollToBottom(): void {
    setTimeout(() => {
      const el = this.threadBox?.nativeElement;
      if (el) el.scrollTop = el.scrollHeight;
    }, 30);
  }

  send(): void {
    const id = this.current();
    if (!id || this.form.invalid) return;
    const body = this.form.getRawValue().body.trim();
    if (!body) return;
    this.svc.send(id, body).subscribe(() => {
      this.form.reset();
      this.loadMessages();
      this.refresh();
    });
  }

  attach(e: Event): void {
    const input = e.target as HTMLInputElement;
    const id = this.current();
    const f = input.files?.[0];
    input.value = '';
    if (!id || !f) return;

    if (!ALLOWED_MIMES.has(f.type)) {
      this.toast.show('Format non autorisé. Utilisez JPG, PNG, WebP ou PDF.', true);
      return;
    }
    if (f.size === 0 || f.size > MAX_FILE_BYTES) {
      this.toast.show('Fichier vide ou trop volumineux (max 10 Mo).', true);
      return;
    }

    this.uploading.set(true);
    this.svc.attach(id, f).subscribe({
      next: () => {
        this.uploading.set(false);
        this.loadMessages();
        this.refresh();
      },
      error: () => {
        this.uploading.set(false);
      },
    });
  }

  downloadAttachment(att: ChatAttachment): void {
    this.svc.downloadAttachment(att.id).subscribe({
      next: (blob) => {
        const objUrl = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = objUrl;
        a.download = att.original_name || 'fichier';
        a.click();
        setTimeout(() => URL.revokeObjectURL(objUrl), 1000);
      },
      error: () => this.toast.show('Impossible de télécharger cette pièce jointe.', true),
    });
  }

  isImage(att: ChatAttachment): boolean {
    return att.mime_type.startsWith('image/');
  }

  initials(title?: string): string {
    const parts = (title || 'C').trim().split(/\s+/).filter(Boolean);
    return (parts.length > 1 ? parts[0][0] + parts[1][0] : (parts[0]?.slice(0, 2) ?? 'C')).toUpperCase();
  }

  lastPreview(c: Conversation): string {
    const lm = c.last_message;
    if (!lm) return 'Nouvelle discussion';
    const prefix = lm.sender_id === this.me()?.id ? 'Vous : ' : '';
    if (lm.body) return prefix + lm.body;
    const att = lm.attachments?.[0];
    if (att) return prefix + (att.mime_type.startsWith('image/') ? '📷 Photo' : `📎 ${att.original_name}`);
    return prefix + 'Message';
  }
}
