# Loja

An online store that sells to customers with an account. This is the shared vocabulary of both repositories: docs, code, screens and conversations. Docs and code use the English term; screens are in Brazilian Portuguese and use the word shown in brackets. Rules and limits live in [docs/PRD.md](docs/PRD.md) and decisions in [docs/adr/](docs/adr/). When usage changes, fix the entry in the same change.

## Language

**Customer** (screens: Cliente):
A person with an account who buys. In code: role `CUSTOMER`.
_Avoid_: user (also covers admins), buyer

**Visitor** (screens: Visitante):
Someone browsing without having signed in.
_Avoid_: guest, anonymous

**Admin** (screens: Administrador):
An account that manages the catalogue and the orders. In code: role `ADMIN`.
_Avoid_: manager, staff (in code, `staff` means admin plus founder)

**Founder** (screens: Fundador):
The store owner, the only one who decides who is an admin. In code: role `FOUNDER`.
_Avoid_: superadmin, root

**Session** (screens: Sessão):
One person signed in on one device, recorded on the server in Redis under a random code. It lives through many renewals. Stripe also has a "session": see Payment.
_Avoid_: token (it only proves the session, see below)

**Access token**:
The short-lived proof, sent on each request, that a session exists. It does not say whose. In code: a JWT.
_Avoid_: session, login

**Refresh token**:
The single-use code that gets a new access token and a new refresh token.
_Avoid_: access token, recovery link (that one is for a forgotten password)

**Confirmed account** (screens: Conta confirmada):
An account whose person proved they control the email. Any other one does nothing. In code: `email_verified_at` is filled.
_Avoid_: active (that is the opposite of disabled), verified (use it only for the code)

**Confirmation code** (screens: Código):
The 6 digits sent to the email to confirm an account. In code: `verification code`.
_Avoid_: token, recovery link (that one creates a new password)

**Closed account** (screens: Conta encerrada):
An account its customer gave up. The record and the orders stay; access and profile data do not.
_Avoid_: deleted, disabled (that is what the founder does to an admin)

**Category** (screens: Categoria):
The group a product belongs to, used to filter the lists.
_Avoid_: section (a block of the home page), tag

**Product** (screens: Produto):
Something for sale, registered once, with a normal price and a stock.
_Avoid_: item (a line of a cart or an order), merchandise

**Slug**:
The part of a page address generated from a product or category name.
_Avoid_: code, id (the id is another field and never changes)

**Stock** (screens: Estoque):
How many units of one product there are to sell.
_Avoid_: product (selling a unit does not remove the product)

**Active / Inactive** (screens: Ativo / Inativo):
Whether a product is shown in the store. Different from sold out, which is shown and cannot be bought.
_Avoid_: deleted, published

**Featured** (screens: Destaque):
A product an admin picked by hand for the home page. In code: `is_featured`.
_Avoid_: offer, promotion (featuring does not change the price)

**Offer** (screens: Oferta):
A promotional price for a product, with a start and an end.
_Avoid_: featured, discount, coupon

**Banner**:
An image with a link on the home page. On its own it changes no price.
_Avoid_: offer, ad

**Cart** (screens: Carrinho):
Products and quantities chosen and not yet bought.
_Avoid_: order, bag

**Order** (screens: Pedido):
The recorded purchase, from the moment the customer goes to pay.
_Avoid_: purchase, sale (a sale is a paid order)

**Order item** (screens: Item do pedido):
One line of an order, with the name, quantity and price charged.
_Avoid_: product (the product changes later; the item does not)

**Reservation** (screens: Reserva):
Stock set aside for an order that is not paid yet.
_Avoid_: lock, deduction (stock is deducted when the payment is confirmed)

**Payment** (screens: Pagamento):
The charge opened in Stripe for an order. In code: `checkout session`. The page where the customer pays is the Checkout, described in the frontend CONTEXT.
_Avoid_: checkout (that is the store's own page, not the charge)

**Shipping** (screens: Frete):
The delivery option the customer picks, with its price and estimated time.
_Avoid_: freight, delivery (delivered is a status of the order)

**Label** (screens: Etiqueta):
The paid shipping document glued to the package. It brings the tracking code.
_Avoid_: tag, invoice (Nota fiscal, the tax document)

**CPF / CNPJ**:
Tax ids of a person and of a company. The buyer always has a CPF; the CNPJ is the store's own.
_Avoid_: document, tax id

**Payment notification** (screens: Aviso de pagamento):
The signed message Stripe sends to the server. In code: `webhook`.
_Avoid_: return, callback (the return is the customer coming back to the site and confirms nothing)

## Relationships

- A **Category** has many **Products**; each **Product** has one **Category**.
- A **Product** has at most one **Offer** at a time.
- A **Customer** has many **Orders**; each **Order** has one or more **Order items**.
- An **Order** awaiting payment has one **Reservation** and one **Payment**.

## Flagged ambiguities

- "Disable" applies to accounts (they lose access) and "deactivate" to products (they leave the store). "Close" is what a customer does to their own account. Do not swap them.
