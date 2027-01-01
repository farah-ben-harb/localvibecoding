# LocalVibeCoding AI • Dossier de déploiement ESIGELEC

**État de la préparation** — La qualification CPU Ubuntu a validé Claude
Code CLI avec Qwen3 1.7B et l'intégration du portail. OpenCode reste une
alternative expérimentale. La [recette détaillée](portal-e2e-ubuntu.md)
conserve deux HTTP 200 avec contenu incorrect sur le dernier essai et
la variation observée sur la réponse arithmétique. Le laboratoire, la
recette CI et le profil prévu pour la machine 5 ont chacun leur périmètre.

La mise en service dépend de l'inventaire matériel, des autorisations, des
paramètres OIDC, du réseau et de la recette sur place. La capacité à 30
étudiants demeure un objectif à mesurer.

## Documents de référence

| Usage | Documents |
| --- | --- |
| Conception | [Architecture et flux](esigelec-architecture.md) · [ADR](adr/0018-ubuntu-deployment.md) |
| Installation | [Ubuntu, prérequis, exploitation et retour arrière](ubuntu-deployment.md) |
| Utilisation | [Étudiant et administrateur](esigelec-usage.md) · [Démonstration locale](portal-guide.md) |
| Sécurité | [Politique](../security/SECURITY.md) · [Menaces](portal-threat-model.md) · [HTTPS](portal-https.md) · [OIDC](portal-oidc.md) |
| Exploitation | [Supervision](portal-observability.md) · [Reprise Redis](adr/0013-portal-redis-coordination.md) · [Contrats du portail](portal-litellm-client.md) |
| Recette | [Traçabilité et cahier d'essai](esigelec-acceptance.md) · [CI](portal-devsecops.md) |
| Campagne | [GPU et modèles](gpu-qualification-plan.md) · [Agents](machine5-agent-benchmark.md) · [Charge de 1 à 30 étudiants](esigelec-load.md) · [OpenCode](portal-e2e-machine5.md) |

## Informations et autorisations à obtenir

| Responsable | À confirmer avant intervention |
| --- | --- |
| Encadrants | Périmètre pédagogique, exercices autorisés, qualité minimale, temps de réponse souhaités, utilisateurs pilotes, calendrier et critères d'arrêt. |
| Administrateurs de la machine 5 | Créneau, accès nominatif, droits d'installation, inventaire CPU/RAM/disque, GPU et VRAM par carte, topologie, versions pilotes/CUDA, ressources réservées et services déjà présents. |
| Équipe réseau | Deux DNS, adresse du serveur, réseau de gestion, exposition 443, règles locales et IPv6, sorties OIDC, accès distant d'administration et procédure de contrôle. |
| Équipe identité | Émetteur, client confidentiel, callback, chemins d'autorisation, échange et JWKS, algorithme, CA, durée de session, sujet stable, groupes, attribution des rôles et départs. |
| Sécurité et protection des données | Certificats, coffre, rotation des secrets, données acceptées dans les prompts, durée de rétention, accès aux journaux, incident et conservation des preuves. |
| Exploitants | Stockage chiffré, sauvegardes, seuils, notifications, objectifs de reprise, procédure de restauration et responsables de la décision de retour arrière. |
| Référent IA | Modèles disponibles et licences, empreintes, versions vLLM et LLMFit, droits d'usage, dépendances et binaires approuvés, choix de quantification et outils MCP. |

## Checklist sur site

- [ ] Obtenir l'accord écrit, un créneau et un responsable de décision. Vérifier les PR approuvées, le commit et la CI.
- [ ] Inventorier sans modification les ressources, services, ports, comptes et modèles. Sauvegarder la configuration initiale.
- [ ] Confirmer les réservations, la politique réseau, l'absence de route de repli cloud et la disponibilité du stockage.
- [ ] Vérifier les distributions, empreintes, licences et versions. Sélectionner un modèle local et valider sa correspondance avec l'alias.
- [ ] Exécuter le diagnostic Ubuntu, vérifier les unités, les droits et la séparation des secrets.
- [ ] Préparer le profil privé et la restauration sur volumes distincts. Contrôler les migrations et l'intégrité.
- [ ] Valider les deux noms et la chaîne TLS. Tester depuis les réseaux étudiant et gestion. Vérifier les refus administratifs.
- [ ] Configurer l'émetteur approuvé et deux sujets de test. Vérifier les rôles, la révocation et les sessions.
- [ ] Vérifier les sondes, les alertes, le flux SSE, le refus sur panne Redis et la reprise.
- [ ] Qualifier Claude Code et MCP avec le modèle choisi. Requalifier OpenCode séparément.
- [ ] Tester le profil approuvé par paliers. Arrêter en cas de violation des contrôles ou de saturation.
- [ ] Révoquer les clés temporaires, vérifier leur invalidation et fermer les profils. Consigner les résultats et les échecs.
- [ ] Obtenir l'accord d'ouverture sur la capacité mesurée. En cas de blocage, garder l'entrée fermée et appliquer le retour arrière.

## Décision de mise en service

Une fiche de validation associe le commit, les versions, les preuves, la
capacité approuvée, les réserves et les responsables. Un résultat absent
reste indisponible. Le dépassement d'un seuil de sécurité, un accès interétudiant
ou une perte de coordination impose la suspension des admissions. Les tests de
charge et la mise en service exigent des autorisations distinctes.
