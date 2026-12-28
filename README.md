# Carte de l'espace

Une page web qui montre la place occupée par chaque dossier d'un NAS ou d'un serveur Linux : une carte de rectangles proportionnels aux tailles (un clic ouvre le dossier), l'état de chaque disque et une liste du plus gros au plus petit.

**[Voir le site et essayer la carte](https://olibianchi.github.io/carte-espace/)**

![Vue d'ensemble : l'état de chaque disque et les plus gros dossiers](captures/vue-ensemble.png)

| Un dossier ouvert | Sur téléphone |
|---|---|
| ![Le dossier Films, avec la taille de chaque film](captures/dossier.png) | <img src="captures/telephone.png" width="260" alt="Le disque Photos sur un téléphone"> |

*Les disques, dossiers et tailles de ces images sont fictifs.*

## Installation

Il faut Linux et Docker avec Compose. Dans un terminal, sur le serveur :

```sh
curl -fsSL https://raw.githubusercontent.com/olibianchi/carte-espace/main/install.sh | sh
```

Le script télécharge les fichiers dans `./carte-espace`, demande où sont les disques et qui peut voir la page, puis lance deux conteneurs après ton accord. Pour le lire avant : [install.sh](install.sh).

Selon ta configuration, Docker demande les droits d'administration : remplace alors `sh` par `sudo sh`.

### À partir du ZIP

Décompresse-le sur le serveur, ouvre un terminal dans le dossier et lance `sh install.sh`.

### À la main

1. `cp .env.example .env`
2. Remplis dans `.env` les trois réglages obligatoires : `DOSSIER_DISQUES`, `HOTES` et `ACCES`.
3. `docker compose up -d`

La première mesure prend quelques minutes, ou bien plus si les disques sont très occupés. Après un changement dans `.env`, relance `docker compose up -d`.

### Retirer

Dans le dossier `carte-espace` : `docker compose down -v`, puis supprime le dossier.

## Fonctionnement

| Fichier | Rôle |
|---|---|
| `mesure.py` | Parcourt les disques et écrit `carte.json`. Python seul, sans dépendance. |
| `index.html` | La page : HTML, CSS et JavaScript, sans étape de construction. |
| `nginx.conf.template` | Sert la page et limite l'accès. |
| `docker-compose.yml` | Assemble les deux conteneurs. |
| `install.sh` | Prépare les réglages et lance le tout. |

- Chaque sous-dossier direct de `DOSSIER_DISQUES` où un disque est monté devient un disque de la carte. S'il n'y en a aucun, le dossier est mesuré d'un bloc.
- La mesure se fait chaque heure, et le bouton « Mesurer maintenant » en demande une tout de suite (une par minute au plus). Elle fait des pauses pour laisser le disque aux autres programmes.
- Les tailles sont celles réellement occupées sur le disque. Un fichier lié à plusieurs endroits (lien physique) n'est compté qu'une fois. Les éléments de moins de 20 Mo sont regroupés.
- « Système » est le disque où Docker range ses données.

## Sécurité

- La mesure lit les noms et les tailles, pas le contenu des fichiers. Les disques sont montés en lecture seule et ce conteneur n'a pas de réseau.
- La page montre les noms de tes dossiers, sans mot de passe : seul `ACCES` la protège. Ne l'ouvre pas sur Internet ; pour un accès à distance, passe par un VPN.
- La page charge sa police depuis Google Fonts. Retire la ligne `fonts.googleapis.com` de `index.html` pour l'éviter.

## En cas de problème

- **« 403 Forbidden »** : ton appareil n'est pas dans `ACCES`. Son adresse apparaît dans `docker compose logs page`.
- **La connexion se ferme sans réponse** : l'adresse tapée n'est pas dans `HOTES`.
- **« Première mesure en cours » ne s'arrête pas** : regarde `docker compose logs mesure`.
- **« is not a shared or slave mount »** : mets `PROPAGATION=` (vide) dans `.env`, puis relance `docker compose up -d`.
- **Btrfs ou ZFS** : non testé (seulement ext4). Chaque sous-volume peut apparaître comme un disque.

## Licence

[MIT](LICENSE)
