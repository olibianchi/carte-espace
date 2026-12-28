#!/bin/sh
# Installe Carte de l'espace dans ./carte-espace, ou dans le dossier courant s'il contient déjà les fichiers.
# Le script pose quatre questions, montre les réglages et attend un accord avant de lancer les conteneurs.
# Il n'installe rien d'autre et ne modifie pas les disques.
set -eu

ARCHIVE=${ARCHIVE:-https://github.com/olibianchi/carte-espace/archive/refs/heads/main.tar.gz}

dire() { printf '%s\n' "$@"; }
arret() { printf 'Arrêt : %s\n' "$*" >&2; exit 1; }

# Pose une question, avec une valeur proposée. Lit le clavier même avec « curl | sh ».
demander() {
  printf '%s [%s] : ' "$1" "$2" > /dev/tty
  IFS= read -r reponse < /dev/tty || reponse=
  printf '%s' "${reponse:-$2}"
}

principal() {
  command -v docker >/dev/null 2>&1 || arret "Docker n'est pas installé. Voir https://docs.docker.com/engine/install/"
  docker compose version >/dev/null 2>&1 || arret "il manque l'extension Docker Compose (docker compose)."
  docker info >/dev/null 2>&1 || arret "Docker ne répond pas. Relance avec les droits d'administration, ou démarre Docker."
  (: < /dev/tty) 2>/dev/null || arret "ce script pose des questions : lance-le dans un terminal."

  if [ ! -f docker-compose.yml ] || [ ! -f mesure.py ]; then
    command -v curl >/dev/null 2>&1 || arret "il manque curl."
    dire "Téléchargement dans $(pwd)/carte-espace"
    mkdir -p carte-espace
    curl -fsSL "$ARCHIVE" -o carte-espace/.archive.tar.gz || arret "téléchargement impossible."
    tar -xzf carte-espace/.archive.tar.gz -C carte-espace --strip-components=1
    rm carte-espace/.archive.tar.gz
    cd carte-espace
  fi

  if [ -f .env ]; then
    dire "Les réglages existants (.env) sont gardés."
  else
    disques=/mnt
    for d in /srv/dev-disk-by-*; do [ -d "$d" ] && disques=/srv; done
    ip=$(ip -4 route get 192.0.2.1 2>/dev/null | sed -n 's/.* src \([0-9.]*\).*/\1/p' | head -n 1)
    reseau=
    [ -z "$ip" ] || reseau=$(ip -4 route show scope link 2>/dev/null | grep "src $ip\( \|\$\)" | cut -d ' ' -f 1 | grep / | head -n 1)

    dire "" "Entrée garde la valeur proposée."
    disques=$(demander "Dossier qui contient les disques montés" "$disques")
    [ -d "$disques" ] || arret "le dossier $disques n'existe pas."
    hotes=$(demander "Adresse du serveur, sans http ni port (plusieurs : séparer par des espaces)" "$ip")
    acces=$(demander "Réseau ou appareils autorisés à voir la page (séparer par des espaces)" "$reseau")
    port=$(demander "Port de la page" 8089)

    # Ces valeurs vont dans la configuration de nginx : on n'accepte que des adresses et des noms.
    case "$hotes" in ''|*[!A-Za-z0-9.\ -]*) arret "adresse du serveur vide ou non valable." ;; esac
    case "$acces" in ''|*[!0-9A-Fa-f.:/\ ]*) arret "réseau autorisé vide ou non valable." ;; esac
    case "$port" in ''|*[!0-9]*) arret "port non valable." ;; esac
    regles=
    for a in $acces; do regles="${regles}allow $a; "; done

    dire "" "Disques, en lecture seule : $disques" "Page : http://${hotes%% *}:$port" "Autorisés : $acces"
    case $(demander "Lancer ? (o/n)" o) in o|O|oui|Oui|OUI) ;; *) arret "rien n'a été lancé." ;; esac
    # Certains systèmes (WSL, sans systemd) refusent l'option qui suit les disques branchés après coup.
    propagation=,rslave
    case $(findmnt -n -o PROPAGATION -T "$disques" 2>/dev/null) in private*) propagation= ;; esac
    cat > .env <<FIN
DOSSIER_DISQUES='$disques'
HOTES='$hotes'
ACCES='$regles'
PORT=$port
INTERVALLE=3600
PROPAGATION=$propagation
NOMS_DISQUES=
FIN
  fi

  docker compose up -d
  dire "" "C'est lancé. Page : http://$(sed -n "s/^HOTES='\{0,1\}\([^' ]*\).*/\1/p" .env):$(sed -n 's/^PORT=//p' .env)"
  dire "Réglages : $(pwd)/.env"
}

# Tout est dans une fonction : un téléchargement coupé en route n'exécute rien.
principal
