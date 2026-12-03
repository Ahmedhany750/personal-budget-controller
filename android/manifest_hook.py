"""Register the protected SMS receiver in the generated Android manifest."""
from pathlib import Path
from xml.etree import ElementTree as ET

ANDROID = "{http://schemas.android.com/apk/res/android}"
RECEIVER = "org.pbc.personalbudgetcontroller.PaymentSmsReceiver"
ACTION = "android.provider.Telephony.SMS_RECEIVED"
ET.register_namespace("android", ANDROID[1:-1])


def patch_manifest(path):
    tree = ET.parse(path)
    app = tree.getroot().find("application")
    if app is None:
        raise ValueError("Android manifest has no application element.")
    for entry in app.findall("receiver"):
        if entry.get(ANDROID + "name") == RECEIVER:
            app.remove(entry)
    receiver = ET.SubElement(app, "receiver", {
        ANDROID + "name": RECEIVER,
        ANDROID + "exported": "true",
        ANDROID + "permission": "android.permission.BROADCAST_SMS",
    })
    intent = ET.SubElement(receiver, "intent-filter")
    ET.SubElement(intent, "action", {ANDROID + "name": ACTION})
    tree.write(path, encoding="utf-8", xml_declaration=True)


def before_apk_assemble(toolchain):
    path = Path(toolchain.ctx.bootstrap.dist_dir) / "src/main/AndroidManifest.xml"
    patch_manifest(path)
