#!/usr/bin/env python3
# Adauga HA + contor separat in dbus-lektrico-evcharger.py (ruleaza in folderul driverului)
import configparser, os, shutil, sys

CONFIG = 'config.ini'


def patch_config():
    if not os.path.exists(CONFIG):
        sys.exit('Nu gasesc config.ini. Ruleaza scriptul in folderul driverului.')
    config = configparser.ConfigParser()
    config.read(CONFIG, encoding='utf-8')
    if config.has_section('HA'):
        print('config.ini are deja [HA], nu il modific.')
        return
    shutil.copy(CONFIG, CONFIG + '.bak-ha')
    with open(CONFIG, 'a', encoding='utf-8') as f:
        f.write('\n[HA]\nUrl =\nToken =\nEntity =\nActiveState =\n')
    print('OK. Am adaugat [HA] in config.ini')


FILE = 'dbus-lektrico-evcharger.py'
s = open(FILE, encoding='utf-8').read()
if '_isActive' in s:
    patch_config()
    sys.exit('Codul are deja partea de HA.')

def rep(old, new):
    global s
    if s.count(old) != 1:
        sys.exit('Nu gasesc exact o data: %r. Nu am modificat nimic.' % old)
    s = s.replace(old, new)

METHODS = '''    _active = False
    _next_check = 0
    _ha_error = None
    _counter = None
    _saved = 0.0
    _last_total = None
    _fails = 0

    def _haSettings(self):
        values = [self._config.get('HA', k, fallback='').strip()
                  for k in ('Url', 'Token', 'Entity', 'ActiveState')]
        return values if all(values) else None

    def _isActive(self):
        ha = self._haSettings()
        if not ha:
            return True
        if time.time() < self._next_check:
            return self._active

        url, token, entity, active_state = ha
        delay = 5
        try:
            r = self._session.get("%s/api/states/%s" % (url.rstrip('/'), entity),
                                  headers={"Authorization": "Bearer " + token}, timeout=3)
            if r.status_code in (401, 403):
                delay = 300  # altfel HA blocheaza IP-ul
            r.raise_for_status()
            state = r.json()['state'].lower()
            if state not in ('unavailable', 'unknown'):
                active = state == active_state.lower()
                if active != self._active:
                    logging.warning("Statia activa pe acest sistem: %s" % active)
                self._active = active
            self._ha_error = None
        except Exception as e:
            if str(e) != self._ha_error:
                logging.warning("Nu pot citi starea din HA: %s" % e)
                self._ha_error = str(e)
        self._next_check = time.time() + delay
        return self._active

    def _energy(self, total):
        if not self._haSettings():
            return total

        path = "%s/energy.txt" % os.path.dirname(os.path.realpath(__file__))
        if self._counter is None:
            try:
                with open(path) as f:
                    self._counter = float(f.read().strip())
            except FileNotFoundError:
                self._counter = 0.0
            self._saved = self._counter

        # total = None inseamna ca statia e pe celalalt sistem
        if total is not None and self._last_total is not None and total > self._last_total:
            self._counter += total - self._last_total
        self._last_total = total

        changed = self._counter - self._saved
        if changed >= 0.1 or (total is None and changed > 0):
            with open(path + ".tmp", "w") as f:
                f.write("%.3f" % self._counter)
            os.replace(path + ".tmp", path)
            self._saved = self._counter

        return round(self._counter, 3)

'''

a = "    def _getSignOfLifeInterval(self):\n"
rep(a, METHODS + a)

u = "    def _update(self):\n        try:\n"
rep(u, u + '''            if not self._isActive():
                changed = False
                for p in ('/Ac/Power', '/Ac/L1/Power', '/Current',
                          '/Session/Energy', '/ChargingTime', '/Status', '/StartStop'):
                    changed |= self._set_dbus_value(p, 0)
                changed |= self._set_dbus_value('/Ac/Energy/Forward', self._energy(None))
                if changed:
                    self._dbusservice['/UpdateIndex'] = (self._dbusservice['/UpdateIndex'] + 1) % 256
                self._lastUpdate = time.time()
                return True

''')

h = "    def _handlechangedvalue(self, path, value):\n"
rep(h, h + '''        if path in ('/StartStop', '/SetCurrent', '/Mode') and not self._isActive():
            logging.warning("Comanda %s ignorata: statia nu e pe acest sistem" % path)
            return False

''')

rep("float(data['total_charged_energy']))", "self._energy(float(data['total_charged_energy'])))")

d = '                logging.debug("Charger not available")\n'
rep(d, d + '''                self._fails += 1
                if self._fails == 10:  # ~10s+ fara raspuns: nu lasa valori vechi
                    for p in ('/Ac/Power', '/Ac/L1/Power', '/Current', '/Status', '/StartStop'):
                        self._set_dbus_value(p, 0)
                    self._dbusservice['/UpdateIndex'] = (self._dbusservice['/UpdateIndex'] + 1) % 256
''')

c = "                changed = False\n\n                # Update power"
rep(c, "                self._fails = 0\n" + c)

compile(s, FILE, 'exec')
shutil.copy(FILE, FILE + '.bak-ha')
open(FILE, 'w', encoding='utf-8').write(s)
print('OK. Copie veche: ' + FILE + '.bak-ha')
patch_config()
