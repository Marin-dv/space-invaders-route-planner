export type RouteResponseModel = {
    route: RouteModel[];
    invaderIDs: string[];
}

export type RouteModel = {
    best: BestRouteModel;
}

export type BestRouteModel = {
    attente: number | null;
    duree: number | null;
    heureArrivee: string | null;
    heureDepart: string | null;
    mode: "WALK" | "TRANSPORT" | "VELIB";
    sections: SectionModel[];
}

export type SectionModel = {
    arretArrivee: string | null;
    arretDepart: string | null;
    distance: number;
    duree: number;
    ligne: string | null;
    mode: string;
    nomRue: string | null;
    trace: Array<{ lat: number; lon: number }>;
}