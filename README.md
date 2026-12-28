# Space Invaders route planner

Plans a trip across Paris that passes by the [Space Invader](https://en.wikipedia.org/wiki/Invader_(artist)) street-art mosaics, without a big detour. Pick a start, a destination and how many mosaics you want to see, and it builds the route on foot, by Vélib' or by public transport.

Microservices project at IMT Atlantique, 2026.

![A route through Paris with three Space Invaders, mixing walking, metro and cycling](docs/route.jpg)

## Team

| | |
|---|---|
| Marin de Vanssay | [@Marin-dv](https://github.com/Marin-dv) |
| Antoine Dumait | [@antoine-dumait](https://github.com/antoine-dumait) |
| Amal Moncer | [@Amalmoncer](https://github.com/Amalmoncer) |
| Melvil Pfeffer | [@melvilpf](https://github.com/melvilpf) |

The commit history is the original one, so it shows who wrote what.

## Architecture

| Service | Port | Built with | Role |
|---|---|---|---|
| `front` | 4200 | Angular | Search, map, directions, login |
| `calculItinéraire` | 3200 | Flask | Chooses the mosaics and assembles the route |
| `space-invaders` | 3201 | Spring Boot | Mosaic positions, search inside a circle |
| `users` | 3202 | Flask, JWT | Accounts and mosaics already found |
| `transports` | 3203 | Flask, GraphQL | Walking, Vélib' and public transport between two points |

MongoDB stores the users and the mosaics. Trips come from Île-de-France Mobilités (PRIM), the Vélib' open data, Geovelo and OpenStreetMap.

## How the route is chosen

1. Keep the mosaics inside the circle whose diameter is the start-destination line, minus the ones the user has already found.
2. Find the mosaic closest to the line and insert it in the route.
3. Do the same on every segment of the new route, until there are enough mosaics.
4. For each leg, ask the transport service for every allowed mode and keep the one that arrives first.

## Run it

You need Docker, an [Île-de-France Mobilités API key](https://prim.iledefrance-mobilites.fr/) and a Google Maps API key.

Create `services/front/src/app/environment.ts`:

```ts
export const GOOGLE_MAPS_API_KEY = '<YOUR_GOOGLE_MAPS_API_KEY>';
```

Create `services/transports/.env`:

```
api_key=<YOUR_IDF_MOBILITES_API_KEY>
```

Then run `docker compose up --build` and open http://localhost:4200.

This is a school project for local use: the passwords in `compose.yaml` and the JWT secret are placeholders, and login only asks for a user name.

## Credits

The mosaic positions come from [goguelnikov/SpaceInvaders](https://github.com/goguelnikov/SpaceInvaders) (MIT, see `THIRD_PARTY_NOTICES.txt`). The mosaics are the work of the artist Invader; this project isn't affiliated with them.
