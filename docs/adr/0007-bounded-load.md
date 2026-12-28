# ADR 0007 — Charge bornée et restauration isolée

Décision proposée dans l’[issue #13](https://github.com/farah-ben-harb/localvibecoding/issues/13). Les [résultats](../phase9-validation.md) décrivent les essais.

## Contexte

Le PC partage ses ressources entre le modèle, LiteLLM, PostgreSQL, la supervision et les applications de l’utilisatrice. Un générateur à débit imposé peut accumuler des demandes lorsque le modèle ralentit. Restaurer directement sur la base active risquerait de remplacer les identités et les compteurs.

## Décision

Utiliser une boucle fermée par utilisateur, avec une seule requête simultanée par clé. Admettre progressivement les paliers sous contrôle mémoire et interrompre les demandes en cas de pression. Isoler les pannes d’Ollama dans un processus de test et restaurer l’instantané PostgreSQL dans un cluster temporaire sur un port distinct.

## Conséquences

Le débit mesuré dépend du rythme des réponses. Le protocole caractérise une tâche interactive répétée et ne mesure pas un débit d’arrivée imposé. La restauration vérifie les comptages sans modifier la base active. Les rôles, les permissions et la reprise de production nécessiteraient un exercice distinct.
