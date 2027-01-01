# LocalVibeCoding AI v1.1.0-rc.1

**Candidat pour la qualification institutionnelle. Publication en attente de validation.**

Les sept PR des phases 11 à 17 ont été intégrées dans `main`.
La [révision fonctionnelle](https://github.com/farah-ben-harb/localvibecoding/commit/2f723da8a3f0e10059d113604622a5a75f3265a3) a passé
la CI et les trois recettes Ubuntu. Le candidat y ajoute les notes,
le bilan et la documentation de revue.

## Fonctionnalités

- Portail FastAPI, catalogue, droits, clés virtuelles et consommation par identité.
- LiteLLM avec administration privée, PostgreSQL et coordination Redis TLS persistante.
- Nginx HTTPS, origines distinctes, filtrage des routes, SSE et restrictions réseau.
- OIDC avec PKCE, rôles locaux, invalidation des sessions et révocation.
- Supervision privée, alertes, profil Ubuntu hors ligne et reprise sur volumes séparés.

## Résultats et limites

Claude Code CLI est qualifié sur le profil CPU Ubuntu avec Qwen3 1.7B.
OpenCode demeure expérimental après deux échecs de contenu en HTTP 200.
Le [rapport historique](https://github.com/farah-ben-harb/localvibecoding/blob/2f723da8a3f0e10059d113604622a5a75f3265a3/docs/portal-e2e-ubuntu.md)
conserve les essais négatifs et la variabilité de la réponse arithmétique.

Les tests finaux ont confirmé les refus 429 après rotation, le refus 503
durant la panne Redis, la reprise après expiration et la restauration des
trois stockages. Les contrôles OIDC ont utilisé une autorité de test.
L’installation institutionnelle, l’IdP réel, les performances GPU et la
capacité à 30 étudiants restent à qualifier.

## Revue et installation

Consulter le [dossier ESIGELEC](https://github.com/farah-ben-harb/localvibecoding/blob/2f723da8a3f0e10059d113604622a5a75f3265a3/docs/esigelec-readiness.md),
le [guide Ubuntu](https://github.com/farah-ben-harb/localvibecoding/blob/2f723da8a3f0e10059d113604622a5a75f3265a3/docs/ubuntu-deployment.md)
et le [cahier de recette](https://github.com/farah-ben-harb/localvibecoding/blob/2f723da8a3f0e10059d113604622a5a75f3265a3/docs/esigelec-acceptance.md).
La procédure de retour arrière exige des volumes privés et une sauvegarde
validée. L’ouverture du service dépend des autorisations de l’établissement.

[CI](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53165756583) · [HTTPS](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53165815448) · [Quotas](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53165819421) · [Restauration](https://github.com/farah-ben-harb/localvibecoding/actions/runs/53165823588)
