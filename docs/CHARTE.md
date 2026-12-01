# Charte graphique — RinoChat

## 1. Règles absolues

### 1.1 Mobile-First Obligatoire

> **Toute l'application doit être conçue avec une approche mobile-first.**
> Cette règle s'applique à tout développement, toute modification et tout agent IA travaillant sur RinoChat.

**Principes mobile-first :**
- Concevoir d'abord pour les écrans mobiles (< 640px)
- Utiliser les classes Tailwind mobile-first (ex: `class="w-full md:w-1/2"`)
- Éviter les layouts fixes qui ne s'adaptent pas
- Tester sur mobile avant desktop
- Utiliser des breakpoints progressifs: `sm:`, `md:`, `lg:`, `xl:`, `2xl:`

**Breakpoints Tailwind :**
- `default`: < 640px (mobile)
- `sm:`: ≥ 640px (grand mobile)
- `md:`: ≥ 768px (tablet)
- `lg:`: ≥ 1024px (desktop)
- `xl:`: ≥ 1280px (grand desktop)
- `2xl:`: ≥ 1536px (écran large)

### 1.2 Variables CSS et Couleurs

> **Jamais de couleur ou de police en dur dans les templates ou les fichiers CSS des apps.**
> Toujours utiliser les variables CSS définies dans `static/css/base.css` ou les classes Tailwind CSS configurées.

Les templates injectent uniquement des classes utilitaires Tailwind CSS ou des classes Daisy UI. La valeur concrète (couleur, taille, police) est portée par :
- Les variables CSS de `base.css` (pour les couleurs personnalisées)
- La configuration Tailwind CSS dans `base.html` (qui fait le pont avec les variables CSS)
- Les thèmes Daisy UI configurés avec les couleurs de la charte graphique

---

## 2. Palette de couleurs

### Mode clair (`:root`)

| Variable CSS | Valeur hex | Usage |
|--------------|-----------|-------|
| `--color-bg` | `#F4F6F7` | Fond général neutre (zéro teinte bleue) |
| `--color-surface` | `#FFFFFF` | Cartes, panneaux, bulles reçues |
| `--color-surface-alt` | `#EBEEF0` | Fond secondaire (inputs, états hover) |
| `--color-primary` | `#00A8C6` | Accent principal Cyan pur (boutons, anneau statut) |
| `--color-primary-dark` | `#0089A3` | Hover / focus sur primaire |
| `--color-primary-light` | `#E0F9FD` | Fond léger accent (badges, conversation active) |
| `--color-bubble-out` | `#00A8C6` | Bulle message envoyé (fond) |
| `--color-bubble-out-text` | `#FFFFFF` | Texte bulle envoyée |
| `--color-bubble-in` | `#FFFFFF` | Bulle message reçu (fond) |
| `--color-bubble-in-text` | `#111820` | Texte bulle reçue |
| `--color-text` | `#111820` | Texte principal (fort contraste) |
| `--color-text-secondary` | `#52606D` | Texte secondaire, timestamps, placeholders |
| `--color-border` | `#D5DCE0` | Séparateurs, bordures nettes |
| `--color-sidebar` | `#0A161A` | Rail latéral charbon neutre (fait ressortir le cyan) |
| `--color-danger` | `#DC2626` | Erreurs, blocage, suppression |
| `--color-warning` | `#D97706` | Avertissements |
| `--color-info` | `#2563EB` | Liens, indicateurs d'information |
| `--color-success` | `#16A34A` | Confirmations, succès |
| `--color-overlay` | `rgba(0,0,0,0.45)` | Modales, overlays plein écran |

### Mode sombre (`[data-theme="dark"]`)

| Variable CSS | Valeur hex | Usage |
|--------------|-----------|-------|
| `--color-bg` | `#0E1214` | Fond général charbon neutre |
| `--color-surface` | `#151B1E` | Cartes, panneaux |
| `--color-surface-alt` | `#1D2529` | Fond secondaire (inputs, hover) |
| `--color-primary` | `#22D3EE` | Accent principal Cyan pur |
| `--color-primary-dark` | `#00A8C6` | Hover / focus |
| `--color-primary-light` | `#0F2E36` | Fond léger accent |
| `--color-bubble-out` | `#22D3EE` | Bulle message envoyé (fond) |
| `--color-bubble-out-text` | `#0A161A` | Texte bulle envoyée |
| `--color-bubble-in` | `#1D2529` | Bulle message reçu (fond) |
| `--color-bubble-in-text` | `#F1F5F6` | Texte bulle reçue |
| `--color-text` | `#F1F5F6` | Texte principal |
| `--color-text-secondary` | `#94A3A8` | Texte secondaire |
| `--color-border` | `#28343A` | Séparateurs, bordures |
| `--color-danger` | `#EF4444` | Erreurs |
| `--color-warning` | `#F59E0B` | Avertissements |
| `--color-info` | `#3B82F6` | Liens |
| `--color-success` | `#22C55E` | Confirmations, succès |
| `--color-overlay` | `rgba(0,0,0,0.65)` | Overlays |

---

## 3. Typographie

### 3.1 Polices disponibles

| Famille | Variable CSS | Valeur `data-font` | Source |
|---------|-----------|--------------------|--------|
| Inter | `--font-family` → `'Inter', sans-serif` | `inter` | Google Fonts |
| Nunito | `--font-family` → `'Nunito', sans-serif` | `nunito` | Google Fonts |
| Mulish | `--font-family` → `'Mulish', sans-serif` | `mulish` | Google Fonts |
| Source Sans 3 | `--font-family` → `'Source Sans 3', sans-serif` | `source_sans` | Google Fonts |

**Police par défaut :** Inter.

### 3.2 Police configurable par l'utilisateur

La police est un paramètre utilisateur stocké dans `UserSettings.font_family` (valeurs : `inter`, `nunito`, `mulish`, `source_sans`).

Le template de base applique la police via l'attribut `data-font` sur le `<body>` :

```html
<body data-theme="{{ request.user.settings.theme }}"
      data-font="{{ request.user.settings.font_family }}">
```

Dans `static/css/base.css`, chaque valeur de `data-font` surcharge `--font-family` :

```css
:root { --font-family: 'Inter', sans-serif; }

body[data-font="nunito"]      { --font-family: 'Nunito', sans-serif; }
body[data-font="mulish"]      { --font-family: 'Mulish', sans-serif; }
body[data-font="source_sans"] { --font-family: 'Source Sans 3', sans-serif; }
```

Tout élément utilise `font-family: var(--font-family)` — jamais une valeur littérale.

### 3.3 Échelle typographique

| Variable CSS | Valeur | Usage |
|--------------|--------|-------|
| `--font-size-xs` | `0.75rem` | Timestamps, labels secondaires |
| `--font-size-sm` | `0.875rem` | Texte secondaire, métadonnées |
| `--font-size-base` | `1rem` | Corps de texte, messages |
| `--font-size-md` | `1.125rem` | Titres de conversation |
| `--font-size-lg` | `1.25rem` | Titres de section |
| `--font-size-xl` | `1.5rem` | Titres de page |

---

## 4. Framework CSS

### 4.1 Tailwind CSS + Daisy UI

RinoChat utilise **Tailwind CSS** avec **Daisy UI** comme framework CSS principal.

- **Tailwind CSS** : Framework utility-first pour le styling rapide
- **Daisy UI** : Bibliothèque de composants au-dessus de Tailwind (boutons, formulaires, cartes, etc.)
- **Configuration** : Les couleurs personnalisées de RinoChat sont mappées dans la configuration Tailwind dans `base.html`

### 4.2 Utilisation dans les templates

Dans les templates Django, utiliser les classes Tailwind et Daisy UI :

```html
{# Exemple : carte avec formulaire #}
<div class="card bg-surface shadow-xl">
  <div class="card-body">
    <h2 class="card-title text-primary">Titre</h2>
    <form class="space-y-4">
      <div class="form-control">
        <label class="label">
          <span class="label-text text-text">Label</span>
        </label>
        <input class="input input-bordered bg-surface-alt border-border text-text" type="text">
      </div>
      <button class="btn btn-primary bg-primary hover:bg-primary-dark">Bouton</button>
    </form>
  </div>
</div>
```

### 4.3 Classes Tailwind personnalisées

Les classes suivantes sont configurées pour utiliser les variables CSS :

- `bg-bg` : Fond général
- `bg-surface` : Surface principale (cartes, panneaux)
- `bg-surface-alt` : Surface secondaire (inputs, sidebar)
- `text-primary` / `text-primary-dark` / `text-primary-light` : Couleurs d'accent
- `text-text` / `text-text-secondary` : Texte principal et secondaire
- `border-border` : Bordures
- `text-danger` / `text-warning` / `text-info` / `text-success` : États

### 4.4 Composants Daisy UI

Utiliser les composants Daisy UI avec les classes personnalisées :

- `card` : Cartes conteneur
- `btn` : Boutons (ajouter `btn-primary`, `btn-danger`, etc.)
- `input` : Champs de formulaire (ajouter `input-bordered`)
- `form-control` + `label` : Groupes de formulaire
- `alert` : Messages d'alerte (ajouter `alert-error`, `alert-success`, etc.)
- `link` : Liens (ajouter `link-primary`)

---

## 5. Classes CSS disponibles (legacy)

Ces classes sont définies dans `static/css/base.css` et utilisables directement dans les templates.

| Classe | Usage |
|--------|-------|
| `.btn` | Bouton d'action principal (utilise `--color-primary`) |
| `.btn-danger` | Bouton destructif (utilise `--color-danger`) |
| `.btn-ghost` | Bouton secondaire sans fond |
| `.bubble` | Bulle de message — ajouter `.bubble--out` (envoyé) ou `.bubble--in` (reçu) |
| `.card` | Conteneur surface avec ombre légère |
| `.avatar` | Image de profil circulaire — variantes `.avatar--sm`, `.avatar--md`, `.avatar--lg` |
| `.field` | Champ de formulaire (input, textarea) |
| `.field--error` | État d'erreur sur un champ |
| `.badge` | Compteur de messages non lus |
| `.divider` | Séparateur horizontal |
| `.overlay` | Fond semi-transparent pour modales |

---

## 5. Espacement et rayons

| Variable CSS | Valeur | Usage |
|--------------|--------|-------|
| `--radius-sm` | `4px` | Champs, petits éléments |
| `--radius-md` | `8px` | Cartes, boutons |
| `--radius-lg` | `16px` | Bulles de messages |
| `--radius-full` | `9999px` | Avatars, badges |
| `--spacing-xs` | `4px` | Micro-espacement |
| `--spacing-sm` | `8px` | Espacement compact |
| `--spacing-md` | `16px` | Espacement standard |
| `--spacing-lg` | `24px` | Espacement large |
| `--spacing-xl` | `32px` | Espacement section |
