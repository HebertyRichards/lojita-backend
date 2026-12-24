# PRD: Loja

What the store does and why, never how it is built. This file holds the business rules, which the server enforces. The screens have their own PRD in the [frontend repository](https://github.com/HebertyRichards/lojita/blob/main/docs/PRD.md), numbered from `BR-101`. Code and tests cite the id of the rule they enforce.

## Problem

The owner wants to sell products online through a store of their own, without WordPress or any ready-made store builder. The store must cover the whole sale: show the catalogue and the offers, take the order and the payment, keep stock right, tell the customer what is happening with the order, and let the owner run everything from an admin area.

The starting point is the "Project 14, E-commerce Platform" brief from the Portfolio Boost Program, in three levels: admin with login, product listing, then cart and payment.

## Users and goals

| Who | What they need to do |
|---|---|
| Visitor | See products, offers and banners, and build a cart |
| Customer | Buy, pay and follow their own orders |
| Admin | Manage products, categories, banners and orders |
| Founder | Everything an admin does, and decide who is an admin |

It works when, on the published site with Stripe in test mode, a customer buys from start to finish, the order shows as paid in the admin and the confirmation email arrives.

## Requirements

New ids continue from the highest one; a removed requirement keeps its id retired. Where **Why** says "proposed", the number was suggested in this document and the owner may change it.

### BR-001: Only customers with an account can buy

- **Rule:** a visitor browses and builds a cart without an account. To place an order they must sign in or sign up.
- **Why:** owner decision, for control and security over who buys.
- **Acceptance criteria:**
  - A signed-in customer with a valid cart can place an order and pay in the store's own checkout.
  - An order request without a valid session is refused and no order is created.

### BR-002: Public sign-up creates only customers

- **Rule:** every account created on the site starts as a customer. The first founder is created by a command on the server. Email is unique.
- **Why:** if the role could come from the form, anyone could become an admin.
- **Acceptance criteria:**
  - Sign-up with a valid name, email and password creates a customer.
  - Sign-up that also sends a role, such as founder, never creates anything but a customer.
  - A second sign-up with the same email does not create another account.

### BR-003: Password rule

- **Rule:** at least 8 characters with an uppercase letter, a lowercase letter, a digit and a special character, and at most 72 bytes. It applies when creating, changing and recovering a password.
- **Why:** owner rule for every project. The maximum is the bcrypt limit.
- **Acceptance criteria:**
  - A password that meets every item is accepted in all three places.
  - A password missing one item, or above 72 bytes, is refused with the list of what is missing.

### BR-004: Login, session and password

- **Rule:** each device a person signs in on has its own session.
  - **Renewal:** access lasts 1 hour and then renews by itself, replacing both the access and the code that renews it. Each renewal code works once. The cycle repeats while the person uses the store and ends after 7 days without use, or on sign-out.
  - **Password:** the recovery link lasts 30 minutes and works once. A person can change the password whenever they want, with no waiting period. Changing it while signed in requires the current one. Both end the sessions on every other device.
  - **Limits:** after 5 failures in 15 minutes for the same account or the same address, new attempts must wait. A wrong current password, when changing it, counts as a failure. A signed-in person changes the password at most 5 times an hour, and an account gets at most 3 recovery emails an hour. Reaching one of these two limits does not block the other. Sign-up is limited too.
- **Why:** owner decision: a copied access must stop working quickly, and someone whose account was taken over must be able to lock the intruder out. The 7 days come from the old specification. The 5 failures in 15 minutes, the 5 changes and the 3 emails an hour are proposed. The owner removed the old 7-day wait between password changes, which trapped someone whose account was taken over right after a change, and asked for a limit against abuse instead.
- **Acceptance criteria:**
  - A customer who keeps using the store for more than 1 hour stays signed in without noticing the renewal.
  - An old renewal code used again is refused and ends the session of that device, because someone may have copied it.
  - After sign-out, the old access opens nothing, even within its hour.
  - An unknown email and a wrong password get the same message: "E-mail ou senha incorretos".
  - The sixth wrong attempt within 15 minutes is refused.
  - Two people signed in at the same time always get their own data, and a visitor never gets data from either.
  - A password changed today can be changed again today. The sixth change within an hour is refused.
  - A fourth request for a recovery email within an hour shows the usual message and sends nothing, and the last link sent still works.
  - Someone who reached the limit of changes can still use a recovery link.
  - A fresh recovery link changes the password. A used or expired link is refused.
  - Asking to recover an unknown email shows the same message as a known one.
  - After a password change, another device that was signed in must sign in again.

### BR-005: Retired

- **Rule:** recovering and changing the password is now part of BR-004. This number is not used again.
- **Why:** owner decision: session and password are one subject, and changing one always affects the other.
- **Acceptance criteria:** the ones in BR-004.

### BR-006: Who manages the store

- **Rule:** products, categories, banners and orders belong to admins and founders. Only a founder changes roles or enables and disables an account.
- **Why:** an admin must not be able to promote themselves or anyone else.
- **Acceptance criteria:**
  - An admin creates a product and is refused when trying to change someone's role.
  - Customers and visitors are refused on every admin action, even when calling the server directly.

### BR-007: Disable an admin

- **Rule:** the founder enables and disables admins. A disabled account loses access at once. The last active founder cannot be disabled, demoted or deleted.
- **Why:** enabling and disabling admins is in the brief. Without the last guard the store could end up with no owner.
- **Acceptance criteria:**
  - An admin disabled while using the screen is refused on the next action.
  - Trying to disable, demote or delete the only active founder is refused with an explanation.

### BR-008: Valid and visible product

- **Rule:** a product has a name, a description, a category, a price above zero, stock of zero or more, and the weight and package size used to quote shipping (BR-025). An inactive product is not shown in the store and cannot be bought. An active product with no stock is shown as sold out and cannot be bought.
- **Why:** rule from the old specification. Showing a product as sold out, instead of hiding it, is an owner decision: customers know it exists and may come back.
- **Acceptance criteria:**
  - A zero or negative price and negative stock are refused.
  - An inactive product leaves the lists and its page answers "not found" to the public, but it stays in the admin.
  - A product whose stock reaches zero stays in the lists, marked "Esgotado".
  - Buying an inactive or sold-out product is refused.

### BR-009: Each product has its own stock

- **Rule:** a product is registered once and has a stock: how many units there are to sell. A paid order lowers the stock by the quantity bought and the product stays registered. At zero it becomes sold out (BR-008), and it can be bought again when an admin adds units. A product that is part of any order can only be deactivated. A product that was never ordered can be deleted.
- **Why:** owner decision: the store sells many units of the same product, not one of each. Deleting a product already sold would break the customer's history and the owner's accounts.
- **Acceptance criteria:**
  - With 10 units, a paid order of 3 leaves 7 and the product stays for sale.
  - Selling the last unit marks the product as sold out. Adding units puts it back on sale without registering it again.
  - Deleting a product without orders works.
  - Deleting a product with an order is refused, and the message suggests deactivating it.

### BR-010: A category with products is never deleted

- **Rule:** a category name is unique. A category can be deleted only when it has no products, active or inactive.
- **Why:** every product needs a category, and deleting it would leave products with none.
- **Acceptance criteria:**
  - An empty category is deleted.
  - Deleting a category with products is refused, and the message says how many it has.
  - A second category with the same name is refused.

### BR-011: Offers have a price and a period

- **Rule:** an offer has a promotional price, a start and an end. The promotional price is above zero and below the normal price, and the end comes after the start. Outside the period the normal price applies with no manual step. Dates follow Brasília time.
- **Why:** the owner wants products on offer. Without a period and a real comparison, the advertised discount could be false.
- **Acceptance criteria:**
  - Within the period, the store charges the promotional price and shows both prices.
  - One minute after the end, the store charges the normal price and the product leaves the offers.
  - A promotional price equal to or above the normal price is refused.

### BR-012: The server computes prices and totals

- **Rule:** the site sends products, quantities and the total the customer saw in the checkout. Price, discount, shipping and total are computed on the server when the order is placed. The total seen is only compared: if it differs from the computed one, the customer confirms the new total before paying.
- **Why:** anyone can alter a value that comes from the browser.
- **Acceptance criteria:**
  - A product price sent with the order is refused, and an altered total is never charged.
  - If an offer ended while the checkout was open, no order is created until the customer accepts the new total.
  - A quantity that is zero, negative or above the stock is refused.

### BR-013: Home page selections

- **Rule:** featured products are the ones an admin marked, at most 6. Latest products are the last 8 created. Offers are the products with an offer running now. All three show only active products.
- **Why:** featured and latest are in the brief, and offers were requested by the owner. The 6 comes from the old specification. The 8 is proposed, to fill two rows of four as in the wireframe.
- **Acceptance criteria:**
  - A new product appears first in the latest list.
  - An inactive product appears in none of the three.
  - Marking a seventh featured product is refused with an explanation.

### BR-014: Banners are managed in the admin

- **Rule:** a banner has an image, a title, an optional text, a link, a position, a start, an optional end and an on or off state. The link only leads to pages of the store.
- **Why:** the owner wants offer banners like other stores have, and must change them without touching code. The link limit prevents using the store to send customers to a fake site.
- **Acceptance criteria:**
  - A banner that is on and within its period appears in the defined position.
  - A banner that is off, not started or expired does not appear.
  - A link to another site is refused.

### BR-015: Photos

- **Rule:** products and banners accept JPEG, PNG, WebP or GIF up to 15 MB. The photo is converted to a still image and reduced before it is stored: at most 1.5 MB, with the longest side at most 1200 pixels for products and 1920 for banners. Each product has one photo in this version.
- **Why:** 15 MB lets the owner send a photo straight from the phone, and reducing it keeps pages light. The 1920 pixels for banners are proposed.
- **Acceptance criteria:**
  - A valid photo appears on the product after upload.
  - A file above the limit, or one that is an image only by its extension, is refused and the previous photo stays.

### BR-016: Stock reservation

- **Rule:** placing the order in the checkout reserves the quantities for 30 minutes, the time to pay. Requests for the same product are handled one at a time, like a queue. A confirmed payment turns the reservation into a sale. An expired or abandoned payment returns the stock.
- **Why:** without a reservation, two customers pay for the last unit. The queue was requested by the owner. Thirty minutes is the shortest period Stripe accepts.
- **Acceptance criteria:**
  - With 1 unit and two customers at the same time, only one gets to pay and the other is told it is sold out.
  - With 5 units and ten customers at the same time asking for 1 each, exactly five get it and the stock never goes below zero.
  - An expired payment returns the unit, once.
  - The same order request received twice, from a double click or a lost connection, gives the same order and one reservation.

### BR-017: Only the provider confirms a payment

- **Rule:** an order becomes paid only when the provider notifies the server with a valid signature. The customer returning to the site confirms nothing. Receiving the same notification again changes nothing.
- **Why:** anyone can open the return page, and the provider repeats notifications in normal operation.
- **Acceptance criteria:**
  - A signed notification marks the order as paid.
  - A notification without a valid signature is refused and the order does not change.
  - A repeated notification does not take stock again or send another email.
  - A payment confirmed for an already cancelled order shows in the admin for a refund and is not lost.

### BR-018: Order status

- **Rule:** the statuses are awaiting payment, paid, shipped, delivered, cancelled and refunded. Allowed changes: awaiting payment to paid or cancelled; paid to shipped or refunded; shipped to delivered or refunded; delivered to refunded; cancelled to refunded, only when a payment arrived after the cancellation. Shipped and delivered come from the carrier (BR-025) or from an admin. Paid and refunded come from the provider.
- **Why:** the brief asks for the payment notification to update the status. Limiting the changes prevents, for example, shipping something unpaid.
- **Acceptance criteria:**
  - An admin marks a paid order as shipped, with an optional tracking code.
  - Shipping an unpaid order, or moving a delivered order back to paid, is refused.
  - A full refund made in the Stripe dashboard changes the order to refunded.

### BR-019: Customers see only their own orders

- **Rule:** order pages require sign-in, and a customer lists and opens only orders of their own account. Admins and founders see all of them.
- **Why:** an order holds someone else's name, address and spending.
- **Acceptance criteria:**
  - The owner of the order opens it and sees items, values, address and status.
  - A signed-out person is asked to sign in and sees nothing of the order.
  - Another customer with the page address gets "not found", the same as for an order that does not exist.

### BR-020: An email on every status change

- **Rule:** paid, shipped, delivered, cancelled and refunded each send one email to the customer. A failed email is recorded and retried without undoing the order change.
- **Why:** required by the brief, which accepts email or SMS. The owner chose email.
- **Acceptance criteria:**
  - Each change sends one email, even when the payment notification repeats.
  - The shipped email carries the tracking code when there is one.
  - With the email service down, the order stays paid and the email goes out later.
  - The admin sees on the order that an email was not sent.

### BR-021: An order keeps the purchase as it was made

- **Rule:** the order keeps the customer with their CPF, the address, product names, quantities, prices charged, shipping and total from the moment it was placed. This is only for orders. A product that is just in the cart has no guaranteed price and always follows the current one.
- **Why:** the brief asks for customer, product, quantity and value on the orders screen. A price change today must not change yesterday's sale, and the owner decided that an unfinished cart holds no price.
- **Acceptance criteria:**
  - After a product's name and price change, the old order keeps the original values.
  - After the price of a product in the cart changes, up or down, the cart shows the new price and the order charges it.
  - The items plus shipping add up to the total charged.

### BR-022: Personal data and closing an account

- **Rule:** the store keeps name, email, CPF, delivery address and an optional phone. Card data never goes through the store's servers. Closing an account is a soft delete: access ends at once and the record stays, marked as closed. Orders and tax data are never deleted while the law requires them. Profile data the law does not require is erased from the closed record.
- **Why:** owner decision, backed by law. The [tax code, art. 195](https://www.planalto.gov.br/ccivil_03/leis/l5172compilado.htm), requires tax books and receipts to be kept until the tax can no longer be charged. The [data protection law (LGPD), art. 16](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709.htm), allows keeping data for a legal obligation and requires erasing the rest once it is no longer needed.
- **Acceptance criteria:**
  - A closed account cannot sign in, and its sessions end at once.
  - Its orders stay in the admin with customer, address, items and values.
  - Outside the orders, the closed record no longer shows name, email, CPF or phone.
  - Signing up again with the same email creates a new account, without the old orders.
  - Deleting an order is refused for everyone, including the founder.
  - No screen, response or internal record contains a card number or a password.

### BR-023: The store opens only with a domain and real payments

- **Rule:** the seller is a company (CNPJ) and the buyers are people. Until there is a verified email domain and a Stripe account activated for that company, the published site is a demo: test payments, a visible notice and hidden from search engines.
- **Why:** without a domain, the email service writes only to the owner of the email account. A real customer would not get the confirmation or recover a password. Selling as a company is an owner decision.
- **Acceptance criteria:**
  - In demo mode every page shows the notice and no real charge happens.
  - Turning on real payments without an email domain configured stops the server from starting.

### BR-024: The buyer's CPF

- **Rule:** the store sells to people, not to companies. Placing an order requires the buyer's full name and a valid CPF: 11 digits with correct check digits. It is asked in the checkout, not at sign-up, and is kept on the account for the next purchase. Only its owner and the admins see it, and lists show it partly hidden. The same CPF may appear on more than one account (proposed).
- **Why:** owner decision, as in most stores. The shipping label and the invoice need it.
- **Acceptance criteria:**
  - An order with a valid CPF is placed, with or without the dots and the dash.
  - An order without a CPF, with wrong check digits or with eleven equal digits is refused and reserves nothing.
  - Changing the CPF on the account does not change orders already placed.
  - No public page, address, email or internal record contains a full CPF.

### BR-025: Shipping

- **Rule:** the checkout quotes shipping by postal code, weight and package size through Melhor Envio, and the customer picks one of the options. The price that counts is the one the server quotes when the order is placed. If the quote does not answer, the store charges a fixed price set by the owner (proposed). After the payment, an admin generates the label from the order. The tracking code and the shipped and delivered statuses follow from the carrier's notifications.
- **Why:** owner decision. One integration covers several carriers and only the shipment is paid. Until the store opens, only the test environment is used, because the owner wants no cost other than Railway.
- **Acceptance criteria:**
  - A valid postal code shows the options with price and estimated time, and the chosen one is added to the total.
  - A shipping price altered in the browser is never charged.
  - With the quote service down, the fixed price appears. With no fixed price set, the order is not placed.
  - A label cannot be generated for an unpaid order, nor twice for the same order.
  - A carrier notification without a valid signature is refused and the order does not change.
  - In demo mode no real label can be bought.

## Release plan

A step starts only when the steps it depends on are `done`. The screens of each step are in the frontend PRD, under the same number.

| Step | What ships | Requirements | Depends on | Status |
|---|---|---|---|---|
| 1 | Documents in both repositories | all | | done |
| 2A | The database base: connection, one layer for the queries, automated tests, and errors that answer with a code and are logged | none on its own; every later step stands on it | 1 | done |
| 2B | Sign-up, login, session renewal and password recovery on that base. The previous provider and the old cache leave the project, with the old catalogue code | BR-002 to BR-004, BR-006, BR-007 | 2A | todo |
| 2C | Automated tests in both repositories, including the whole site in Chrome and Firefox, run by GitHub on every push and pull request | none on its own; it protects the ones already built | 2B | todo |
| 3A | Neon. The owner creates the project and two database users: one that only reads and writes rows, for the API, and the owner of the tables, for migrations. The variables carry each user and password. First migration, with every table built so far | none on its own; ADR 0002 | 2C | todo |
| 3B | Products, categories, offers, banners and Cloudinary photos, with 21 sample products | BR-008 to BR-011, BR-013 to BR-015 | 3A | todo |
| 4 | Repair of the screens that already exist | see the frontend PRD | 3B | todo |
| 5 | Complete admin, also on the phone | BR-006 to BR-011, BR-013 to BR-015 | 4 | todo |
| 6 | Store: home page, product, offers, filters and pages | BR-008, BR-011, BR-013, BR-014 | 4 | todo |
| 7 | Cart, CPF, shipping, payment and orders, all in test mode | BR-001, BR-012, BR-016 to BR-019, BR-021, BR-024, BR-025 | 5, 6 | todo |
| 8 | Order emails | BR-020 | 7 | todo |
| 9 | Demo published on Railway, with a security review | BR-022, BR-023 | 8 | todo |
| 10 | Opening to real customers | BR-023 | 9, D-02, D-03, D-05, D-07 | todo |

The defects found in the current code are fixed inside steps 2A to 4, on the new base. Fixing them earlier would mean working on code that is about to be replaced.

Until 3A the code runs on any Postgres 18 and the tests create the tables from the models. The database is empty, so between 2B and 3B the store has no products to show and the lists say they could not load. From 2C on, a step is `done` only when its acceptance criteria have tests and the checks pass on GitHub in both repositories.

## Out of scope

### Deferred

- **SMS:** comes back if customers say they miss the emails. It costs per message.
- **Boleto:** comes back if customers ask for it. It takes up to one business day to confirm and Stripe cannot refund it, which does not fit a 30-minute reservation.
- **Discount coupons:** come back when a campaign needs more than an offer per product.
- **Abandoned cart email:** was in the old specification. It comes back after opening, with the cart saved to the account and the customer's consent to receive marketing.
- **Sizes, colours and several photos per product:** come back when the owner picks a product that needs them.

### Rejected

- **WordPress or another ready-made builder:** it would ship faster, but the brief forbids it.
- **Buying without an account:** it usually sells more, but the owner wants control over who buys (BR-001).
- **Selling to companies:** the store is for people. There is no field for a buyer's CNPJ.

## Constraints

- Site and server run on the Railway Hobby plan (US$ 5 per month, with US$ 5 of usage included). This plan blocks SMTP, so email goes only through an API.
- For now Railway is the only cost the owner accepts. Neon, Cloudinary, Resend and Sentry stay on their free plans, and Stripe and Melhor Envio in their test environments.
- There is no domain yet.
- The database is empty, so there is no data to migrate.
- Prices are in Brazilian reais.

## Open decisions

Settled, with the ids retired: D-01 (Melhor Envio, BR-025), D-04 (no wait between password changes, BR-004) and D-06 (the seller is a company, BR-023).

- **D-02:** which domain to buy. The free Railway address cannot be used for email. The owner decides before step 10.
- **D-03:** the store's name and what it sells. "Loja" is a placeholder shown on screens and in emails. The owner decides, preferably before step 6.
- **D-05:** how long an order keeps the customer's name and address. The law sets the period by the tax involved, usually counted from 5 years. Recommendation: keep everything until an accountant gives the exact period. The owner decides before step 10.
- **D-07:** how invoices are issued. Melhor Envio asks for the invoice key on [commercial shipments](https://docs.melhorenvio.com.br/reference/inserir-fretes-no-carrinho). Recommendation: issue them outside the store at first and type the key into the order, and integrate only when the volume justifies it. An accountant confirms. The owner decides before step 10.
