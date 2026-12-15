import { HttpClient } from '@angular/common/http';
import { AfterViewInit, Component, computed, ElementRef, inject, signal, ViewChild } from '@angular/core';
import { GoogleMap } from '@angular/google-maps';
import { finalize } from 'rxjs';
import { AuthService } from '../auth.service';
import { FoundInvadersService } from '../found-invaders.service';
import { RouteModel, RouteResponseModel, SectionModel } from '../models/route-model';

const SESSION_EXPIRED = 'Your session has expired. Log out and log in again.';

type DirectionKind = 'start' | 'walking' | 'cycling' | 'transit' | 'invader' | 'arrival';

type DirectionStep = {
  kind: DirectionKind;
  title: string;
  detail?: string;
  /** Clock time (HH:MM) at which the step starts, or the stop is reached. */
  time?: string;
  /** Duration, distance, waiting time... */
  meta?: string;
  /** Set on 'invader' steps. */
  invaderId?: string;
};

type RouteSummary = {
  departure: string;
  arrival: string;
  duration: string;
  walkingDistance: string;
  waiting: string | null;
  invaders: number;
};

@Component({
  selector: 'app-search-bar',
  styleUrl: './search-bar.css',
  templateUrl: './search-bar.html',
  standalone: false,
})
export class SearchBar implements AfterViewInit {
  @ViewChild('departureAutocomplete')
  private departureAutocompleteHost!: ElementRef<HTMLDivElement>;
  @ViewChild('arrivalAutocomplete')
  private arrivalAutocompleteHost!: ElementRef<HTMLDivElement>;
  @ViewChild('routeMap') private routeMap?: GoogleMap;
  private readonly http = inject(HttpClient);
  readonly foundInvaders = inject(FoundInvadersService);
  private readonly auth = inject(AuthService);
  readonly signedIn = computed(() => !!this.auth.currentUser());
  readonly savingInvaderId = signal<string | null>(null);
  readonly foundPanelOpen = signal(true);
  readonly sortedFoundInvaders = computed(() =>
    [...this.foundInvaders.found()].sort((a, b) => a.localeCompare(b, undefined, { numeric: true })),
  );
  /** Invaders of the displayed route that were marked as found after it was calculated. */
  readonly foundInRoute = computed(() =>
    this.invaderIds().filter((id) => this.foundInvaders.found().has(id)),
  );

  readonly loadingRoute = signal(false);
  readonly center = signal<google.maps.LatLngLiteral>({ lat: 48.8566, lng: 2.3522 });
  readonly zoom = signal(12);
  readonly departurePosition = signal<google.maps.LatLngLiteral | null>(null);
  readonly arrivalPosition = signal<google.maps.LatLngLiteral | null>(null);
  readonly departureAddress = signal('');
  readonly arrivalAddress = signal('');
  readonly invaderCount = signal(1);
  readonly usePublicTransport = signal(true);
  readonly useVelib = signal(true);
  readonly selectionError = signal('');
  readonly bestRoute = signal<RouteModel[] | null>(null);
  readonly routePolylineOptions: Record<'walking' | 'cycling' | 'transit', google.maps.PolylineOptions> = {
    walking: { clickable: false, strokeColor: '#64748b', strokeOpacity: 0.9, strokeWeight: 4 },
    cycling: { clickable: false, strokeColor: '#167b73', strokeOpacity: 0.95, strokeWeight: 6 },
    transit: { clickable: false, strokeColor: '#7c3aed', strokeOpacity: 0.95, strokeWeight: 6 },
  };
  readonly routeLines = computed(
    () =>
      this.bestRoute()?.flatMap((travel) =>
        travel.best.sections.map((section) => ({
          path: section.trace.map(({ lat, lon }) => ({ lat, lng: lon })),
          options: this.routePolylineOptions[this.directionCategory(section.mode)],
        })),
      ) ?? [],
  );
  readonly invaderPositions = computed(() =>
    (this.bestRoute() ?? []).slice(0, -1).flatMap((travel) => {
      const trace = travel.best.sections.flatMap((section) => section.trace);
      const endpoint = trace[trace.length - 1];
      return endpoint ? [{ lat: endpoint.lat, lng: endpoint.lon }] : [];
    }),
  );
  readonly invaderIds = signal([] as string[]);
  readonly routeSummary = computed<RouteSummary | null>(() => {
    const routes = this.bestRoute();
    if (!routes?.length) {
      return null;
    }

    const legs = routes.map((route) => route.best);
    const sections = legs.flatMap((leg) => leg.sections);
    const departure = legs[0].heureDepart;
    const arrival = legs[legs.length - 1].heureArrivee;
    const departureDate = this.parseClock(departure);
    const arrivalDate = this.parseClock(arrival);
    const totalDuration =
      departureDate && arrivalDate
        ? (arrivalDate.getTime() - departureDate.getTime()) / 1000
        : legs.reduce((total, leg) => total + (leg.duree ?? 0), 0);
    const walkingDistance = sections
      .filter((section) => section.mode === 'WALK')
      .reduce((total, section) => total + (section.distance ?? 0), 0);
    const waiting = sections
      .filter((section) => section.mode === 'WAIT')
      .reduce((total, section) => total + section.duree, 0);

    return {
      departure: this.formatClock(departure),
      arrival: this.formatClock(arrival),
      duration: this.formatDuration(totalDuration),
      walkingDistance: this.formatDistance(walkingDistance),
      waiting: waiting >= 60 ? this.formatDuration(waiting) : null,
      invaders: routes.length - 1,
    };
  });
  readonly directions = computed<DirectionStep[]>(() => {
    const routes = this.bestRoute();
    if (!routes?.length) {
      return [];
    }

    const steps: DirectionStep[] = [
      {
        kind: 'start',
        title: this.departureAddress() ? `Start at ${this.departureAddress()}` : 'Start your trip',
        time: this.formatClock(routes[0].best.heureDepart) || undefined,
      },
    ];

    routes.forEach((route, routeIndex) => {
      // Consecutive sections of the same kind (and same line for transit) become one step.
      // Waiting time is carried over to the next step, and the clock time is followed section by section.
      const groups: { sections: SectionModel[]; start: Date | null; wait: number }[] = [];
      let clock = this.parseClock(route.best.heureDepart);
      let pendingWait = 0;
      route.best.sections.forEach((section) => {
        const sectionStart = clock;
        clock = clock ? new Date(clock.getTime() + section.duree * 1000) : null;

        if (section.mode === 'WAIT') {
          pendingWait += section.duree;
          return;
        }

        const category = this.directionCategory(section.mode);
        const previousGroup = groups[groups.length - 1];
        const previousSection = previousGroup?.sections[previousGroup.sections.length - 1];
        const canGroup =
          pendingWait === 0 &&
          previousSection &&
          this.directionCategory(previousSection.mode) === category &&
          (category !== 'transit' ||
            (previousSection.mode === section.mode && previousSection.ligne === section.ligne));

        if (canGroup) {
          previousGroup.sections.push(section);
        } else {
          groups.push({ sections: [section], start: sectionStart, wait: pendingWait });
          pendingWait = 0;
        }
      });

      groups.forEach((group) => {
        const first = group.sections[0];
        const last = group.sections[group.sections.length - 1];
        const category = this.directionCategory(first.mode);
        const duration = group.sections.reduce((total, section) => total + section.duree, 0);
        const distance = group.sections.reduce((total, section) => total + (section.distance ?? 0), 0);
        const meta = [
          this.formatDuration(duration),
          distance > 0 ? this.formatDistance(distance) : null,
          group.wait >= 60 ? `after ${this.formatDuration(group.wait)} wait` : null,
        ]
          .filter(Boolean)
          .join(' · ');
        const time = this.formatClock(group.start) || undefined;
        const streets = [...new Set(group.sections.map((section) => section.nomRue).filter(Boolean))];

        if (category === 'walking') {
          steps.push({
            kind: category,
            title: 'Walk to the next stop',
            detail: streets.length ? `Via ${streets.slice(0, 3).join(', ')}${streets.length > 3 ? '…' : ''}.` : undefined,
            time,
            meta,
          });
        } else if (category === 'cycling') {
          steps.push({
            kind: category,
            title: 'Cycle to the next stop',
            detail:
              first.arretDepart && last.arretArrivee
                ? `Ride from ${first.arretDepart} to ${last.arretArrivee}.`
                : undefined,
            time,
            meta,
          });
        } else {
          const line = first.ligne ? `, line ${first.ligne}` : '';
          const stops =
            first.arretDepart && last.arretArrivee
              ? `From ${first.arretDepart} to ${last.arretArrivee}.`
              : undefined;
          steps.push({
            kind: category,
            title: `Take ${this.transitModeName(first.mode)}${line}`,
            detail: stops,
            time,
            meta,
          });
        }
      });

      const legMeta = route.best.duree != null ? `${this.formatDuration(route.best.duree)} from the previous stop` : undefined;
      if (routeIndex < routes.length - 1) {
        steps.push({
          kind: 'invader',
          title: `Visit Space Invader ${this.invaderIds()[routeIndex]}`,
          invaderId: this.invaderIds()[routeIndex],
          time: this.formatClock(route.best.heureArrivee) || undefined,
          meta: legMeta,
        });
      } else {
        steps.push({
          kind: 'arrival',
          title: this.arrivalAddress() ? `Arrive at ${this.arrivalAddress()}` : 'Arrive at your destination',
          time: this.formatClock(route.best.heureArrivee) || undefined,
          meta: legMeta,
        });
      }
    });

    return steps;
  });
  readonly mapOptions: google.maps.MapOptions = {
    clickableIcons: false,
    fullscreenControl: false,
    mapTypeControl: false,
    streetViewControl: false,
  };
  readonly departureMarkerOptions: google.maps.MarkerOptions = {
    icon: {
      path: google.maps.SymbolPath.CIRCLE,
      fillColor: '#167b73',
      fillOpacity: 1,
      scale: 9,
      strokeColor: '#ffffff',
      strokeWeight: 3,
    },
  };
  readonly arrivalMarkerOptions: google.maps.MarkerOptions = {
    icon: {
      path: google.maps.SymbolPath.CIRCLE,
      fillColor: '#e4864b',
      fillOpacity: 1,
      scale: 9,
      strokeColor: '#ffffff',
      strokeWeight: 3,
    },
  };
  readonly invaderMarkerOptions: google.maps.MarkerOptions = {
    icon: {
      path: google.maps.SymbolPath.CIRCLE,
      fillColor: '#bd34d1',
      fillOpacity: 1,
      scale: 10,
      strokeColor: '#ffffff',
      strokeWeight: 3,
    },
  };

  get mapHint(): string {
    if (this.departurePosition() && this.arrivalPosition()) {
      return 'Both stops are on the map';
    }

    if (this.departurePosition() || this.arrivalPosition()) {
      return 'Choose the other stop to complete your route';
    }

    return 'Pick a departure and arrival to get started';
  }

  updateInvaderCount(count: number): void {
    if (Number.isInteger(count) && count >= 1) {
      this.invaderCount.set(count);
    }
  }

  ngAfterViewInit(): void {
    this.bindAutocomplete(
      this.departureAutocompleteHost.nativeElement,
      'departure',
      'Start typing a departure address...',
    );
    this.bindAutocomplete(
      this.arrivalAutocompleteHost.nativeElement,
      'arrival',
      'Start typing an arrival address...',
    );
  }

  setModeEnabled(mode: 'transport' | 'velib', enabled: boolean): void {
    (mode === 'transport' ? this.usePublicTransport : this.useVelib).set(enabled);
    this.bestRoute.set(null);
  }

  calculateRoute(): void {
    const departurePosition = this.departurePosition();
    const arrivalPosition = this.arrivalPosition();
    const invaderCount = this.invaderCount();

    if (!departurePosition || !arrivalPosition) {
      this.selectionError.set('Please select both a departure and an arrival.');
      return;
    }

    const requestBody = {
      startLat: departurePosition.lat,
      startLong: departurePosition.lng,
      endLat: arrivalPosition.lat,
      endLong: arrivalPosition.lng,
      nbSpaceInvaders: invaderCount,
      transport: this.usePublicTransport(),
      velib: this.useVelib(),
    };

    this.loadingRoute.set(true);
    this.bestRoute.set(null);
    this.http
      .post<RouteResponseModel>('http://localhost:3200/travel', requestBody)
      .pipe(finalize(() => this.loadingRoute.set(false)))
      .subscribe({
        next: (response) => {
          this.selectionError.set('');
          this.bestRoute.set(response.route);
          this.fitRouteBounds(response.route);
          this.invaderIds.set(response.invaderIDs);
        },
        error: (error) => {
          console.error('Error calculating route:', error);
          const message = error?.error?.error;
          this.selectionError.set(
            error?.status === 401
              ? SESSION_EXPIRED
              : typeof message === 'string'
                ? message
                : 'An error occurred while calculating the route. Please try again.',
          );
        },
      });
  }

  private bindAutocomplete(
    host: HTMLDivElement,
    endpoint: 'departure' | 'arrival',
    placeholder: string,
  ): void {
    const autocomplete = new google.maps.places.PlaceAutocompleteElement({
      placeholder,
      requestedLanguage: 'en',
      requestedRegion: 'fr',
    });
    autocomplete.description = endpoint === 'departure' ? 'departure-label' : 'arrival-label';
    autocomplete.style.display = 'block';
    autocomplete.style.width = '100%';
    host.appendChild(autocomplete);

    autocomplete.addEventListener('gmp-select', (event) => {
      void this.selectPlace(endpoint, event);
    });
    autocomplete.addEventListener('gmp-error', () => {
      this.selectionError.set(
        'Autocomplete is unavailable. Check Places API (New), billing, and this key’s API restrictions.',
      );
    });
  }

  markInvaderFound(id: string): void {
    this.savingInvaderId.set(id);
    this.foundInvaders
      .markFound(id)
      .pipe(finalize(() => this.savingInvaderId.set(null)))
      .subscribe({
        error: (error) => {
          console.error('Could not save the found invader', error);
          this.selectionError.set(
            error?.status === 401 ? SESSION_EXPIRED : 'Could not save this invader as found. Please try again.',
          );
        },
      });
  }

  private async selectPlace(
    endpoint: 'departure' | 'arrival',
    event: google.maps.places.PlacePredictionSelectEvent,
  ): Promise<void> {
    try {
      const prediction = event.placePrediction.toPlace();
      const { place } = await prediction.fetchFields({
        fields: ['formattedAddress', 'location', 'displayName'],
      });

      if (!place.location) {
        this.selectionError.set('That suggestion has no map location. Please choose another one.');
        return;
      }

      const position = { lat: place.location.lat(), lng: place.location.lng() };
      const address = place.formattedAddress ?? place.displayName ?? '';
      this.bestRoute.set(null);

      if (endpoint === 'departure') {
        this.departurePosition.set(position);
        this.departureAddress.set(address);
      } else {
        this.arrivalPosition.set(position);
        this.arrivalAddress.set(address);
      }

      this.selectionError.set('');
      this.center.set(position);
      this.zoom.set(14);

      const departurePosition = this.departurePosition();
      const arrivalPosition = this.arrivalPosition();
      if (departurePosition && arrivalPosition) {
        const bounds = new google.maps.LatLngBounds();
        bounds.extend(departurePosition);
        bounds.extend(arrivalPosition);
        this.routeMap?.googleMap?.fitBounds(bounds, 64);
      }
    } catch (error) {
      console.error('Could not load the selected place details', error);
      this.selectionError.set('Could not load that place. Please try another suggestion.');
    }
  }

  private fitRouteBounds(routes: RouteModel[]): void {
    const points = routes.flatMap((travel) =>
      travel.best.sections.flatMap((section) =>
        section.trace.map(({ lat, lon }) => ({ lat, lng: lon })),
      ),
    );
    if (points.length === 0) {
      return;
    }

    const bounds = new google.maps.LatLngBounds();
    points.forEach((point) => bounds.extend(point));
    this.routeMap?.googleMap?.fitBounds(bounds, 64);
  }

  /**
   * The backend sends Paris wall-clock times without a time zone ("2026-12-09T13:25:00").
   * They are read as UTC so that the displayed time never depends on the browser's time zone.
   */
  private parseClock(value: string | null): Date | null {
    if (!value) {
      return null;
    }
    const date = new Date(/(Z|[+-]\d{2}:?\d{2})$/.test(value) ? value : `${value}Z`);
    return Number.isNaN(date.getTime()) ? null : date;
  }

  private formatClock(value: string | Date | null): string {
    const date = typeof value === 'string' || value === null ? this.parseClock(value) : value;
    if (!date) {
      return '';
    }
    return `${date.getUTCHours().toString().padStart(2, '0')}:${date.getUTCMinutes().toString().padStart(2, '0')}`;
  }

  private formatDuration(seconds: number): string {
    const minutes = Math.max(1, Math.round(seconds / 60));
    if (minutes < 60) {
      return `${minutes} min`;
    }
    const hours = Math.floor(minutes / 60);
    const rest = minutes % 60;
    return rest ? `${hours} h ${rest.toString().padStart(2, '0')}` : `${hours} h`;
  }

  private formatDistance(meters: number): string {
    return meters < 1000 ? `${Math.round(meters / 10) * 10} m` : `${(meters / 1000).toFixed(1)} km`;
  }

  private directionCategory(mode: string): 'walking' | 'cycling' | 'transit' {
    if (mode === 'WALK') {
      return 'walking';
    }
    if (mode === 'BIKE' || mode === 'VELIB') {
      return 'cycling';
    }
    return 'transit';
  }

  private transitModeName(mode: string): string {
    switch (mode.toLowerCase()) {
      case 'métro':
      case 'metro':
        return 'the metro';
      case 'rer':
        return 'the RER';
      case 'bus':
        return 'the bus';
      case 'tramway':
        return 'the tram';
      case 'transport':
        return 'public transport';
      default:
        return `public transport (${mode})`;
    }
  }
}
