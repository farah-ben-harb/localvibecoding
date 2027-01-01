# ADR 0017 — Mesures privées et agrégées

Décision pour le profil Ubuntu. Conserver les tableaux historiques et ajouter
un tableau dédié au portail. Observer le réseau à l'entrée des agents pour
mesurer la durée du flux et distinguer les refus. Employer un collecteur séparé
pour les sondes afin que leur latence reste hors du chemin d'inférence.

Le [guide de supervision](../portal-observability.md) définit les mesures et
leurs limites. L'absence de données GPU ou de compteurs de tokens reste visible.
Une panne de supervision ne modifie pas la décision d'admission. La validation
de la coordination appartient au worker. Pour revenir en arrière, retirer les
deux cibles de supervision et désactiver les options de collecte.
