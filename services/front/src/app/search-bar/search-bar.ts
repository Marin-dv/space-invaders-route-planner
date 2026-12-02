import { AfterViewInit, Component, ElementRef, signal, ViewChild } from '@angular/core';
import { GoogleMap } from '@angular/google-maps';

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

  readonly center = signal<google.maps.LatLngLiteral>({ lat: 48.8566, lng: 2.3522 });
  readonly zoom = signal(12);
  readonly departurePosition = signal<google.maps.LatLngLiteral | null>(null);
  readonly arrivalPosition = signal<google.maps.LatLngLiteral | null>(null);
  readonly departureAddress = signal('');
  readonly arrivalAddress = signal('');
  readonly invaderCount = signal(1);
  readonly selectionError = signal('');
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
      'Commencez à taper une adresse de départ...',
    );
    this.bindAutocomplete(
      this.arrivalAutocompleteHost.nativeElement,
      'arrival',
      'Commencez à taper une adresse d’arrivée...',
    );
  }

  private bindAutocomplete(
    host: HTMLDivElement,
    endpoint: 'departure' | 'arrival',
    placeholder: string,
  ): void {
    const autocomplete = new google.maps.places.PlaceAutocompleteElement({
      placeholder,
      requestedLanguage: 'fr',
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
}
