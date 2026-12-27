# Cijene HR

Autor: Marko Franković

Usporedba cijena u trgovinama po svim hrvatskim županijama, za osobnu upotrebu.

- `skripte/obrada.py` iz dnevne arhive servisa cijene.dev izdvaja cijene po županijama i područjima
- `skripte/podrucja.py` smješta trgovine u županije i područja
- `skripte/vrste.py` pravila za osnovne namirnice koje se uspoređuju po vrsti
- `skripte/dan.py` i `skripte/povijest.py` povijest cijena, prave akcije i jeftinije zamjene; `povijest/baza.json.gz` je početno stanje od 16. 5. 2025.
- `docs/` aplikacija (radi i bez veze sa zadnjim cijenama)
- GitHub Actions svaki dan preuzima cijene i objavljuje aplikaciju

Podaci: cijene.dev, besplatno samo za nekomercijalnu upotrebu. Naselja: GeoNames, CC BY 4.0.
