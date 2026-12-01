# Stripe test setup (Visa / Mastercard)

Card details are entered **only on Stripe's hosted Checkout page**. This project
never receives, logs or stores card numbers, CVC or expiry dates. It only sends
product names, unit prices, quantities and the order ID to Stripe.

## 1. Install the dependency

```powershell
.venv\Scripts\python -m pip install -r requirements.txt
```

## 2. Set the test keys in the environment

Get your test keys from <https://dashboard.stripe.com/test/apikeys>.

```powershell
$env:STRIPE_SECRET_KEY   = "sk_test_..."
$env:STRIPE_PUBLIC_KEY   = "pk_test_..."
$env:STRIPE_WEBHOOK_SECRET = "whsec_..."   # from Stripe CLI (step 3)
```

These are read by `config/settings.py` from environment variables. They are
never hardcoded in the project. For a permanent setting, use Windows System
Properties → Environment Variables, or a `.env` loader of your choice.

## 3. Start the local webhook listener

Install the [Stripe CLI](https://docs.stripe.com/stripe-cli), log in, then run:

```powershell
stripe login
stripe listen --forward-to http://127.0.0.1:8000/payments/webhook/
```

The CLI prints a signing secret such as `whsec_...`. Put it in
`STRIPE_WEBHOOK_SECRET` (step 2) and keep the listener running. The endpoint
verifies every request with `stripe.Webhook.construct_event()` before it marks
an order paid.

Tip: trigger a test event manually with

```powershell
stripe trigger checkout.session.completed
```

## 4. Run the store

```powershell
.venv\Scripts\python manage.py migrate
.venv\Scripts\python manage.py seed_store
.venv\Scripts\python manage.py runserver 127.0.0.1:8000
```

## 5. Test the Visa flow

1. Add a product to the cart and open **Checkout**.
2. Fill in the delivery details and choose **Visa Card (online)**.
3. Submit. A `pending` / `unpaid` order is created and you are redirected to
   Stripe Checkout. Your cart is kept until payment is confirmed.
4. Pay with the Stripe test card:

   | Field | Value |
   | --- | --- |
   | Card number | `4242 4242 4242 4242` |
   | Expiry | any future date, e.g. `12 / 34` |
   | CVC | any 3 digits, e.g. `123` |
   | Name / postal code | any values |

5. Stripe redirects to `/payments/success/?session_id=...`. The order becomes
   `completed` / `paid`, stock is reduced exactly once, the cart is cleared and
   the confirmation page shows the order number, payment method and status.
6. Clicking **Cancel** on Stripe returns to `/payments/cancel/?order=...`. The
   order is marked `failed`, the cart is kept and you can retry.
7. A `checkout.session.completed` webhook also confirms payment, so payment is
   reliable even if the customer closes the browser after paying. Duplicate
   webhooks do not reduce stock twice.

Use `4000 0000 0000 0002` to test a declined card.

## 6. Cash on delivery

COD skips Stripe entirely. The order is saved as `completed` with payment status
`unpaid` and remains unpaid until your team marks it paid after delivery. The
Django admin and the HR panel both expose `payment_method` and `payment_status`.

## 7. Without Stripe keys

Cash on delivery works normally. Selecting Visa shows a clear error on the
checkout form (`Stripe is not configured...`), the order is marked `failed` and
the cart is retained so the customer can switch to COD or retry later.
