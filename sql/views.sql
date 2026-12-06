-- Paramètre supplémentaire : coût d'une journée = salaire / jours travaillés
INSERT INTO parametres (cle, valeur, description) VALUES
    ('jours_travailles_an', 218, 'Jours travaillés par an, pour estimer le coût d''une journée')
ON CONFLICT (cle) DO NOTHING;

-- 1. Paramètres sur une seule ligne
CREATE OR REPLACE VIEW v_parametres AS
SELECT
    MAX(valeur) FILTER (WHERE cle = 'taux_prime')            AS taux_prime,
    MAX(valeur) FILTER (WHERE cle = 'distance_max_marche_m') AS distance_max_marche_m,
    MAX(valeur) FILTER (WHERE cle = 'distance_max_velo_m')   AS distance_max_velo_m,
    MAX(valeur) FILTER (WHERE cle = 'nb_activites_min')      AS nb_activites_min,
    MAX(valeur) FILTER (WHERE cle = 'nb_jours_bien_etre')    AS nb_jours_bien_etre,
    MAX(valeur) FILTER (WHERE cle = 'jours_travailles_an')   AS jours_travailles_an
FROM parametres;

-- 2. Prime sportive : cohérence du trajet, éligibilité et montant par salarié
CREATE OR REPLACE VIEW v_prime AS
WITH trajets AS (
    SELECT
        s.id_salarie, s.nom, s.prenom, s.bu, s.type_contrat,
        s.salaire_brut, s.moyen_deplacement, s.distance_m,
        CASE s.moyen_deplacement
            WHEN 'Marche/running'          THEN p.distance_max_marche_m
            WHEN 'Vélo/Trottinette/Autres' THEN p.distance_max_velo_m
        END AS distance_max_m,
        p.taux_prime
    FROM salaries s
    CROSS JOIN v_parametres p
    WHERE s.actif
)
SELECT
    id_salarie, nom, prenom, bu, type_contrat, salaire_brut,
    moyen_deplacement, distance_m, distance_max_m,
    distance_max_m IS NOT NULL                                   AS mode_sportif,
    CASE
        WHEN distance_max_m IS NULL THEN NULL
        WHEN distance_m IS NULL     THEN NULL
        ELSE distance_m <= distance_max_m
    END                                                          AS trajet_coherent,
    COALESCE(distance_max_m IS NOT NULL AND distance_m <= distance_max_m, FALSE) AS eligible_prime,
    CASE WHEN distance_max_m IS NOT NULL AND distance_m <= distance_max_m
         THEN ROUND(salaire_brut * taux_prime, 2) ELSE 0 END     AS montant_prime
FROM trajets;

-- 3. Jours bien-être : activités sur 12 mois, éligibilité et coût par salarié
CREATE OR REPLACE VIEW v_bien_etre AS
WITH compte AS (
    SELECT id_salarie, COUNT(*) AS nb_activites
    FROM activites
    WHERE date_debut >= now() - INTERVAL '1 year'
    GROUP BY id_salarie
)
SELECT
    s.id_salarie, s.nom, s.prenom, s.bu, s.type_contrat, s.salaire_brut, s.sport_declare,
    COALESCE(c.nb_activites, 0)                                  AS nb_activites,
    COALESCE(c.nb_activites, 0) >= p.nb_activites_min            AS eligible_bien_etre,
    CASE WHEN COALESCE(c.nb_activites, 0) >= p.nb_activites_min
         THEN p.nb_jours_bien_etre ELSE 0 END                    AS jours_bien_etre,
    CASE WHEN COALESCE(c.nb_activites, 0) >= p.nb_activites_min
         THEN ROUND(s.salaire_brut / p.jours_travailles_an * p.nb_jours_bien_etre, 2)
         ELSE 0 END                                              AS cout_bien_etre
FROM salaries s
CROSS JOIN v_parametres p
LEFT JOIN compte c ON c.id_salarie = s.id_salarie
WHERE s.actif;