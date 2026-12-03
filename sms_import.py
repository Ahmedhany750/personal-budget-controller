import re
from datetime import datetime
from typing import NamedTuple

from ledger import piastres


class Payment(NamedTuple):
    day: str
    sender: str
    service: str
    amount: int


SENSITIVE = re.compile(
    r"\b(?:otp|pin|passcode|password|verification code|security code|do not share)\b"
    r"|رمز|كود|كلمة المرور|الرقم السري", re.IGNORECASE
)
INCOMING = re.compile(r"\b(?:received|credited)\b|استلمت|تم إضافة|تم اضافة", re.IGNORECASE)
OUTGOING = re.compile(r"\b(?:sent|debited|paid|spent|purchase|withdrawn)\b|تم خصم|تم تحويل|دفعت", re.IGNORECASE)
NUMBER = r"[0-9٠-٩۰-۹]+(?:[,٬][0-9٠-٩۰-۹]{3})*(?:[.٫][0-9٠-٩۰-۹]{1,2})?"
CURRENCY = r"(?:\bEGP\b|جنيه)"
AMOUNT = re.compile(rf"{CURRENCY}\s*({NUMBER})|({NUMBER})\s*{CURRENCY}", re.IGNORECASE)
SENDERS = {
    "instapay": "InstaPay",
    "vodafonecash": "Vodafone Cash",
    "cib": "CIB",
    "nbe": "National Bank of Egypt",
    "banquemisr": "Banque Misr",
    "qnb": "QNB",
    "qnbalahli": "QNB",
}


def parse_payment(sender, body, received_ms):
    key = re.sub(r"[^a-z0-9]", "", sender.lower())
    service = SENDERS.get(key)
    if not service or SENSITIVE.search(body):
        return None
    if re.search(r"\b(?:failed|declined|pending|reversed)\b|فشل|مرفوض", body, re.IGNORECASE):
        return None
    incoming = bool(INCOMING.search(body))
    outgoing = bool(OUTGOING.search(body))
    amounts = AMOUNT.findall(body)
    if incoming == outgoing or len(amounts) != 1:
        return None
    try:
        amount = piastres("".join(amounts[0]).replace(",", "").replace("٬", ""))
        day = datetime.fromtimestamp(received_ms / 1000).date().isoformat()
    except (ValueError, OverflowError, OSError):
        return None
    return Payment(day, sender, service, amount if incoming else -amount)


def read_inbox(since_ms):
    from jnius import autoclass

    activity = autoclass("org.kivy.android.PythonActivity").mActivity
    uri = autoclass("android.net.Uri").parse("content://sms/inbox")
    cursor = activity.getContentResolver().query(
        uri, ["_id", "address", "date", "body"], "date >= ?",
        [str(since_ms)], "date ASC"
    )
    if cursor is None:
        return []
    payments = []
    try:
        while cursor.moveToNext():
            sms_id, received_ms = cursor.getLong(0), cursor.getLong(2)
            payment = parse_payment(cursor.getString(1) or "", cursor.getString(3) or "", received_ms)
            if payment:
                payments.append((sms_id, received_ms, payment))
    finally:
        cursor.close()
    return payments
