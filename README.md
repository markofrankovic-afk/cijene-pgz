# Cijene HR

Autor: Marko Franković

Usporedba cijena u trgovinama po svim hrvatskim županijama, za osobnu upotrebu.

- `skripte/obrada.py` iz dnevne arhive servisa cijene.dev izdvaja cijene po županijama i područjima
- `skripte/podrucja.py` smješta trgovine u županije i područja
- `skripte/vrste.py` pravila za osnovne namirnice koje se uspoređuju po vrsti
- `docs/` aplikacija (radi i bez veze sa zadnjim cijenama)
- GitHub Actions svaki dan preuzima cijene i objavljuje aplikaciju

Podaci: cijene.dev, besplatno samo za nekomercijalnu upotrebu. Naselja: GeoNames, CC BY 4.0.
