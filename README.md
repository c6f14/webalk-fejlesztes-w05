# GDE W05 – Megbeszélés-statisztikai irányítópult

A MeetingNotes webalkalmazás **Statisztika** menüpontja a bejelentkezett felhasználó megbeszéléseinek számát, időbeli eloszlását és aktuális feldolgozási állapotát mutatja.

## Helyi futtatás

Szükséges a .NET 10 SDK (ellenőrizve a 10.0.115 verzióval), Python 3 és egy modern böngésző. A SQLite-ot a .NET alkalmazás csomagjai hozzák. A HTML5 kliens külön buildlépés nélkül fut.

A GitHub-repozitórium klónozása után a projekt gyökérkönyvtárából futtasd:

```bash
dotnet build MeetingNotesAPI_NET10/MeetingNotesAPI.slnx
cd MeetingNotesAPI_NET10/MeetingNotesAPI
ASPNETCORE_ENVIRONMENT=Development dotnet run --no-launch-profile --urls http://127.0.0.1:5200
```

Másik terminálban, a projekt gyökeréből:

```bash
python3 -m http.server 5500 --bind 127.0.0.1 --directory MeetingNotes_HTML5
```

Nyisd meg a böngészőben a `http://127.0.0.1:5500` címet, jelentkezz be, és válaszd a **Statisztika** menüpontot. Helyi, megerősített fiók létrehozásához az API mappájában használható a következő parancs. A jelszó legalább tíz karakteres legyen, kis- és nagybetűvel, számmal és speciális karakterrel.

```bash
read -r -p "E-mail: " MEETINGNOTES_NEW_USER_EMAIL
read -r -s -p "Jelszó: " MEETINGNOTES_NEW_USER_PASSWORD
export MEETINGNOTES_NEW_USER_EMAIL MEETINGNOTES_NEW_USER_PASSWORD
dotnet run --no-launch-profile -- --create-user
unset MEETINGNOTES_NEW_USER_EMAIL MEETINGNOTES_NEW_USER_PASSWORD
```

## Bemutató generált adatokkal

A videóhoz a bemutatómód tíz megbeszélést tölt be egy ideiglenes SQLite-adatbázisba, öt különböző feldolgozási állapottal. A szimulált állapotokat helyi OmegaAI-helyettesítő adja. A saját fiókod és a rendes adatbázisod változatlan marad.

A bemutatómód külön portokat használ. A projekt gyökeréből futtasd:

```bash
dotnet build MeetingNotesAPI_NET10/MeetingNotesAPI.slnx
python3 tests/browser.py --demo
```

A parancs mindkét szolgáltatást elindítja, és kiírja a helyi címet (http://127.0.0.1:15500), a bemutatófiók e-mail-címét és az adott indításhoz generált jelszót. Bejelentkezés után a **Statisztika** menüpontban szűrés nélkül 10 rekord látszik. A 2026. november 1–30. tartományban 5 rekord jelenik meg. A bemutató végén nyomj Entert vagy Ctrl+C-t az indító terminálban.

## API-konfiguráció

A frontend API-címe a `MeetingNotes_HTML5/js/config.js` fájlban, az engedélyezett frontend eredetek az API-mappa `api-frontend-cors.json` fájljában vannak. Helyben mindkét szolgáltatásnál ugyanazt a hostnevet használd a munkamenetsüti miatt. Az alapértelmezett SQLite-fájl az API `private/meetingnotes-auth.sqlite` útvonalán jön létre.

A hangfeldolgozáshoz és az aktuális státuszokhoz futó OmegaAI szükséges. A szerveroldali címet és kulcsot az API `private/meetingnotes.secrets.json` fájljában lehet megadni a `private.example/meetingnotes.secrets.example.json` minta alapján. A kulcs csak az API oldalon legyen. Helyi telepítésben az OmegaAI címe loopback HTTP vagy HTTPS, távoli telepítésben HTTPS.

## Adatok és aggregáció

- A `GET /api/meetings?statistics=true` az aktuális felhasználó teljes saját listáját adja vissza. A normál lista továbbra is az utolsó 200 rekordot adja. Az egyedi státusz végpont a tulajdonost is ellenőrzi. Bejelentkezés nélkül a válasz HTTP 401, idegen azonosítóra HTTP 404.
- A dátum a SQLite-ban tárolt UTC feltöltési idő, mert ez a korábbi rekordokban is rendelkezésre áll. A kliens ezt helyi naptári napra alakítja. A tartomány mindkét végpontja befoglaló, az üres dátummező nyitott határt jelent. A heti csoport kulcsa a hétfő dátuma, a havi csoporté az év és hónap. A diagram azokat az időszakokat mutatja, amelyekben volt találat.
- A kliens kizárólag a szűrőnek megfelelő találatok aktuális állapotát kéri le, egyszerre legfeljebb négy API-kéréssel. A sikertelenül lekért állapotok az **Ismeretlen** csoportba kerülnek. A hibás dátumú rekordok kimaradnak, és erről a felület visszajelzést ad.

## Tesztelés

A Node.js 22 alatt ellenőrzött egységteszt és a Python 3, Firefox és geckodriver segítségével futtatható integrációs teszt:

```bash
node --test tests/statistics.test.cjs
python3 tests/browser.py
```

Az integrációs teszt ideiglenes SQLite-ot, tesztfiókokat és helyi OmegaAI-helyettesítőt használ. A 5200, 5500 és 4444 port legyen szabad. A Firefox nélküli API-teszt a `python3 tests/browser.py --api-only` paranccsal fut. A teljes teszt két képernyőképet ír a `docs` mappába.

| Eset | Művelet | Elvárt eredmény |
| --- | --- | --- |
| Tíz saját rekord | Nyisd meg a nézetet, majd válts napi, heti és havi bontásra. | A főszámláló 10. A heti és havi összegek, valamint a státuszeloszlás összege egyaránt 10. |
| Dátumszűrés | A böngészős tesztben válaszd november 1–30. közötti időszakot és a napi bontást. | A számláló 5-re vált, a diagram négy novemberi napot mutat. |
| Adatvédelem | Kérd le a listát mindkét tesztfiókkal, majd a másik fiók egy rekordjának állapotát. | A listák szétválnak, a másik fiók rekordja HTTP 404. Hitelesítés nélkül HTTP 401. |
| Hibás tartomány | Adj meg a záró dátumnál későbbi kezdő dátumot. | Megjelenik a dátumtartomány hibája és a korábbi diagram eltűnik. |
| API-hiba | Állítsd le az API-t, majd nyomd meg a Frissítés gombot. | Betöltési hiba jelenik meg és a korábbi diagram eltűnik. |
| Üres találat | Válassz rekord nélküli időszakot. | A számláló 0, a felület jelzi, hogy nincs találat. |

## Módosított fájlok

- `MeetingNotes_HTML5/index.html`, `js/app.js` és `css/statistics.css` – menüpont, képernyő, munkamenethez kapcsolás és megjelenés.
- `MeetingNotes_HTML5/js/statistics.js` – dátumszűrés, állapotlekérés, aggregáció és diagramok.
- `MeetingNotesAPI_NET10/MeetingNotesAPI/Controllers/MeetingsController.cs` – saját statisztikai rekordlista, egyértelmű UTC dátum.
- `tests/statistics.test.cjs` és `tests/browser.py` – összesítési és integrációs ellenőrzések.

## Egyéni bemutató vázlata

Mondd el, milyen kérdésre válaszol a Statisztika képernyő. Mutasd be az új menüpontot, az összesített darabszámot és a státuszokat, majd állíts be egy dátumtartományt, és válts bontást. Mutass egy hibás dátumtartományt, és röviden magyarázd el a tulajdonosi szűrést. A végén a saját hozzájárulásodat a ténylegesen elvégzett munkád alapján foglald össze.
