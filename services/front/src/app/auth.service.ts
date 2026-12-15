import { HttpInterceptorFn } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';

const API_ORIGINS = new Set(['http://localhost:3200', 'http://localhost:3202']);
// /travel is not listed: it takes the token when there is one, to leave out the invaders the user has found.
const PUBLIC_PATHS = new Set(['/login', '/signup']);

/**
 * The session (user ID + JWT) is kept in memory only: it is lost when the page is reloaded.
 * The token is sent as a Bearer header. The JWT cookie set by the users service is never sent back
 * (no withCredentials), so that logging out in the front really signs the user out of the APIs.
 */
@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly jwt = signal<string | null>(null);
  readonly currentUser = signal('');

  accessToken(): string | null {
    return this.jwt();
  }

  setSession(userId: string, token: string): void {
    this.jwt.set(token);
    this.currentUser.set(userId);
  }

  clearSession(): void {
    this.jwt.set(null);
    this.currentUser.set('');
  }
}

export const jwtInterceptor: HttpInterceptorFn = (request, next) => {
  const url = new URL(request.url, 'http://localhost');
  const token = API_ORIGINS.has(url.origin) && !PUBLIC_PATHS.has(url.pathname) ? inject(AuthService).accessToken() : null;
  if (!token || request.headers.has('Authorization')) {
    return next(request);
  }

  return next(request.clone({ setHeaders: { Authorization: `Bearer ${token}` } }));
};
