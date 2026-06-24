# Conventions — RinoChat

## 1. Structure interne de chaque app

Chaque app Django suit cette structure obligatoire :

```
app/
├── migrations/
├── models/
│   ├── __init__.py      ← exporte tous les modèles
│   └── nom_modele.py    ← un fichier par modèle
├── serializers/
│   ├── __init__.py
│   └── nom_serializer.py
├── services/
│   ├── __init__.py
│   └── nom_service.py   ← logique métier, jamais dans les vues
├── views/
│   ├── __init__.py
│   └── nom_view.py
├── tests/
│   ├── __init__.py
│   ├── test_models.py
│   ├── test_services.py
│   └── test_views.py
├── admin.py
├── apps.py
└── urls.py
```

## 2. Nommage

| Élément | Convention | Exemple |
|---------|-----------|---------|
| Modèle | `PascalCase`, singulier | `ConversationParticipant` |
| Serializer | `NomModeleSerializer` | `MessageSerializer` |
| Vue (CBV) | `NomActionView` | `ConversationListView` |
| Vue (FBV API) | `nom_action` | `send_message` |
| Service | `NomService` ou fonction `verb_noun` | `MessageService`, `create_conversation` |
| Tâche Celery | `snake_case`, verbe d'action | `expire_statuses`, `process_account_deletion` |
| Consumer WS | `NomConsumer` | `ChatConsumer` |
| Template | `app/action.html` | `chat/conversation_detail.html` |
| URL name | `app:action` | `chat:conversation-detail` |
| Fichier de migration | généré par Django, ne jamais renommer |  |

## 3. Patterns interdits

- **Jamais de logique métier dans les vues** — les vues appellent des services, pas l'inverse.
- **Jamais d'import circulaire entre apps** — utiliser des signaux Django ou passer par `core/`.
- **Jamais de `select_related` / `prefetch_related` oublié** — toute queryset exposée en liste doit être optimisée.
- **Jamais de raw SQL** sauf dans les migrations ou services de recherche full-text explicitement documentés.
- **Jamais de `print()`** en dehors des scripts de gestion ; utiliser `logging`.
- **Jamais de couleur ou police en dur dans les templates** — toujours les variables CSS de `static/css/base.css` (voir `docs/CHARTE.md`).
- **Jamais de secret dans le code source** — tout dans `.env`, référencé via `django-environ` ou `os.environ`.

## 4. Workflow TDD

1. **Red** — écrire le test qui échoue avant d'écrire le code.
2. **Green** — écrire le minimum de code pour faire passer le test.
3. **Refactor** — nettoyer sans casser les tests.

Règles :
- Les tests unitaires couvrent les **services** en priorité (logique métier pure).
- Les tests d'intégration couvrent les **vues** et **consumers** via le client Django et `WebsocketCommunicator`.
- Cible de couverture : ≥ 70 % sur `chat/`, `accounts/`, `statuses/`.
- Fichiers de test dans `app/tests/`, préfixés `test_`.
- Fixtures partagées dans `tests/factories/` (factory_boy).
- Lancer les tests : `pytest` depuis la racine.

## 5. Modèles

- Toujours hériter de `models.Model` — pas de modèle abstrait sauf dans `core/`.
- Les clés primaires sont des `UUIDField(default=uuid.uuid4, editable=False)`.
- Les champs `created_at` / `updated_at` utilisent `auto_now_add` / `auto_now`.
- Les `choices` sont définis comme `TextChoices` dans `core/enums.py` et importés dans les modèles.
- Toute contrainte d'unicité composite est déclarée dans `Meta.constraints` avec un nom explicite.

## 6. Serializers (DRF)

- Un serializer par modèle, dans `app/serializers/`.
- Les serializers de liste (`List`) sont distincts des serializers de détail (`Detail`).
- Validation métier dans les services, pas dans `validate_*` des serializers (sauf validation de format).

## 7. Sécurité et permissions

- Toute vue API hérite d'`IsAuthenticated` par défaut.
- Les permissions objet (ex. : appartenir à la conversation) sont dans `app/permissions.py`.
- CSRF activé sur toutes les vues mutantes HTTP ; WebSocket authentifié via session Django à la connexion.
- Rate limiting avec `django-ratelimit` sur les endpoints d'auth et d'upload.

## 8. Git

- Branches : `feat/`, `fix/`, `chore/`, `docs/` — ex. `feat/chat-websocket`.
- Commits : conventionnel — `feat(chat): add message delivery status`.
- Pas de commit direct sur `main` ; PR obligatoire.
