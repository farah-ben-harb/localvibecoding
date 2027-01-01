# Campagne à 30 étudiants

Protocole à exécuter sur une machine réservée et après autorisation.
La [méthode de charge historique](load-testing-methodology.md) sert de
référence. Son lanceur vise le laboratoire local. Le parcours partagé
utilise exclusivement l'origine HTTPS des agents. Une adaptation du
générateur à cette origine et à sa CA devra être vérifiée avant tout essai
automatisé sur le campus. La campagne peut aussi être conduite avec les
postes pilotes et le guide utilisateur.

## Préparer une série

1. Relever les caractéristiques de la machine, les GPU et leurs mémoires
   libres, les versions, les paramètres du moteur et les limites du réseau.
   Documenter les performances à froid puis à chaud. Conserver un modèle,
   une quantification et un contexte par série.
2. Choisir les exercices et l'évaluateur d'après le [protocole agents](machine5-agent-benchmark.md).
   Séparer les scénarios texte, code et MCP. Mesurer Claude Code en priorité.
   Requalifier OpenCode dans une série distincte.
3. Attribuer une identité et une clé par participant. Garder une seule
   requête simultanée par identité. Relever les quotas, le plafond par IP
   et les éventuelles adresses partagées. Une limite Nginx de 12 connexions
   par IP peut affecter les postes derrière une même traduction d'adresse.
   Documenter cette contrainte avant de conclure sur la capacité GPU.
4. Définir avec les encadrants les seuils de qualité, débit, latence, VRAM
   et erreurs. Planifier les pauses et la révocation. Prévoir des fenêtres
   distinctes pour le test de saturation volontaire et les exercices normaux.

## Paliers

À chaque palier, synchroniser le départ et réaliser cinq demandes
séquentielles par étudiant. Les nombres ci-dessous sont des volumes prévus.
Vérifier la validité des clés et les ressources avant chaque départ.
Prolonger la pause jusqu'à stabilisation, puis décider du palier suivant.

| Étudiants | Demandes prévues | Objectif |
| ---: | ---: | --- |
| 1 | 5 | Référence à chaud et contrôle des réponses |
| 5 | 25 | Isolation des comptes et premières files |
| 10 | 50 | Débit cumulé et cohérence des compteurs |
| 15 | 75 | Effet de la concurrence et limites réseau |
| 20 | 100 | Pression mémoire et stabilité |
| 25 | 125 | Marges de capacité et qualité |
| 30 | 150 | Objectif pédagogique, sous réserve des paliers précédents |

Consigner les tentatives effectivement lancées. Les 530 demandes prévues
excluent le préchauffage et les tests de refus. Toute modification du
modèle, du profil ou des quotas ouvre une nouvelle série.

## Mesures et décisions

| Indicateur | Méthode et critère à faire valider |
| --- | --- |
| Qualité | Succès de l'exercice selon l'évaluateur, tests de code et exactitude des appels MCP. Rapporter réussites sur tentatives par tâche. |
| Latence | Chronométrer la requête jusqu'au dernier fragment. Calculer médiane et p95 des succès. Rapporter aussi les délais dépassés. |
| TTFT | Délai jusqu'au premier fragment utile, hors en-têtes et métadonnées. Indiquer la méthode du client ou du moteur. |
| Débit | Requêtes réussies et tokens de sortie par seconde sur la durée du palier. Préciser le nombre d'échantillons avec usage. |
| GPU | Pic de VRAM et utilisation par carte, marge avant saturation, file de requêtes et occupation du cache KV. |
| Erreurs | Compter 4xx, 5xx, délais, flux incomplets et réponses incorrectes. Distinguer les 429 attendus du test de quota. |
| Isolation | Contrôler les droits de chaque identité et l'absence de génération pour les refus. Vérifier les statistiques du portail. |

Suspendre sur perte de coordination, accès indu, fuite, saturation, erreur
mémoire, indisponibilité du moteur ou passage sous 4 Gio de RAM libre.
N'augmenter la charge que si les critères convenus sont respectés.
Consigner les paliers interrompus et les observations manquantes.
Le rapport doit identifier le dernier palier acceptable, la cause des
échecs et les limites de reproductibilité. Les seuils de service et la
capacité GPU restent à confirmer sur place.
