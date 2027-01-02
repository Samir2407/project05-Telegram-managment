# Development

## Local setup

Needs Python 3.13 (`.python-version`) and uv. Docker is optional.

```bash
# Install Python dependencies from uv.lock
uv sync
# Create .env from the example; -n leaves an existing .env untouched
cp -n .env.example .env
# Apply database migrations
uv run python manage.py migrate
# Create an administrator login
uv run python manage.py createsuperuser
# Serve the web app at http://localhost:8000
uv run python manage.py runserver
# In a second terminal: publish posts and handle comments
uv run python manage.py runworker
# Install the Sass toolchain (only needed to edit SCSS)
npm install
# Compile core/scss/styles.scss to core/static/core/styles.css
npm run build:css
# Rebuild the same CSS on change
npm run dev:css
# Lint Python
uv run ruff check
# Run Django system checks
uv run python manage.py check
# Fill an empty database with demo data
uv run python manage.py seed_demo
```

Run the test suite with `uv run python manage.py test`.

## Layout

```
config/                  Django project
core/
  models.py              data model
  services.py            shared queries and comparisons
  generators.py          queries and templates that build draft posts from live data
  telegram.py            Telegram rendering and API
  worker.py              scheduled publishing and discussion listener
  views/                 screens
  forms.py               forms
  widgets.py             searchable selects
  middleware.py          environment guard and staff-only access
  management/commands/   runworker
  templates/core/        pages and fragments
  templates/core/generated/  translatable post generator texts
  scss/                  style sources
  static/core/           compiled CSS and JS
  locale/                translations
docs/                    this file
Dockerfile               image
compose.yaml             web + worker services
.env.example             required settings
```

## Design decisions

- **Views.** `core/views/` handles HTTP and forms only, one module per screen area.
- **Services.** `core/services.py` holds shared queries, display logic and the price-entry transaction.
- **Post generators.** One form and view handle promotion, price, basket and new-store drafts. They query the current data, set the draft's rubric, language and linked objects, render the text from `templates/core/generated/`, and never schedule or publish. The operator's top-N value is respected exactly; length checking stays in the post editor.
- **Telegram.** `core/telegram.py` owns post rendering and all Bot API calls; web and worker share it.
- **Worker.** `core/worker.py` orchestrates scheduled publishing and discussion events.
- **Async boundary.** Sync web views call `telegram.py` through its `@async_to_sync` wrappers; the asyncio worker wraps ORM calls in `sync_to_async`.
- **Append-only history.** Prices and promotions are new rows, never updates.
- **Price entry.** The Record price page has separate Price and Promotion modes, so a price and a promotion stay separate operations. Choosing a product/store pair without a listing creates it; an inactive listing is reactivated. Each mode writes only its own history rows.
- **Constraints.** Uniqueness, sequences, quantities and promo intervals are enforced by model constraints; master data is `PROTECT`ed, listing history cascades.
- **At-most-once publishing.** A conditional `scheduled → publishing` update is the claim and is never repeated; stale `publishing` rows fail at worker startup. 
- **SCSS.** Shared tokens and components live in `core/scss/styles.scss`; screen-specific styles live in `core/scss/screens/_<screen>.scss`, loaded from `styles.scss` with `meta.load-css` (add each new partial to that list). `npm run build:css` compiles `styles.scss` into `core/static/core/styles.css`, the stylesheet the app serves. Colors, spacing and other values come from `:root` tokens, not hard-coded literals. Classes use BEM kebab-case (`.block`, `.block__element`, `.block--modifier`), runtime state uses `.is-*`, and layout utilities stay unprefixed.
- **Chart.js.** Charts use Chart.js, vendored at `core/static/core/vendor/chart.umd.min.js` and served by the app; no CDN dependency.
- **Environment.** `.env` is a local-only convenience loaded with `os.environ.setdefault`; Compose provides the same variables in Docker. Missing `SECRET_KEY` or `TELEGRAM_*` shows the setup screen.
- **i18n.** English is the source; `core/locale` holds Russian and Uzbek catalogs. `core/i18n.py` pins Django's own date and validation strings so the Uzbek catalog can override them.
- **Docker.** One image runs web and worker with a shared `/app/data` volume; web migrates before serving, and the worker waits for its healthcheck.
