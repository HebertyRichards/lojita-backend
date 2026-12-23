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
The server record that someone signed in. Stripe also has a "session": see Payment.
_Avoid_: token

**Category** (screens: Categoria):
The group a product belongs to, used to filter the lists.
_Avoid_: section (a block of the home page), tag

**Product** (screens: Produto):
Something for sale, with a normal price and a stock.
_Avoid_: item (a line of a cart or an order), merchandise

**Slug**:
The part of a page address generated from a product or category name.
_Avoid_: code, id (the id is another field and never changes)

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
The Stripe page opened for an order. In code: `checkout session`.
_Avoid_: checkout alone (it mixes the store's own screen with the Stripe page)

**Payment notification** (screens: Aviso de pagamento):
The signed message Stripe sends to the server. In code: `webhook`.
_Avoid_: return, callback (the return is the customer coming back to the site and confirms nothing)

## Relationships

- A **Category** has many **Products**; each **Product** has one **Category**.
- A **Product** has at most one **Offer** at a time.
- A **Customer** has many **Orders**; each **Order** has one or more **Order items**.
- An **Order** awaiting payment has one **Reservation** and one **Payment**.

## Flagged ambiguities

- "Disable" applies to accounts (they lose access) and "deactivate" to products (they leave the store). Do not swap them.
