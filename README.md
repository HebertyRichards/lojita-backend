# Loja: backend

REST API of an e-commerce, built with FastAPI. The site is in [lojita](https://github.com/HebertyRichards/lojita).

> **Work in progress.** This README describes the target stack. The current code still uses the previous database, login and photo provider, which steps 2 and 3 of the [release plan](docs/PRD.md) replace. Until then, the setup below does not run end to end.

- [Business rules and release plan](docs/PRD.md)
- [Technical decisions](docs/adr/README.md)
- [Vocabulary](CONTEXT.md)
- [Rules for working on the code](AGENTS.md)

## Tech stack

| | |
|---|---|
| Framework | FastAPI (ASGI) |
| Language | Python 3.12 |
| Validation | Pydantic v2 |
| Database | Neon Postgres, with SQLAlchemy 2 and Alembic |
| Login | Own accounts, with a 1-hour JWT and a single-use refresh token, both in HttpOnly cookies |
| Photos | Cloudinary, after Pillow reduces them to WebP |
| Payment | Stripe, with our own checkout page in the site and the webhook processed here |
| Shipping | Melhor Envio: quote, label and tracking |
| Email | Resend, over HTTPS |
| Hosting | Railway, on the private network |

## Setup

```bash
python -m venv .venv
source .venv/bin/activate      # Linux and macOS
.venv\Scripts\activate         # Windows

pip install -r requirements.txt

# create the .env file with the variables below

uvicorn main:app --reload
```

The API runs at [http://localhost:8000](http://localhost:8000), with interactive docs at [http://localhost:8000/docs](http://localhost:8000/docs).

## Environment variables

| Variable | Required | From step | Description |
|---|---|---|---|
| `DATABASE_URL` | yes | 2 | Neon address with the connection pool, used by the application |
| `DATABASE_URL_DIRECT` | yes | 2 | Neon direct address, used only by migrations |
| `FRONTEND_URL` | yes | now | Public address of the site, used in email links |
| `CORS_ORIGINS` | yes | now | JSON list, such as `["http://localhost:3000"]` |
| `JWT_SECRET` | yes | 2 | Signs the access token. Random, at least 32 bytes, different in each environment |
| `RESEND_API_KEY` | yes | 2 | Resend key |
| `EMAIL_FROM` | yes | 2 | Sender address |
| `CLOUDINARY_URL` | yes | 3 | Cloudinary address with its credentials |
| `STRIPE_SECRET_KEY` | yes | 7 | Stripe key; a test key until the store opens |
| `STRIPE_PUBLISHABLE_KEY` | yes | 7 | Stripe's public key, handed to the checkout page. From the same account and mode as the secret one |
| `STRIPE_WEBHOOK_SECRET` | yes | 7 | Verifies the Stripe notifications |
| `MELHOR_ENVIO_CLIENT_ID` | yes | 7 | Our application in Melhor Envio; the test one until the store opens |
| `MELHOR_ENVIO_CLIENT_SECRET` | yes | 7 | Its secret |
| `MELHOR_ENVIO_TOKEN_KEY` | yes | 7 | Encrypts, in the database, the access Melhor Envio gives us. Random, different in each environment |
| `REDIS_URL` | no | until 3 | The old cache. In step 3 it leaves the API; the site has its own |

## Existing endpoints

Cart, orders, payment, offers and banners do not exist yet. `STAFF` means admin or founder.

### Auth: `/api/auth`

| Method | Path | Access | Description |
|---|---|---|---|
| POST | `/register` | public | Creates a customer account |
| POST | `/login` | public | Signs in |
| POST | `/logout` | signed in | Signs out |
| GET | `/session` | signed in | Data of the signed-in person |
| POST | `/recover-password` | public | Sends the recovery link |
| POST | `/reset-password` | recovery link | Sets a new password |
| PUT | `/change-password` | signed in | Changes the password |

### Categories: `/api/categories`

| Method | Path | Access | Description |
|---|---|---|---|
| GET | `/` | public | Lists the categories |
| GET | `/{slug}` | public | One category |
| POST | `/` | STAFF | Creates |
| PUT | `/{slug}` | STAFF | Updates |
| DELETE | `/{slug}` | STAFF | Deletes |

### Products: `/api/products`

| Method | Path | Access | Description |
|---|---|---|---|
| GET | `/` | public | Paginated list (`search`, `category_id`, `page`, `limit`) |
| GET | `/{slug}` | public | One product |
| POST | `/` | STAFF | Creates |
| PUT | `/{slug}` | STAFF | Updates |
| POST | `/{slug}/image` | STAFF | Uploads the photo |
| DELETE | `/{slug}` | STAFF | Deletes |

### Admin: `/api/admin`

| Method | Path | Access | Description |
|---|---|---|---|
| GET | `/users` | STAFF | Lists the accounts |
| PATCH | `/users/{id}/role` | FOUNDER | Changes a role |
| DELETE | `/users/{id}` | FOUNDER | Deletes an account |

## Deploy

Railway, in the same project as the site and without a public domain ([ADR 0001](docs/adr/0001-site-and-api-on-railway-with-a-private-api.md)). The deploy has not been tested yet.

```bash
uvicorn main:app --host 0.0.0.0 --port $PORT
```
