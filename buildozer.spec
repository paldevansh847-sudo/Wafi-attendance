[app]
title = WAFI MEDIA
package.name = wafiattendance
package.domain = org.wafimedia
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,csv,json,pkl
version = 1.0

# APP ICON
icon.filename = logo.png

# PERMISSIONS (CRITICAL FOR ATTENDANCE)
android.permissions = CAMERA, INTERNET, ACCESS_FINE_LOCATION, ACCESS_COARSE_LOCATION, READ_EXTERNAL_STORAGE, WRITE_EXTERNAL_STORAGE

# DEPENDENCIES
requirements = python3, kivy, kivymd, opencv, numpy, pandas, requests, geopy, pillow

# ORIENTATION
orientation = landscape

# ANDROID SETTINGS
android.api = 33
android.minapi = 21
android.sdk = 33
android.ndk = 25b

# UI SETTINGS
fullscreen = 1

[buildozer]
log_level = 2
warn_on_root = 1
