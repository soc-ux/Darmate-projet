// import { Component, inject } from '@angular/core';
// import { RouterLink } from '@angular/router';
// import { AuthService } from '../../core/auth.service';
// import { IconComponent } from '../../shared/components/icon/icon.component';
// @Component({ selector: 'app-footer', standalone: true, imports: [RouterLink, IconComponent], templateUrl: './footer.component.html', styleUrl: './footer.component.css' })
// export class FooterComponent { year = new Date().getFullYear(); auth = inject(AuthService); }

import { Component, inject } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { AuthService } from '../../core/auth.service';
import { IconComponent } from '../../shared/components/icon/icon.component';

@Component({
  selector: 'app-footer',
  standalone: true,
  imports: [RouterLink, IconComponent],
  templateUrl: './footer.component.html',
  styleUrl: './footer.component.css'
})
export class FooterComponent {
  year = new Date().getFullYear();
  auth = inject(AuthService);
  
 
  private router = inject(Router);


  scrollToSection(event: Event, id: string): void {
    event.preventDefault();

    const element = document.getElementById(id);
    if (element) {
      // On est sur la Home : la section existe → scroll fluide
      const offset = 100; // compense la hauteur de la navbar sticky
      const top = element.getBoundingClientRect().top + window.scrollY - offset;
      window.scrollTo({ top, behavior: 'smooth' });
      return;
    }

    // On est sur une autre page : on redirige vers la Home puis on scrolle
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