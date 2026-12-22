# Cosmetics Recall Brief

Every Saturday this reads the EU Safety Gate report, picks out the cosmetics alerts, writes the brief, updates the public page, checks the result and emails it to subscribers. It needs no paid services and no AI calls.

## Turn it on

1. Put these files in a **public** GitHub repository (free Actions and Pages).
2. Settings > Pages: deploy from branch `main`, folder `/docs`.
3. In Brevo (free plan): create a contact list, a sign-up form for it with double opt-in, and an API key.
4. In GitHub, Settings > Secrets and variables > Actions: add the secret `BREVO_API_KEY`. Never put the key in a file.
5. Fill in `config.json`: `signup_url`, `sender_email`, `postal_address`, `brevo_list_id`.
6. Actions > Weekly brief > Run workflow. This builds without sending.
7. When you're happy, add the Actions **variable** `SEND_ENABLED` = `true`.

To pause sending, set `SEND_ENABLED` to `false`.

## What stops a send

A stale or cut-short report, a missing or invalid link, a duplicate case, too many alerts with a reason the rules don't recognise, an oversized email, or incomplete setup. The run then fails, and GitHub emails you. An issue is never sent twice.

## Run it yourself

    python run.py                           # build only
    python run.py --files tests/fixtures    # build from the saved 18 December 2026 report
    python -m unittest tests.test_brief

## Source and licence

Alerts: European Commission, Safety Gate, © European Union, CC BY 4.0. The credit line must stay in the email and on the page. Product photos are not used, because they may belong to others. Don't use the EU emblem or suggest the EU endorses this.
Font: Archivo Narrow, SIL Open Font License (`assets/FONT-LICENSE.txt`).
