"""CSV generation and platform-specific saving."""
import csv
from decimal import Decimal
from io import StringIO
from pathlib import Path
from datetime import datetime
from locale_ui import translate as tr


def transaction_csv(rows):
    stream = StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow([tr(label) for label in ("Date", "Description", "Category", "Amount (EGP)", "Ownership", "SMS sender", "SMS received", "Review status", "Review comment")])
    for row in rows:
        comment = row["review_note"] if "review_note" in row.keys() else ""
        flagged = "needs_review" in row.keys() and row["needs_review"]
        fields = [row["note"], tr(row["category"]), row["sender"] or "", comment]
        safe = [("'" + value) if value.lstrip().startswith(("=", "+", "-", "@")) else value for value in fields]
        received = datetime.fromtimestamp(row["received_ms"] / 1000).isoformat(timespec="seconds") if row["received_ms"] is not None else ""
        writer.writerow([
            row["date"], safe[0], safe[1], f"{Decimal(row['amount']).scaleb(-2):.2f}",
            tr("Held for others" if row["held"] else "Personal"), safe[2], received,
            tr("Needs review" if flagged else "Included"), safe[3],
        ])
    return stream.getvalue().encode("utf-8-sig")


def save_desktop(directory, filename, data):
    target = Path(directory) / "exports"
    target.mkdir(parents=True, exist_ok=True)
    path = target / filename
    for index in range(1000):
        candidate = path if index == 0 else path.with_stem(f"{path.stem}-{index}")
        try:
            with candidate.open("xb") as file:
                file.write(data)
            return candidate
        except FileExistsError:
            continue
    raise OSError("Too many exports with the same name.")


def save_android(filename, data, callback):
    from android import activity
    from jnius import autoclass

    intent_class = autoclass("android.content.Intent")
    app_activity = autoclass("org.kivy.android.PythonActivity").mActivity
    request_code = 4812
    intent = intent_class(intent_class.ACTION_CREATE_DOCUMENT)
    intent.addCategory(intent_class.CATEGORY_OPENABLE)
    intent.setType("text/csv")
    intent.putExtra(intent_class.EXTRA_TITLE, filename)

    def result(code, status, response):
        if code != request_code:
            return
        activity.unbind(on_activity_result=result)
        if status != -1 or response is None:
            callback("CSV export cancelled.")
            return
        try:
            stream = app_activity.getContentResolver().openOutputStream(response.getData(), "w")
            if stream is None:
                raise OSError("No output stream.")
            try:
                stream.write(bytearray(data))
            finally:
                stream.close()
            callback("CSV saved.")
        except Exception:
            callback("Could not save CSV.")

    activity.bind(on_activity_result=result)
    try:
        app_activity.startActivityForResult(intent, request_code)
    except Exception:
        activity.unbind(on_activity_result=result)
        callback("Could not open the file picker.")
