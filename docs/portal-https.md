# Phase 12 — Recette HTTPS sur Ubuntu

[Décision 0015](adr/0015-portal-https.md) · [Issue #31](https://github.com/farah-ben-harb/localvibecoding/issues/31) · [Workflow](../.github/workflows/portal-edge.yml)

Le [profil Nginx](../config/nginx/portal.conf) est produit par [portal.edge](../portal/edge.py). Le runner crée une autorité éphémère et deux certificats. Les noms `portail.lab.test` et `agents.lab.test` sont limités à l’espace réseau isolé. Le portail présente l’origine HTTPS de l’agent dans l’assistant. Le contrôle `/api/status` annonce le mode de l’application. La sonde `/health` reste privée.

```mermaid
flowchart LR
    S[Étudiant] -->|HTTPS 443| N[Nginx]
    N -->|portail.lab.test| P[FastAPI TLS 8766]
    N -->|agents.lab.test| A[Entrée agents 4103]
    P -->|canal authentifié| C[Administration TLS 4102]
    C --> L[LiteLLM 4101]
    A --> L
    L --> D[(PostgreSQL 55433)]
    L --> R[(Redis TLS 46379)]
    L --> F[Fournisseur déterministe 11436]
```

Le portail est accessible par sa propre origine. Les chemins d’administration du portail exigent le réseau de gestion et une session administrateur. Les API d’administration LiteLLM restent privées. La recette contrôle TLS, les méthodes, les chemins, l’isolement des étudiants, les en-têtes, la rotation et la révocation. Elle vérifie la réception progressive d’un flux SSE avant la fin de production. Les restrictions d’admission et la persistance Redis sont exercées avec des données fictives.

## Politique réseau à soumettre au service informatique

| Source | Destination autorisée | Condition |
|---|---|---|
| Réseaux étudiants et gestion | Nginx TCP 443 uniquement | Filtrage à l’entrée, deux noms DNS |
| Réseau de gestion | Routes administratives du portail | Authentification et RBAC |
| Nginx | FastAPI 8766, relais agents 4103 | Boucle locale, identité de processus |
| Portail | Service privé 4102 | TLS vérifié et identité de service |
| Relais et administration | Worker 4101 | Titre de canal privé |
| Worker | PostgreSQL, Redis TLS, moteur local | Ports dédiés, règles par service |
| Supervision | Cibles privées approuvées | Lecture seule, aucune donnée individuelle |

Refuser les autres flux, y compris IPv6 si non provisionné. Isoler les interfaces de gestion. Interdire l’accès direct aux moteurs, aux ports internes et aux services de supervision depuis les clients. Les futures sorties OIDC, DNS et synchronisation horaire exigent des destinations approuvées. Le [test réseau](../scripts/portal_recipe/student.py) vérifie un utilisateur distinct dans le namespace du runner. Les règles définitives dépendent des VLAN, adresses et politiques de l’école.

## Retour arrière

Fermer les admissions et laisser les flux en cours se terminer dans le délai prévu. Garder les bases, les clés et l’AOF. Rétablir les fichiers de la dernière configuration approuvée avec sa chaîne de certificats. Vérifier `nginx -t` puis recharger le service dédié. En l’absence de configuration sûre, conserver l’entrée fermée. Recontrôler les deux noms, les refus d’accès, les quotas et la santé des services privés avant réouverture.


## Historique des contrôles

- [Premier essai](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53128320375) arrêté sur un paquet Nginx absent du miroir. La recette utilise désormais les index Ubuntu signés actualisés.
- [Deuxième essai](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53128592144) arrêté sur l’accès du compte étudiant au script de test et une erreur Redis. La sonde passe par l’entrée standard. Les erreurs TLS transitoires entraînent une nouvelle vérification bornée, sans accepter un refus implicite.
- [Troisième essai](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53128815347) arrêté par le contrôle du PID d’écoute. La vérification inclut les workers descendants du maître Nginx.
- [Quatrième essai](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53129057675) avec TLS 1.3, tests de routes et refus de la session invalidée après modification des droits. Le scénario vérifie le 401 puis renouvelle la session.
- [Cinquième essai](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53129291580) avec émission de clé et contrôle réseau du compte étudiant. La liste de routes a refusé la rotation en 404 avant le contrôle de propriété. Les trois opérations de cycle de vie ont maintenant des expressions distinctes et un test de correspondance.

## Résultat du 1er janvier 2027

[Recette Ubuntu](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53129572166) · [Rapport expurgé](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53129572166/artifacts/18397581577) · `cdf40fd`.

Nginx 1.24.0, TLS 1.3 sur les deux noms et refus de la CA inconnue et du SNI inconnu. La sonde étudiante a confirmé l’accès au seul 443 parmi les ports testés. Les contrôles ont obtenu 401 sans session et après invalidation de clé, 403 pour l’accès interétudiant, CSRF, la clé maître et l’injection de canal, 404 pour l’administration LiteLLM et les chemins inattendus, 405 pour une méthode interdite, 413 pour les deux plafonds de taille, 429 avant et après rotation et 503 lors de la panne Redis. Le fournisseur déterministe a reçu deux demandes. Le flux SSE a été observé avant la fin de production. La recette a libéré tous les ports et révoqué les clés. Minimum de RAM disponible de 13 767 Mio. Les tests de laboratoire ne qualifient ni les certificats ni le réseau institutionnels.
