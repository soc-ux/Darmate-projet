import { Component, OnDestroy, OnInit, computed, inject, input, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router } from '@angular/router';
import { concatMap, from, switchMap, toArray } from 'rxjs';
import { IMAGE_RULES, validateImages } from '../../../../core/image-validation';
import { ReferenceService } from '../../../../core/reference.service';
import { ToastService } from '../../../../core/toast.service';
import { Img, PropertyPayload, Ref } from '../../../../models';
import { PropertyService } from '../../services/property.service';

@Component({ selector: 'app-property-form', standalone: true, imports: [ReactiveFormsModule], templateUrl: './property-form.component.html', styleUrl: './property-form.component.css' })
export class PropertyFormComponent implements OnInit, OnDestroy {
  id = input<string>();
  private svc = inject(PropertyService); private ref = inject(ReferenceService); private router = inject(Router); private toast = inject(ToastService);
  cities = signal<Ref[]>([]); categories = signal<Ref[]>([]); files = signal<File[]>([]);

  readonly max = IMAGE_RULES.maxFiles;
  existing = signal<Img[]>([]);                       // photos déjà enregistrées (mode édition)
  errors = signal<string[]>([]);
  totalImages = computed(() => this.existing().length + this.files().length);
  private urls = new Map<File, string>();

  form = inject(FormBuilder).nonNullable.group({
    title: ['', Validators.required], description: ['', Validators.required], price: [0, [Validators.required, Validators.min(1)]],
    rooms: [1, Validators.min(1)], surface_m2: [null as number | null], city_id: [0, Validators.min(1)], category_id: [0, Validators.min(1)],
    address: '', conditions: '', available_from: '', coliving_allowed: false, max_roommates: 1,
  });

  ngOnInit(): void {
    this.ref.cities().subscribe(c => this.cities.set(c)); this.ref.categories().subscribe(c => this.categories.set(c));
    const id = this.id();
    if (id) this.svc.get(+id).subscribe(p => {
      this.form.patchValue({
        title: p.title, description: p.description ?? '', price: p.price, rooms: p.rooms ?? 1, surface_m2: p.surface_m2 ?? null,
        city_id: (p as unknown as { city_id?: number }).city_id ?? 0,
        category_id: (p as unknown as { category_id?: number }).category_id ?? 0,
        address: p.address ?? '', conditions: p.conditions ?? '', available_from: p.available_from ?? '',
        coliving_allowed: !!p.coliving_allowed, max_roommates: p.max_roommates ?? 1,
      });
      this.existing.set(p.images ?? []);
    });
  }

  ngOnDestroy(): void { this.urls.forEach(u => URL.revokeObjectURL(u)); }

  preview(f: File): string {
    let u = this.urls.get(f);
    if (!u) { u = URL.createObjectURL(f); this.urls.set(f, u); }
    return u;
  }

  async pick(e: Event): Promise<void> {
    const input = e.target as HTMLInputElement;
    const picked = Array.from(input.files ?? []);
    input.value = '';                                  // permet de re-choisir le même fichier
    const { accepted, errors } = await validateImages(picked, this.totalImages());
    this.errors.set(errors);
    this.files.update(list => [...list, ...accepted]);
  }

  removeNew(i: number): void {
    this.files.update(list => list.filter((_, k) => k !== i));
    this.errors.set([]);
  }

  removeExisting(img: Img): void {
    const id = this.id();
    if (!id) return;
    this.svc.removeImage(+id, img.id).subscribe(() => {
      this.existing.update(list => list.filter(x => x.id !== img.id));
      this.errors.set([]);
    });
  }

  submit(submitForReview = true): void {
    if (this.form.invalid) { this.form.markAllAsTouched(); this.toast.show('Complétez les champs obligatoires (ville et type compris).', true); return; }
    if (this.totalImages() > this.max) { this.toast.show(`Maximum ${this.max} photos par annonce.`, true); return; }
    const v = this.form.getRawValue();
    const body: PropertyPayload = {
      ...v, city_id: +v.city_id, category_id: +v.category_id,
      available_from: v.available_from || null, max_roommates: v.coliving_allowed ? v.max_roommates : 1,
      submit_for_review: !this.id() && submitForReview,
    };
    const id = this.id();
    (id ? this.svc.update(+id, body) : this.svc.create(body)).pipe(
      switchMap(p => {
        const up = from(this.files()).pipe(concatMap(f => this.svc.addImage(p.id, f)), toArray());
        if (id && submitForReview) {
          return up.pipe(switchMap(() => this.svc.setStatus(p.id, 'PENDING')));
        }
        return up;
      }),
    ).subscribe(() => {
      this.toast.show(submitForReview ? 'Annonce soumise pour validation.' : 'Annonce enregistrée.');
      this.router.navigate(['/properties/mine']);
    });
  }
}