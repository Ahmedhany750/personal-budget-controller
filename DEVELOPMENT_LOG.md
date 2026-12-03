# Weekly development log

## Week of 2026-11-30

- Recreated the project from the written plan in Python, Kivy, and SQLite.
- Implemented an EGP overview, dated transaction creation and editing, deletion with confirmation, month-by-month history, and category budgets.
- Added a Buildozer debug APK configuration and documented desktop and Android setup.
- Android build and physical-device testing for the Kivy project are open. The earlier Kotlin preview was installed on a phone.

- Two SQLite unit tests passed. A Windows Kivy smoke test opened the transaction form, history, and budget form.
- Git was initialized locally. The GitHub CLI is installed and requires account sign-in before publishing or running the hosted build.
- Added monthly net cash flow, previous-month spending comparison, spending by category, filterable history, and a monthly budget summary.
- Three unit tests passed. A desktop smoke check confirmed the category report, filtered drill-down, and remaining budget using synthetic transactions.
- Implemented opt-in Android SMS import with local sender and timestamp metadata. Six unit tests passed, including synthetic alert parsing and duplicate prevention. Android permission and real device flows remain unverified.
- Version 0.4.0 adds reports, cash-flow charts, CSV export, held-money accounting, an available-money estimate, and light/dark themes.
- Eight unit tests passed. A Windows smoke test checked all four report periods, CSV export, theme switching, and held-money labels. Android testing remains open.
- Version 0.5.0 redesigns the original interface using the supplied finance references. It adds a gradient balance card, line icons, faster transaction scanning, report period tabs, and a spending ring.
- Eight tests passed. Windows visual smoke checks exercised Overview, Insights, History, Budgets, and the transaction editor at 390 × 844. The two desktop preview images use synthetic data.
- Version 0.6.0 enables multisampling, updates form and filter styling in both themes, and adds draft voice entry for English, Egyptian Arabic and French.
- Twelve unit tests passed. Windows editor smoke check passed, and previews were rendered at twice the original resolution. The Android speech activity still needs physical-device verification.
- Version 0.7.0 adds a persistent English, Egyptian Arabic, and French language selector, localized CSV labels, and a right-to-left Arabic layout.
- Replaced the launcher mark and updated navigation symbols using the supplied line-icon reference.
- Fourteen tests passed. A Windows preview verified Arabic, French, the language picker, and the translated transaction editor. Android installation and voice verification remain open.
- Version 0.8.0 adds a localized setup and lock screen with six-digit PIN verification, a persistent attempt delay, and automatic locking on the Android pause lifecycle.
- The desktop smoke test verified PIN setup, masking, pause locking, incorrect-PIN handling, and restoring the editor after unlock. Android lifecycle behavior remains to be verified on-device.
- Version 0.9.0 adds purchase and investment goals, an offline ledger question-and-answer screen, and Android event-triggered payment imports with generic notifications.
- Eighteen Python tests passed. Desktop smoke verified a purchase goal, an affordability answer, and a ledger brief. The native receiver compiled against Android API 35 and passed synthetic parser checks. On-device SMS delivery and notification timing remain open.
- Version 0.9.1 adds a localized Feedback screen that opens a user-reviewed email draft. Disabled Android app backup for the local financial ledger.
