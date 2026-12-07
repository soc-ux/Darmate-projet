import { Directive, ElementRef, inject, OnDestroy, OnInit } from '@angular/core';
@Directive({ selector: '[appReveal]', standalone: true })
export class RevealDirective implements OnInit, OnDestroy {
  private el = inject<ElementRef<HTMLElement>>(ElementRef);
  private io?: IntersectionObserver;
  ngOnInit(): void {
    const e = this.el.nativeElement;
    if (matchMedia('(prefers-reduced-motion: reduce)').matches || !('IntersectionObserver' in window)) return;
    e.style.opacity = '0';
    this.io = new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting) return;
      e.style.opacity = '';
      e.animate([{ opacity: 0, transform: 'translateY(26px)' }, { opacity: 1, transform: 'none' }],
        { duration: 700, easing: 'cubic-bezier(.2,.7,.2,1)', delay: Number(e.dataset['delay'] ?? 0), fill: 'backwards' });
      this.io?.disconnect();
    }, { threshold: 0.12 });
    this.io.observe(e);
  }
  ngOnDestroy(): void { this.io?.disconnect(); }
}