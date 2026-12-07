// import { Component, inject, signal } from '@angular/core';
// import { Router, RouterLink, RouterLinkActive } from '@angular/router';
// import { AuthService } from '../../core/auth.service';
// import { IconComponent } from '../../shared/components/icon/icon.component';

// @Component({
//   selector: 'app-header',
//   standalone: true,
//   imports: [RouterLink, RouterLinkActive, IconComponent],
//   templateUrl: './header.component.html',
//   styleUrl: './header.component.css'
// })
// export class HeaderComponent {
//   open = signal(false);
//   auth = inject(AuthService);
//   private router = inject(Router);

//   initial(): string {
//     return this.auth.user()?.email?.[0]?.toUpperCase() ?? '?';
//   }

//   // ✅ Actions conditionnelles
//   goToProperties(event?: Event): void {
//     if (event) event.preventDefault();
//     if (this.auth.isLoggedIn()) {
//       this.router.navigate(['/properties']);
//     } else {
//       this.router.navigate(['/auth/register']);
//     }
//   }

//   goToPublish(event?: Event): void {
//     if (event) event.preventDefault();
//     if (this.auth.isLoggedIn()) {
//       this.router.navigate(['/properties/new']);
//     } else {
//       this.router.navigate(['/auth/register']);
//     }
//   }

//   scrollToSection(event: Event, id: string): void {
//     event.preventDefault();
//     this.open.set(false);

//     const element = document.getElementById(id);
//     if (element) {
//       const top = element.getBoundingClientRect().top + window.scrollY - 100;
//       window.scrollTo({ top, behavior: 'smooth' });
//       return;
//     }

//     this.router.navigate(['/']).then(() => {
//       setTimeout(() => {
//         const el = document.getElementById(id);
//         if (el) {
//           const top = el.getBoundingClientRect().top + window.scrollY - 100;
//           window.scrollTo({ top, behavior: 'smooth' });
//         }
//       }, 150);
//     });
//   }
//   userMenuOpen = signal(false);

// toggleUserMenu(): void {
//   this.userMenuOpen.update(value => !value);
// }

// closeAll(): void {
//   this.open.set(false);
//   this.userMenuOpen.set(false);
// }
// }



import { Component, ElementRef, HostListener, effect, inject, signal, untracked } from '@angular/core';
import { RouterLink, RouterLinkActive ,Router} from '@angular/router';
import { AuthService } from '../../core/auth.service';
import { NotificationService } from '../../features/notifications/services/notification.service';
import { IconComponent } from '../../shared/components/icon/icon.component';
@Component({ selector: 'app-header', standalone: true, imports: [RouterLink, RouterLinkActive, IconComponent], templateUrl: './header.component.html', styleUrl: './header.component.css' })
export class HeaderComponent {
  auth = inject(AuthService);
  private notifs = inject(NotificationService);
  private host = inject<ElementRef<HTMLElement>>(ElementRef);
  open = signal(false); userMenuOpen = signal(false); unread = signal(0);
  private router = inject(Router);

  constructor() {
    effect(() => {
      const logged = this.auth.isLoggedIn();
      untracked(() => logged
        ? this.notifs.list(true).subscribe({ next: r => this.unread.set(r.unread_count), error: () => this.unread.set(0) })
        : this.unread.set(0));
    });
  }
  initial(): string { const u = this.auth.user(); return (u?.first_name ?? u?.email ?? '?').charAt(0).toUpperCase(); }
  toggleUserMenu(): void { this.userMenuOpen.set(!this.userMenuOpen()); }
  closeAll(): void { this.open.set(false); this.userMenuOpen.set(false); }
  logout(): void { this.closeAll(); this.auth.logout(); }
  @HostListener('document:click', ['$event']) onDocClick(e: Event): void {
    if (!this.host.nativeElement.querySelector('.user')?.contains(e.target as Node)) this.userMenuOpen.set(false);
  }
  @HostListener('document:keydown.escape') onEsc(): void { this.closeAll(); }
  
  scrollToSection(event: Event, id: string): void {
    event.preventDefault();
    this.open.set(false);

    const element = document.getElementById(id);
    if (element) {
      const top = element.getBoundingClientRect().top + window.scrollY - 100;
      window.scrollTo({ top, behavior: 'smooth' });
      return;
    }

    this.router.navigate(['/']).then(() => {
      setTimeout(() => {
        const el = document.getElementById(id);
        if (el) {
          const top = el.getBoundingClientRect().top + window.scrollY - 100;
          window.scrollTo({ top, behavior: 'smooth' });
        }
      }, 150);
    });
  }
}