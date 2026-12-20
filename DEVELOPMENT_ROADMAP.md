# Roadmap

The code planned for the launch (Canada and United States) is written; see
[CHANGELOG.md](CHANGELOG.md).

## Before opening: the owner's steps

1. Company details in [company.ts](frontend/src/lib/company.ts), and the legal texts read by a professional.
2. Real articles, in French and English, and the suppliers' accounts and keys.
3. Stripe account, its webhook ([PAIEMENT.md](docs/PAIEMENT.md)) and the tax registrations.
4. Hosting, domain, e-mail service, private backup bucket and uptime monitor
   ([DEPLOIEMENT-RENDER.md](docs/DEPLOIEMENT-RENDER.md)).
5. A trial deployment: one order with a Stripe test key from cart to parcel, one refund, one
   restored backup.

## After the launch

Promo codes, newsletter, abandoned cart reminders, back-in-stock alerts, gift cards, help page,
TikTok Shop, and automatic checks at every push (CI).
