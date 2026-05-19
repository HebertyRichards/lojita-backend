# Loja — Backend

REST API de e-commerce construída com FastAPI e Supabase.

## Tech Stack

| | |
|---|---|
| Framework | FastAPI (ASGI) |
| Linguagem | Python 3.12 |
| Validação | Pydantic v2 |
| Banco | Supabase PostgreSQL (via PostgREST — sem ORM) |
| Auth | Supabase Auth — JWT em cookies HTTP-only |
| Storage | Supabase Storage — bucket `product-images` |
| Cache | Redis (opcional) — fallback NullRedis transparente |
| Imagens | Pillow — compressão para WebP ≤ 1,5 MB antes do upload |

## Pré-requisitos

- Python 3.12+
- Projeto Supabase criado (URL + chaves)
- Redis (opcional — o servidor sobe sem ele)

## Setup

```bash
python -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt

cp .env.example .env

uvicorn main:app --reload
```

API disponível em [http://localhost:8000](http://localhost:8000).  
Documentação interativa em [http://localhost:8000/docs](http://localhost:8000/docs).

## Variáveis de Ambiente

| Variável | Obrigatória | Descrição |
|---|---|---|
| `SUPABASE_URL` | sim | `https://<project>.supabase.co` |
| `SUPABASE_ANON_KEY` | sim | Chave anônima (pública) |
| `SUPABASE_SERVICE_KEY` | sim | Chave de serviço (nunca exposta ao cliente) |
| `FRONTEND_URL` | sim | URL do frontend, ex: `http://localhost:3000` |
| `CORS_ORIGINS` | sim | JSON array, ex: `["http://localhost:3000"]` |
| `REDIS_URL` | não | `redis://localhost:6379` |
| `REDIS_ENABLED` | não | `true` / `false` — padrão `false` |

## Estrutura

```
e-commerce-backend/
├── main.py                 # App, middlewares, routers
├── database.sql            # Schema completo — tabelas, triggers, RLS, storage
├── requirements.txt
├── config/
│   ├── supabase_client.py  # Clientes anon + admin, init no lifespan
│   └── redis_client.py     # NullRedis fallback automático
├── helpers/
│   ├── dependencies.py     # Guards: require_auth, require_staff, require_founder
│   ├── exceptions.py       # AppException + ERROR_TYPE_MAP
│   └── image.py            # Compressão Pillow → WebP ≤ 1,5 MB
├── routes/
│   ├── auth.py
│   ├── categories.py
│   ├── products.py
│   └── admin.py
├── services/
│   ├── auth_service.py
│   ├── category_service.py
│   └── product_service.py
├── schemas/
│   ├── auth.py
│   ├── category.py
│   └── product.py
└── utils/
    └── slug.py
```

## Endpoints

### Auth — `/api/auth`

| Método | Path | Auth | Descrição |
|---|---|---|---|
| POST | `/register` | — | Criar conta (role padrão: CUSTOMER) |
| POST | `/login` | — | Login → seta cookies `sb-access-token` e `sb-refresh-token` |
| POST | `/logout` | Cookie | Invalida sessão no Redis e limpa cookies |
| GET | `/session` | Cookie | Dados do usuário autenticado |
| POST | `/recover-password` | — | Envia link de redefinição por e-mail |
| POST | `/reset-password` | — | Redefine senha via token do link |
| PUT | `/change-password` | Cookie | Troca senha (cooldown de 7 dias) |

### Categorias — `/api/categories`

| Método | Path | Auth | Descrição |
|---|---|---|---|
| GET | `/` | — | Lista todas as categorias |
| GET | `/{slug}` | — | Categoria por slug |
| POST | `/` | STAFF | Criar categoria |
| PUT | `/{slug}` | STAFF | Atualizar categoria |
| DELETE | `/{slug}` | STAFF | Remover categoria |

### Produtos — `/api/products`

| Método | Path | Auth | Descrição |
|---|---|---|---|
| GET | `/` | — | Lista paginada (search, category_id, page, limit) |
| GET | `/{slug}` | — | Produto por slug |
| POST | `/` | STAFF | Criar produto |
| PUT | `/{slug}` | STAFF | Atualizar produto |
| POST | `/{slug}/image` | STAFF | Upload de imagem (JPEG/PNG/WebP/GIF ≤ 15 MB raw → comprimida para ≤ 1,5 MB WebP) |
| DELETE | `/{slug}` | STAFF | Remover produto |

### Admin — `/api/admin`

| Método | Path | Auth | Descrição |
|---|---|---|---|
| GET | `/users` | STAFF | Listar todos os usuários |
| PATCH | `/users/{id}/role` | FOUNDER | Alterar role de um usuário |
| DELETE | `/users/{id}` | FOUNDER | Excluir conta de usuário |

## Sistema de Roles

| Role | Pode |
|---|---|
| `CUSTOMER` | Ver produtos ativos, fazer pedidos, gerenciar própria conta |
| `ADMIN` | Tudo de CUSTOMER + criar/editar/deletar produtos e categorias + listar usuários |
| `FOUNDER` | Tudo de ADMIN + excluir contas + alterar roles de outros usuários |

Proteção por `require_staff` (ADMIN + FOUNDER) ou `require_founder` (só FOUNDER).

## Imagens

Upload via `POST /api/products/{slug}/image` (multipart/form-data).

Pipeline de compressão (`helpers/image.py`):
1. Redimensiona para no máximo 1200 px no lado maior (LANCZOS)
2. Converte para WebP
3. Testa qualidades decrescentes (85 → 75 → 65 → 55 → 45 → 35) até ≤ 1,5 MB
4. Faz upload no bucket `product-images` com `upsert=true` (substitui imagem anterior)
5. Salva a URL pública em `products.image_url`

> **Futuro:** análise automática de imagens por IA (moderação de conteúdo, geração de tags, alt-text automático). A infraestrutura de upload já está preparada para receber esse hook antes do envio ao Storage.

## Cache Redis

| Chave | TTL | Invalidado quando |
|---|---|---|
| `ecom:session:{hash}` | 5 min | logout, troca de senha |
| `ecom:categories:list:v{n}` | 10 min | qualquer escrita em categorias |
| `ecom:products:list:v{n}:{h}` | 5 min | qualquer escrita em produtos |
| `ecom:products:slug:{slug}` | 5 min | update/delete/upload do produto |

Invalidação de listas por contador de versão — sem SCAN.  
Se Redis estiver indisponível, `NullRedis` absorve todas as chamadas sem erro.

## Deploy

Target: **Railway**

```bash
uvicorn main:app --host 0.0.0.0 --port $PORT
```

Configure todas as variáveis de ambiente no painel do Railway.
