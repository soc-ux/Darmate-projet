import { Routes } from '@angular/router';

export const VISIT_ROUTES: Routes = [
  { path: '', loadComponent: () => import('./pages/visit-list/visit-list.component').then(m => m.VisitListComponent) },
];
