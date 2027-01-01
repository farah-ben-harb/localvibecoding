# ADR 0018 — Profil Ubuntu préparé hors ligne

Le [profil Ubuntu](../ubuntu-deployment.md) utilise des unités distinctes,
une entrée TLS unique et des comptes locaux dédiés. Le moteur n'a accès
qu'aux poids locaux. Le choix de vLLM et de la quantification dépend du
matériel réel. Le verrou du moteur doit être validé séparément du portail.

Conserver l'état du portail dans SQLite avec un seul processus FastAPI,
l'activité dans PostgreSQL et la coordination dans Redis TLS avec AOF.
Le canal administratif seul traduit le secret du portail en clé maître.
Le worker valide l'origine interne et la coordination à chaque admission.
Toute nouvelle instance Redis exige une validation avant reprise.

L'arrêt des écritures et un jeu de sauvegarde cohérent simplifient la reprise
sur un hôte unique. Cette décision impose une interruption planifiée et
un contrôle humain au redémarrage de Redis. Les objectifs de reprise et
la disponibilité devront être convenus avec l'école.

## État du candidat v1.1.0-rc.1

Profil Ubuntu préparé. Le matériel, les versions du moteur et le démarrage effectif restent à valider. [PR #40](https://github.com/farah-ben-harb/localvibecoding/pull/40) · [Preuves et limites](../ubuntu-deployment.md) · [Rapport de synthèse](../esigelec-final-report.md).
