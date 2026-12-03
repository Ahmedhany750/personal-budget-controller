# Personal Budget Controller

An offline EGP budget app built in Python with Kivy and SQLite. It tracks dated income and expenses, transaction history, balance, and monthly category limits.

## Desktop setup

Install Python 3.12. Create a virtual environment and run its Python executable:

```text
python -m venv .venv
python -m pip install -r requirements.txt
python main.py
python -m unittest discover -s tests
```

Activate the environment before the last three commands, or use `.venv\Scripts\python.exe` on Windows and `.venv/bin/python` on Linux explicitly.

## Android build and installation

Use Ubuntu or Ubuntu on WSL2 and keep the Git checkout on the Linux filesystem. Follow the [Buildozer installation guide](https://github.com/kivy/buildozer/blob/master/docs/source/installation.rst) for OpenJDK and Linux dependencies. Install `patchelf` and follow the **Prepare Python Android runtime** step in [.github/workflows/android.yml](.github/workflows/android.yml). It checks out the tested runtime revision, prepares its standard library and native modules, and sets `p4a.source_dir`. Then run `buildozer -v android debug`. Buildozer provisions the Android SDK and NDK and places the APK in `bin/`. Copy the debug APK to an Android device with API 26 or newer and an ARM64 processor.

On the phone, record EGP 100 in income, EGP 25.50 in Food expenses, and set a Food budget of EGP 50 for the same month. Expect a balance of EGP 74.50 and EGP 24.50 remaining in the budget. Reopen the app and confirm both entries persist.

## Design references

- [Money Manager](https://help.realbyteapps.com/hc/en-us/articles/360046150874-Home-tab) informed the monthly history navigation.
- [Wallet by BudgetBakers](https://budgetbakers.com/en/products/wallet/) informed the cash-flow summary and budget tracking.
- [Actual Budget](https://actualbudget.org/docs/getting-started/envelope-budgeting/) informed the category spending limits.

## Status

See [the development log](DEVELOPMENT_LOG.md) for completed work and open checks.


## Hosted Android build

On GitHub, open **Actions → Android debug APK → Run workflow**. A successful run uploads an APK artifact. This can be used to build without running Ubuntu on the development PC.
- [YNAB Spending Breakdown](https://support.ynab.com/en_us/spending-breakdown-H1H7YxmD0) informed the ranked category report and transaction drill-down.

## Android SMS import

Opt in from Overview on Android. The app scans the last 30 days on enable or resume. A protected Android broadcast starts a short inbox check when a new SMS arrives, including when the app is in the background if Android delivers the event. Recognized alerts are added to the ledger with the sender, service, and received date and time. The current allowlist covers InstaPay, Vodafone Cash, CIB, NBE, Banque Misr, and QNB aliases. The parser accepts a single unambiguous EGP amount. Raw messages are neither saved nor logged. Review imported entries against your statements. Alerts from multiple senders for the same transfer may require manual reconciliation.

Android restricts READ_SMS. The APK installer must allowlist it before the app can request it. Google Play distribution requires separate approval. Device verification of the importer is pending.

## Reports and available money

Insights offers Day, Week, Month, and Year reports, with a cash-flow chart and CSV export for the selected period. Weeks begin Monday. CSV includes held funds and source metadata. Android uses the system save dialog. Windows shows the local export path.

Mark funds you manage for someone else as Held for someone else. They remain in history and CSV while personal balance, monthly budgets, and reporting exclude them. The available-money estimate subtracts unspent budgets, outstanding bills outside those budgets, and the emergency savings gap. Suggestions are for general education.

## Voice entry on Android

In a new transaction, choose English, Egyptian Arabic, or French, then tap **Speak transaction**. Review the draft and complete any missing fields before saving. The app can infer direction, numeric EGP amounts, and supported dates from clear phrases. It uses Android's speech activity and requests offline recognition where available. The installed speech provider may process audio online. The app saves only the transaction fields you confirm.

## App language and identity

Use the globe in the header to switch between English, Egyptian Arabic, and French. The language applies to screens, forms, report captions, filters, and CSV column headings. Arabic uses a mirrored layout and an embedded Noto Sans Arabic font. Language switching keeps existing transactions and notes intact. The app uses the selected language as the initial choice for Android voice entry.

The custom launcher mark combines a lime trend line and ledger bars on a deep teal background. The icon appears in the app header and in Buildozer launcher assets. The font license is included in assets/OFL.txt.

## App PIN

In Overview, scroll to App security and choose Set app PIN. You can lock immediately from that section. If enabled, the PIN is required at launch and after Android pauses the app. Change or remove it with the current PIN. Five incorrect attempts trigger a 30-second delay that survives reopening. The local app lock does not encrypt the SQLite ledger.

## Goals and Money chat

Open Goals from Overview to add a purchase or investment goal. Record its target and money already set aside. Reservations reduce estimated free money. The app tracks goals and makes no purchases or investments.

Money chat answers common questions directly from the local ledger in English, Egyptian Arabic, and French. Try a weekly brief, a category spending question, or whether the money you have recorded covers a named goal. It uses rule-based answers, and the session is kept in memory.

Android can show a generic notification after recognized payment alerts are committed to the ledger. Enable SMS import and grant SMS and notification permissions. Android installer restrictions, device settings, and force-stopping can affect whether the background event is delivered. The timing and permission flow still need a physical Android test.

## Feedback

Open Overview → Feedback to write to developer Ahmed Hany. The app opens a draft in the system email app. Review and send it there. The draft includes only the feedback you enter.
