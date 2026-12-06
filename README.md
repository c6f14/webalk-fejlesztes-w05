# GDE W05 – Megbeszélés-statisztikai irányítópult

A MeetingNotes webalkalmazás **Statisztika** menüpontja a bejelentkezett felhasználó megbeszéléseinek számát, időbeli eloszlását és aktuális feldolgozási állapotát mutatja.

## Ajánlott indítás Docker Compose-zal

Docker Engine és a Docker Compose bővítmény szükséges. A GitHub-repository klónozása után a projekt gyökérkönyvtárából indítható a webalkalmazás.

```bash
docker compose up --build --wait
```

A webkliens és az API közös böngészős címe [http://127.0.0.1:8080](http://127.0.0.1:8080). Az API külön hostport nélkül fut, az Nginx továbbítja hozzá az `/api` kéréseket. A helyi SQLite-adatbázist és a munkamenetkulcsokat a `meetingnotes-data` Docker-kötet tárolja.

Megerősített helyi fiók az alábbi paranccsal hozható létre. Az e-mail-cím és a rejtve begépelt jelszó a konténer terminálján adható meg. A jelszó legalább tíz karakteres, kis- és nagybetűt, számot és speciális karaktert tartalmaz.

```bash
docker compose exec api sh -c '
  printf "E-mail: "
  IFS= read -r MEETINGNOTES_NEW_USER_EMAIL
  printf "Jelszó: "
  stty -echo
  trap "stty echo" EXIT
  IFS= read -r MEETINGNOTES_NEW_USER_PASSWORD
  stty echo
  trap - EXIT
  printf "\n"
  export MEETINGNOTES_NEW_USER_EMAIL MEETINGNOTES_NEW_USER_PASSWORD
  dotnet MeetingNotesAPI.dll --create-user
'
```

Valódi feldolgozáshoz a futtatási környezetben az `OMEGA_AI_BASE_URL` és az `OMEGA_AI_API_KEY` változó adja meg a külső OmegaAI HTTPS-címét és kulcsát. Az alkalmazás a `docker compose down` paranccsal állítható le. A következő indításkor a Docker-kötetben tárolt fiókok és adatok ismét elérhetők.

### Docker-bemutató mintaadatokkal

```bash
docker compose --profile demo up --build demo
```

A bemutató a [http://127.0.0.1:15500](http://127.0.0.1:15500) címen nyitható meg. A terminálnaplóban szerepel a tesztfiók e-mail-címe és az induláskor generált jelszó. A **Statisztika** menüpontban tíz generált megbeszélés látszik, öt különböző szimulált állapottal. A bemutató ideiglenes adatbázist használ, és Ctrl+C-vel állítható le.

## Helyi futtatás Docker Compose nélkül

Szükséges a .NET 10 SDK (ellenőrizve a 10.0.115 verzióval), Python 3 és egy modern böngésző. A SQLite-ot a .NET alkalmazás csomagjai hozzák. A HTML5 kliens külön buildlépés nélkül fut.

A GitHub-repository klónozása után a build és az API indítása a projekt gyökérkönyvtárából futtatható.

```bash
dotnet build MeetingNotesAPI_NET10/MeetingNotesAPI.slnx
cd MeetingNotesAPI_NET10/MeetingNotesAPI
ASPNETCORE_ENVIRONMENT=Development dotnet run --no-launch-profile --urls http://127.0.0.1:5200
```

A webkliens kiszolgálója külön terminálban, a projekt gyökeréből indítható.

```bash
python3 -m http.server 5500 --bind 127.0.0.1 --directory MeetingNotes_HTML5
```

A webkliens a böngészőben a `http://127.0.0.1:5500` címen érhető el. Bejelentkezés után a **Statisztika** menüpont nyitja meg a kimutatást. Helyi, megerősített fiók létrehozásához az API mappájában használható a következő parancs. A jelszó legalább tíz karakteres legyen, kis- és nagybetűvel, számmal és speciális karakterrel.

```bash
read -r -p "E-mail: " MEETINGNOTES_NEW_USER_EMAIL
read -r -s -p "Jelszó: " MEETINGNOTES_NEW_USER_PASSWORD
export MEETINGNOTES_NEW_USER_EMAIL MEETINGNOTES_NEW_USER_PASSWORD
dotnet run --no-launch-profile -- --create-user
unset MEETINGNOTES_NEW_USER_EMAIL MEETINGNOTES_NEW_USER_PASSWORD
```

## Bemutató generált adatokkal Docker Compose nélkül

A videóhoz a bemutatómód tíz megbeszélést tölt be egy ideiglenes SQLite-adatbázisba, öt különböző feldolgozási állapottal. A szimulált állapotokat helyi OmegaAI-helyettesítő adja. A bemutatómód külön tesztfiókot és adatbázist használ.

A bemutatómód külön portokat használ. Az indítóparancsok a projekt gyökérkönyvtárából futtathatók.

```bash
dotnet build MeetingNotesAPI_NET10/MeetingNotesAPI.slnx
python3 tests/browser.py --demo
```

A parancs mindkét szolgáltatást elindítja, és kiírja a helyi címet (http://127.0.0.1:15500), a bemutatófiók e-mail-címét és az adott indításhoz generált jelszót. Bejelentkezés után a **Statisztika** menüpontban szűrés nélkül 10 rekord látszik. A 2026. november 1–30. tartományban 5 rekord jelenik meg. A bemutató Enterrel vagy Ctrl+C-vel állítható le az indító terminálban.

## API-konfiguráció

A frontend API-címe a `MeetingNotes_HTML5/js/config.js` fájlban, az engedélyezett frontend eredetek az API-mappa `api-frontend-cors.json` fájljában vannak. A munkamenetsüti működéséhez a két helyi szolgáltatás hostnevének egyeznie kell. Az alapértelmezett SQLite-fájl az API `private/meetingnotes-auth.sqlite` útvonalán jön létre.

A hangfeldolgozáshoz és az aktuális státuszokhoz futó OmegaAI szükséges. A szerveroldali címet és kulcsot az API `private/meetingnotes.secrets.json` fájljában lehet megadni a `private.example/meetingnotes.secrets.example.json` minta alapján. A kulcs csak az API oldalon legyen. Helyi telepítésben az OmegaAI címe loopback HTTP vagy HTTPS, távoli telepítésben HTTPS.

## Adatok és aggregáció

- A `GET /api/meetings?statistics=true` az aktuális felhasználó teljes saját listáját adja vissza. A normál lista továbbra is az utolsó 200 rekordot adja. Az egyedi státusz végpont a tulajdonost is ellenőrzi. Bejelentkezés nélkül a válasz HTTP 401, idegen azonosítóra HTTP 404.
- A dátum a SQLite-ban tárolt UTC feltöltési idő, mert ez a korábbi rekordokban is rendelkezésre áll. A kliens ezt helyi naptári napra alakítja. A tartomány mindkét végpontja befoglaló, az üres dátummező nyitott határt jelent. A heti csoport kulcsa a hétfő dátuma, a havi csoporté az év és hónap. A diagram azokat az időszakokat mutatja, amelyekben volt találat.
- A kliens kizárólag a szűrőnek megfelelő találatok aktuális állapotát kéri le, egyszerre legfeljebb négy API-kéréssel. A sikertelenül lekért állapotok az **Ismeretlen** csoportba kerülnek. A hibás dátumú rekordok kimaradnak, és erről a felület visszajelzést ad.

## Tesztelés

Az egységtesztet Node.js 22 alatt ellenőriztük. Az integrációs teszt Python 3, Firefox és geckodriver segítségével futtatható.

```bash
node --test tests/statistics.test.cjs
python3 tests/browser.py
```

Az integrációs teszt ideiglenes SQLite-ot, tesztfiókokat és helyi OmegaAI-helyettesítőt használ. A 5200, 5500 és 4444 port legyen szabad. A Firefox nélküli API-teszt a `python3 tests/browser.py --api-only` paranccsal fut. A teljes teszt két képernyőképet ír a `docs` mappába.

| Eset | Művelet | Elvárt eredmény |
| --- | --- | --- |
| Tíz saját rekord | A nézet megnyitása, majd váltás napi, heti és havi bontás között. | A főszámláló 10. A heti és havi összegek, valamint a státuszeloszlás összege egyaránt 10. |
| Dátumszűrés | A november 1–30. közötti időszak és a napi bontás kiválasztása a böngészős tesztben. | A számláló 5-re vált, a diagram négy novemberi napot mutat. |
| Adatvédelem | A lista lekérése mindkét tesztfiókkal, majd a másik fiók egyik rekordjának állapotlekérése. | A listák szétválnak, a másik fiók rekordja HTTP 404. Hitelesítés nélkül HTTP 401. |
| Hibás tartomány | A záró dátumnál későbbi kezdő dátum megadása. | Megjelenik a dátumtartomány hibája és a korábbi diagram eltűnik. |
| API-hiba | Az API leállítása, majd a Frissítés gomb használata. | Betöltési hiba jelenik meg és a korábbi diagram eltűnik. |
| Üres találat | Rekord nélküli időszak kiválasztása. | A számláló 0, a felület jelzi, hogy nincs találat. |

## Módosított fájlok

- `Dockerfile`, `compose.yaml`, `.dockerignore` és `docker/` – konténeres indítás, API-proxy és mintaadatos profil.

- `MeetingNotes_HTML5/index.html`, `js/app.js` és `css/statistics.css` – menüpont, képernyő, munkamenethez kapcsolás és megjelenés.
- `MeetingNotes_HTML5/js/statistics.js` – dátumszűrés, állapotlekérés, aggregáció és diagramok.
- `MeetingNotesAPI_NET10/MeetingNotesAPI/Controllers/MeetingsController.cs` – saját statisztikai rekordlista, egyértelmű UTC dátum.
- `tests/statistics.test.cjs` és `tests/browser.py` – összesítési és integrációs ellenőrzések.

## Egyéni bemutató vázlata

A bemutató a Statisztika képernyő céljával kezdődik, majd az új menüpont, az összesített darabszám és a státuszok bemutatásával folytatódik. A dátumszűrés és a bontásváltás után egy hibás dátumtartomány példája és a tulajdonosi szűrés rövid magyarázata következik. A videót az egyéni hozzájárulás összefoglalása zárja.
