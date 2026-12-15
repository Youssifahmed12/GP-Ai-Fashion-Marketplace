CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS brands (
    id   INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS products (
    id              INTEGER PRIMARY KEY,
    name            TEXT    NOT NULL,
    brand_id        INTEGER NOT NULL REFERENCES brands(id),
    gender          TEXT    NOT NULL,
    item_type       TEXT    NOT NULL,
    article_type    TEXT    NOT NULL,
    color           TEXT    NOT NULL,
    usage           TEXT,
    season          TEXT,
    price_egp       INTEGER NOT NULL,
    in_stock        BOOLEAN NOT NULL DEFAULT TRUE,
    image_path      TEXT,
    text_embedding  vector(512),
    photo_embedding vector(512)
);

CREATE INDEX IF NOT EXISTS products_item_type_idx ON products (item_type);
CREATE INDEX IF NOT EXISTS products_gender_idx    ON products (gender);
CREATE INDEX IF NOT EXISTS products_brand_idx     ON products (brand_id);
CREATE INDEX IF NOT EXISTS products_price_idx     ON products (price_egp);