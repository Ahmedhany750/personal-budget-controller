"""Create a user-reviewed feedback email without reading the ledger."""
from urllib.parse import quote, urlencode


CONTACT_NAME = "Ahmed Hany"
CONTACT_EMAIL = "ahmedhanyahmedshabban@gmail.com"


def feedback_uri(message, subject):
    message = message.strip()
    if not message:
        raise ValueError("Enter your feedback first.")
    query = urlencode({"subject": subject, "body": message}, quote_via=quote)
    return f"mailto:{CONTACT_EMAIL}?{query}"


def open_email(uri, platform):
    if platform == "android":
        from jnius import autoclass

        intent = autoclass("android.content.Intent")
        data = autoclass("android.net.Uri").parse(uri)
        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        activity.startActivity(intent(intent.ACTION_SENDTO, data))
        return True

    import webbrowser

    return webbrowser.open(uri)
