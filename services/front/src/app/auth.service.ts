import { HttpInterceptorFn } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';

const API_ORIGINS = new Set(['http://localhost:3200', 'http://localhost:3202']);
const PUBLIC_PATHS = new Set(['/travel', '/login', '/signup']);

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
}

export const jwtInterceptor: HttpInterceptorFn = (request, next) => {
  const url = new URL(request.url, 'http://localhost');
  if (!API_ORIGINS.has(url.origin) || PUBLIC_PATHS.has(url.pathname)) {
    return next(request);
  }

  const token = inject(AuthService).accessToken();
  const headers: Record<string, string> = {};
  if (token && !request.headers.has('Authorization')) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  return next(
    request.clone({
      setHeaders: headers,
      withCredentials: true,
    }),
  );
};
