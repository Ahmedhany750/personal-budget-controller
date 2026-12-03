[app]
title = Personal Budget Controller
package.name = personalbudgetcontroller
package.domain = org.pbc
source.dir = .
source.include_exts = py,png,ttf,txt
source.exclude_dirs = tests,.venv
version = 0.9.1
requirements = python3==3.12.10,hostpython3==3.12.10,kivy==2.3.1,sqlite3,pyjnius,arabic-reshaper==3.0.0,python-bidi==0.4.2,six
icon.filename = %(source.dir)s/icon.png
orientation = portrait
fullscreen = 0
android.api = 35
android.permissions = READ_SMS,RECEIVE_SMS,POST_NOTIFICATIONS
android.add_src = android/src
android.extra_manifest_application_arguments = android/receiver.xml
android.minapi = 26
android.allow_backup = False
android.archs = arm64-v8a
android.debug_artifact = apk

[buildozer]
log_level = 2
warn_on_root = 1
