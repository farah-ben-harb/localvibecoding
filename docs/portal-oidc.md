# Phase 13 — Authentification OIDC de test

[ADR 0016](adr/0016-oidc.md) · [Contrat OIDC](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation) · [PKCE](https://www.rfc-editor.org/rfc/rfc7636) · [Tests](../portal/tests/test_oidc.py)

Le fournisseur fictif signe les jetons avec une clé RSA éphémère. Le transport HTTP de test est en mémoire. Le flux valide le code à usage unique et la preuve PKCE. L’application contrôle RS256, le `kid`, la clé publique, l’émetteur, l’audience, les dates, le sujet et le nonce. Le test négatif couvre la signature, les valeurs étrangères ou expirées, le rejeu et les comptes non associés.

```mermaid
sequenceDiagram
    participant B as Navigateur
    participant P as Portail
    participant I as Fournisseur de test
    B->>P: GET /api/oidc/start
    P-->>B: Cookie temporaire et redirection PKCE
    B->>I: Autorisation
    I-->>B: Code et state
    B->>P: GET /api/oidc/callback
    P->>I: Échange avec vérificateur
    I-->>P: Jeton signé
    P->>I: Lecture de la clé de signature
    P->>P: Validation et association du sujet
    P-->>B: Session locale et retour au portail
```

Le cookie temporaire est Secure, HttpOnly et SameSite=Lax pour le retour du navigateur. La session applicative reste Strict. Le vérificateur dérive du cookie et du state. La base conserve les empreintes des valeurs de liaison et le nonce pendant cinq minutes. Le retour consomme la réservation avant l’échange. Les routes de modification conservent les contrôles d’origine et CSRF.

## Configuration et limites

Instancier `portal.oidc.Provider` avec un émetteur HTTPS et un identifiant client déclarés côté serveur. Injecter le secret depuis un gestionnaire. Les chemins relatifs `authorize_path`, `token_path` et `jwks_path` sont configurables sur le même émetteur. Fournir l’autorité approuvée et le callback exact `https://<nom-portail>/api/oidc/callback`. Activer avec `create_app(..., oidc=provider)` et utiliser `bind` dans une transaction privée pour associer les sujets aux comptes préprovisionnés. Vérifier la correspondance avant toute attribution administrateur.

Le rôle local prévaut sur les attributs du fournisseur. À la désactivation, le portail coupe les sessions et révoque la clé active. Une opération concurrente peut imposer une vérification préalable. En cas d’échec de révocation, conserver le compte désactivé et vérifier la clé dans LiteLLM avant toute réactivation. Le logout coupe la session locale uniquement.

Avant la production, obtenir les paramètres du fournisseur ESIGELEC, les garanties de stabilité du sujet, la politique de groupes, la rotation des clés, la durée de vie des sessions et la procédure de départ. Le SSO institutionnel reste à qualifier. Les tests de laboratoire ne contactent aucun annuaire réel.
