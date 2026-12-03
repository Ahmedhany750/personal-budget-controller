[app]
title = Personal Budget Controller
package.name = personalbudgetcontroller
package.domain = org.pbc
source.dir = .
source.include_exts = py,png
source.exclude_dirs = tests,.venv
version = 0.3.0
requirements = python3,kivy==2.3.1,sqlite3,pyjnius
icon.filename = %(source.dir)s/icon.png
orientation = portrait
fullscreen = 0
android.api = 35
android.permissions = READ_SMS
android.minapi = 24
android.archs = arm64-v8a
android.debug_artifact = apk

[buildozer]
log_level = 2
warn_on_root = 1
