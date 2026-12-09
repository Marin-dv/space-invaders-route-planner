import { platformBrowser } from '@angular/platform-browser';
import { GOOGLE_MAPS_API_KEY } from './app/environment';
import { AppModule } from './app/app.module';

function loadGoogleMapsApi(): Promise<void> {
  return new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = `https://maps.googleapis.com/maps/api/js?key=${encodeURIComponent(GOOGLE_MAPS_API_KEY)}&libraries=places&v=weekly`;
    script.async = true;
    script.defer = true;
    script.onload = () => {
      if (typeof google === 'undefined' || !google.maps) {
        reject(new Error('Google Maps JavaScript API loaded without initializing google.maps'));
        return;
      }

      resolve();
    };
    script.onerror = () => reject(new Error('Failed to load Google Maps JavaScript API'));
    document.head.appendChild(script);
  });
}

loadGoogleMapsApi()
  .then(() => platformBrowser().bootstrapModule(AppModule))
  .catch((err) => console.error(err));
