# Statie Lektrico comuna pentru doua sisteme Victron (HA)

Doua Cerbo (ex. Etaj si Parter) folosesc aceeasi statie. Starea unei entitati din Home Assistant spune pe care sistem e alimentata. Sistemul inactiv arata zero, nu trimite comenzi si are contor de energie separat.

## Instalare (pe fiecare Cerbo)

Driverul trebuie sa fie deja instalat in `/data/dbus-lektrico-evcharger`.

```bash
cd /data/dbus-lektrico-evcharger
wget -O patch.py https://raw.githubusercontent.com/rechin304/dbus-lektrico-evcharger/HA/patch.py
python3 patch.py
nano config.ini
./restart.sh
tail -f current.log
```

## config.ini

```ini
[HA]
Url = http://IP_HA:8123
Token = TOKEN_LONG_LIVED
Entity = switch.NUMELE_ENTITATII
ActiveState = on
```

- `ActiveState`: starea care inseamna ca statia e pe acest sistem (`on` pe unul, `off` pe celalalt).
- Daca un camp e gol, driverul functioneaza ca inainte.
- Dupa orice modificare in `config.ini` e nevoie de restart.
- Nu pune tokenul real in git.

## Contorul de energie

Se salveaza in `energy.txt`. Pentru alta valoare de pornire:

```bash
svc -d /service/dbus-lektrico-evcharger
echo 1200 > energy.txt
svc -u /service/dbus-lektrico-evcharger
```

## Probleme

- `401`: token gresit sau de la alt HA.
- `403`: IP blocat; sterge-l din `ip_bans.yaml` si reporneste HA.

## Revenire

```bash
cp dbus-lektrico-evcharger.py.bak-ha dbus-lektrico-evcharger.py
./restart.sh
```
