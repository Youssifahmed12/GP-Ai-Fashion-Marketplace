# Catalog

The marketplace product table (PostgreSQL + pgvector) and the loader for the Kaggle dataset.

## The product dict

One product, passed from the loader (Sandy) to the database (Rawan).

| Field | Type | Can be None? | Comes from |
|---|---|---|---|
| id | int | No | Kaggle `id` |
| name | str | No | `productDisplayName` |
| brand | str | No | invented, one of 6 demo brands, stable per id |
| gender | str | No | `gender` |
| item_type | str | No | mapped from `subCategory` / `articleType` (Polyvore types) |
| article_type | str | No | `articleType` |
| color | str | No | `baseColour` |
| usage | str | Yes | `usage` ("NA" or empty becomes None) |
| season | str | Yes | `season` (empty becomes None) |
| price_egp | int | No | invented, range per article type, stable per id |
| in_stock | bool | No | always True for Kaggle products |
| image_path | str | Yes | `images/<id>.jpg`, only if the file exists |

## Which rows are loaded

Only `masterCategory` = Apparel, Accessories or Footwear (about 41,890 rows).
Personal Care, Free Items, Sporting Goods and Home are skipped, and so are broken lines.

## item_type values



## Brands and prices

