-- Base relationnelle « Écosystème des grands modèles de langage »
-- 3 tables liées par clés étrangères : organisations -> modeles -> resultats_benchmarks
PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS resultats_benchmarks;
DROP TABLE IF EXISTS modeles;
DROP TABLE IF EXISTS organisations;

CREATE TABLE organisations (
    id               INTEGER PRIMARY KEY,
    nom              TEXT    NOT NULL UNIQUE,
    pays             TEXT    NOT NULL,
    annee_fondation  INTEGER,
    type             TEXT    NOT NULL CHECK (type IN ('entreprise', 'laboratoire de recherche', 'collectif ouvert'))
);

CREATE TABLE modeles (
    id                   INTEGER PRIMARY KEY,
    nom                  TEXT    NOT NULL UNIQUE,
    organisation_id      INTEGER NOT NULL REFERENCES organisations(id),
    date_sortie          TEXT    NOT NULL,             -- format AAAA-MM
    annee                INTEGER NOT NULL,
    parametres_milliards REAL,                          -- NULL si non divulgué
    architecture         TEXT    NOT NULL CHECK (architecture IN ('dense', 'MoE', 'non divulguée')),
    type_transformeur    TEXT    NOT NULL CHECK (type_transformeur IN ('décodeur', 'encodeur', 'encodeur-décodeur')),
    contexte_tokens      INTEGER,                       -- taille de la fenêtre de contexte
    licence              TEXT    NOT NULL,              -- propriétaire, Apache 2.0, MIT, Llama Community…
    poids_ouverts        INTEGER NOT NULL CHECK (poids_ouverts IN (0, 1))
);

CREATE TABLE resultats_benchmarks (
    id         INTEGER PRIMARY KEY,
    modele_id  INTEGER NOT NULL REFERENCES modeles(id),
    benchmark  TEXT    NOT NULL CHECK (benchmark IN ('MMLU', 'HumanEval', 'GSM8K')),
    domaine    TEXT    NOT NULL,                        -- connaissances générales, code, mathématiques
    score      REAL    NOT NULL CHECK (score BETWEEN 0 AND 100),
    UNIQUE (modele_id, benchmark)
);

CREATE INDEX idx_modeles_org ON modeles(organisation_id);
CREATE INDEX idx_resultats_modele ON resultats_benchmarks(modele_id);
