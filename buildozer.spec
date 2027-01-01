[app]

# Title of your application
title = Pinnacola

# Package name
package.name = pinnacola

# Package domain (needed for android/ios packaging)
package.domain = org.pinnacola

# Source code where the main.py live
source.dir = .

# Source files to include (let empty to include all the files)
source.include_exts = py,png,jpg,kv,atlas,txt,wav,mo,po

# List of inclusions using pattern matching
source.include_patterns = data/locales/*/LC_MESSAGES/*.mo,decks/*,music/*

# Application versioning
version = 0.9.0

# Application requirements
requirements = hostpython3==3.11.6,python3==3.11.6,kivy==2.3.0,twisted==19.7.0,zope.interface,typing-extensions

# Icon of the application
icon.filename = %(source.dir)s/pinnaicon.png

# Supported orientation (one of landscape, sensorLandscape, portrait or all)
orientation = landscape

# Indicate if the application should be fullscreen or not
fullscreen = 0

#
# Android specific
#

# Permissions
android.permissions = INTERNET,ACCESS_NETWORK_STATE,WAKE_LOCK

# Keep screen on while playing
android.wakelock = True

# Android target architectures
android.archs = arm64-v8a, armeabi-v7a

android.api = 34
android.minapi = 21
android.ndk = 25b
android.accept_sdk_license = True
android.skip_update = False


#
# Buildozer settings
#

[buildozer]

# Log level (0 = error only, 1 = info, 2 = debug (with command output))
log_level = 2

# Display warning if buildozer is run as root (0 = False, 1 = True)
warn_on_root = 1


