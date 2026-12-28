"""Mesure l'espace occupé par chaque dossier des disques et l'écrit dans /data/carte.json.

Lecture seule : ne lit que les noms et les tailles, jamais le contenu des fichiers.
"""
import json, os, sys, time

RACINE, DATA, DEMANDE = "/disques", "/data", "/demandes"
# Noms affichés, facultatifs : « dossier=Nom affiché;autre=Autre nom »
NOMS = dict(p.split("=", 1) for p in os.environ.get("DISQUES", "").split(";") if "=" in p)
INTERVALLE = int(os.environ.get("INTERVALLE", "3600"))
SEUIL = 20_000_000  # en dessous, regroupé dans « petits éléments »
REPOS = 60          # délai minimal entre deux mesures


def propre(nom):
    return os.fsencode(nom).decode("utf-8", "replace")


def parcourir(chemin, dev, vus, erreurs, niveau=0):
    """Rend [taille, nombre de fichiers, enfants gardés, reste]."""
    total = fichiers = reste_t = reste_n = 0
    enfants = []
    entrees = []
    debut = time.monotonic()
    try:
        with os.scandir(chemin) as it:
            for e in it:
                try:
                    entrees.append((e, e.stat(follow_symlinks=False), e.is_dir(follow_symlinks=False)))
                except OSError:  # déplacé ou effacé pendant la mesure
                    pass
    except OSError:
        erreurs.append(1)
        return 0, 0, [], None
    # Autant de pause que de lecture, pour laisser le disque aux autres.
    lecture = time.monotonic() - debut
    if lecture > 0.002:
        time.sleep(min(lecture, 1))
    for e, s, dossier in entrees:
        if s.st_dev != dev:
            continue
        if dossier:
            t, n, c, r = parcourir(e.path, dev, vus, erreurs, niveau + 1)
            t += s.st_blocks * 512
        else:
            # Un fichier présent à plusieurs endroits (lien physique) n'occupe la place qu'une fois.
            if s.st_nlink > 1:
                if s.st_ino in vus:
                    continue
                vus.add(s.st_ino)
            t, n, c, r = s.st_blocks * 512, 1, None, None
        total += t
        fichiers += n
        if t >= SEUIL or (dossier and niveau < 2):
            nœud = {"n": propre(e.name), "t": t}
            if dossier:
                nœud.update(f=n, c=c)
                if r:
                    nœud["r"] = r
            enfants.append(nœud)
        else:
            reste_t += t
            reste_n += 1
    enfants.sort(key=lambda x: -x["t"])
    return total, fichiers, enfants, [reste_t, reste_n] if reste_n else None


def place(chemin):
    v = os.statvfs(chemin)
    return {"utilise": (v.f_blocks - v.f_bfree) * v.f_frsize, "libre": v.f_bavail * v.f_frsize}


def ecrire(nom, contenu):
    tmp = f"{DATA}/.{nom}"
    with open(tmp, "w") as f:
        json.dump(contenu, f, separators=(",", ":"))
    os.chmod(tmp, 0o644)
    os.replace(tmp, f"{DATA}/{nom}")


def mesurer():
    debut = time.time()
    disques = []
    parent = os.stat(RACINE).st_dev
    # Chaque sous-dossier où un disque est monté compte pour un disque ; sinon, tout le dossier est mesuré d'un bloc.
    montes = []
    for d in sorted(os.listdir(RACINE)):
        chemin = f"{RACINE}/{d}"
        if os.path.isdir(chemin) and not os.path.islink(chemin) and os.stat(chemin).st_dev != parent:
            montes.append((d, chemin))
    for d, chemin in montes or [(".", RACINE)]:
        erreurs = []
        t, n, c, r = parcourir(chemin, os.stat(chemin).st_dev, set(), erreurs)
        nœud = {"n": NOMS.get(d) or ("Données" if d == "." else propre(d)), "t": t, "f": n, "c": c, **place(chemin)}
        if r:
            nœud["r"] = r
        if erreurs:
            nœud["erreurs"] = len(erreurs)
        disques.append(nœud)
    disques.sort(key=lambda x: -x["t"])
    fin = time.time()
    ecrire("carte.json", {"fait": int(fin), "duree": round(fin - debut, 1), "disques": disques, "systeme": place("/")})
    print(f"{len(disques)} disques mesurés en {fin - debut:.0f} s", flush=True)


def demande():
    try:
        return os.stat(f"{DEMANDE}/demande").st_mtime
    except OSError:
        return 0


def main():
    os.umask(0o022)
    os.nice(19)
    sys.setrecursionlimit(5000)
    os.chmod(DEMANDE, 0o1777)
    while True:
        debut = time.time()
        try:
            mesurer()
        except Exception as e:  # une mesure ratée garde la carte précédente
            print("mesure ratée :", repr(e), flush=True)
        fin = time.time()
        # Si les disques sont chargés et la mesure lente, on l'espace.
        while time.time() - fin < max(INTERVALLE, 5 * (fin - debut)):
            time.sleep(3)
            if demande() > debut and time.time() - fin > REPOS:
                break


if __name__ == "__main__":
    main()
