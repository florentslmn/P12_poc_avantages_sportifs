-- Salariés : données RH utiles, sport déclaré et distance domicile-travail
CREATE TABLE IF NOT EXISTS salaries (
    id_salarie         INTEGER PRIMARY KEY,
    nom                TEXT NOT NULL,
    prenom             TEXT NOT NULL,
    bu                 TEXT,
    date_embauche      DATE,
    salaire_brut       NUMERIC(10, 2) NOT NULL CHECK (salaire_brut > 0),
    type_contrat       TEXT,
    moyen_deplacement  TEXT,
    sport_declare      TEXT,
    adresse_hash       CHAR(64),
    distance_m         INTEGER CHECK (distance_m >= 0),
    actif              BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Paramètres métier, modifiables sans toucher au code
CREATE TABLE IF NOT EXISTS parametres (
    cle          TEXT PRIMARY KEY,
    valeur       NUMERIC NOT NULL,
    description  TEXT,
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Valeurs initiales, issues de la note de cadrage
INSERT INTO parametres (cle, valeur, description) VALUES
    ('taux_prime',            0.05,  'Part du salaire brut annuel versée en prime sportive'),
    ('distance_max_marche_m', 15000, 'Distance maximale pour un trajet à pied ou en courant'),
    ('distance_max_velo_m',   25000, 'Distance maximale pour un trajet à vélo ou en trottinette'),
    ('nb_activites_min',      15,    'Activités minimales par an pour les jours bien-être'),
    ('nb_jours_bien_etre',    5,     'Jours bien-être accordés par an')
ON CONFLICT (cle) DO NOTHING;


-- Activités sportives : une ligne par séance (simulées pendant le POC, Strava à terme)
CREATE TABLE IF NOT EXISTS activites (
    id_activite   BIGSERIAL PRIMARY KEY,
    id_salarie    INTEGER NOT NULL REFERENCES salaries (id_salarie),
    date_debut    TIMESTAMPTZ NOT NULL,
    date_fin      TIMESTAMPTZ NOT NULL,
    type_activite TEXT NOT NULL,
    distance_m    INTEGER CHECK (distance_m >= 0),
    commentaire   TEXT,
    source        TEXT NOT NULL DEFAULT 'historique',
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (date_fin > date_debut)
);

CREATE INDEX IF NOT EXISTS idx_activites_salarie_date
    ON activites (id_salarie, date_debut);

ALTER TABLE activites ADD COLUMN IF NOT EXISTS event_id UUID UNIQUE;