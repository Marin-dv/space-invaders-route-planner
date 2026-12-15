import { HttpClient } from '@angular/common/http';
import { Injectable, effect, inject, signal, untracked } from '@angular/core';
import { Observable, map, throwError } from 'rxjs';
import { AuthService } from './auth.service';

const USERS_API_URL = 'http://localhost:3202';

type Account = { invaders_found?: string[] };

/**
 * Space Invaders the signed-in user has already found, as stored on their account (users service, MongoDB).
 * Nothing is kept in the browser: the list is loaded from the database when a user is signed in,
 * and is empty otherwise. calculItinéraire reads the same list to leave them out of the routes.
 */
@Injectable({ providedIn: 'root' })
export class FoundInvadersService {
  private readonly http = inject(HttpClient);
  private readonly auth = inject(AuthService);

  readonly found = signal<ReadonlySet<string>>(new Set());

  constructor() {
    effect(() => {
      const user = this.auth.currentUser();
      untracked(() => {
        if (user) {
          this.loadFromAccount(user);
        } else {
          this.found.set(new Set());
        }
      });
    });
  }

  markFound(id: string): Observable<void> {
    return this.updateAccount({ invaders_found: [id] });
  }

  private loadFromAccount(user: string): void {
    this.http.get<Account>(`${USERS_API_URL}/account/${encodeURIComponent(user)}`).subscribe({
      next: (account) => this.found.set(new Set(account.invaders_found ?? [])),
      error: (error: unknown) => console.error('Could not load the invaders found by this account', error),
    });
  }

  private updateAccount(changes: { invaders_found: string[] }): Observable<void> {
    const user = this.auth.currentUser();
    if (!user) {
      return throwError(() => new Error('Sign in to save the invaders you have found.'));
    }

    return this.http
      .put<Account>(`${USERS_API_URL}/account/${encodeURIComponent(user)}`, changes)
      .pipe(map((account) => this.found.set(new Set(account.invaders_found ?? []))));
  }
}
