from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree as ET

from android.manifest_hook import ACTION, ANDROID, RECEIVER, patch_manifest


class ManifestHookTest(unittest.TestCase):
    def test_adds_one_permission_protected_sms_receiver(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "AndroidManifest.xml"
            path.write_text(
                '<manifest xmlns:android="http://schemas.android.com/apk/res/android">'
                '<application android:allowBackup="false"/></manifest>', encoding="utf-8"
            )
            patch_manifest(path)
            patch_manifest(path)
            app = ET.parse(path).getroot().find("application")
            receivers = app.findall("receiver")
            self.assertEqual(len(receivers), 1)
            self.assertEqual(receivers[0].get(ANDROID + "name"), RECEIVER)
            self.assertEqual(receivers[0].get(ANDROID + "permission"), "android.permission.BROADCAST_SMS")
            self.assertEqual(receivers[0].find("intent-filter/action").get(ANDROID + "name"), ACTION)
            self.assertEqual(app.get(ANDROID + "allowBackup"), "false")
