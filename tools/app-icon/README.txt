Ryagram app icon (Ryan approved the final logo, Sat 12-05 22:09). Source files: Ryagram-logs\LOGO\ (transparent-1024).
ryagram.ico  Windows icon, sizes 16 24 32 48 64 128 256 (transparent corners).
ryagram.icns Mac icon, 16 to 512 plus @2x.
ryagram-256.png preview.
Rebuild: py tools/app-icon/make_icons.py <path to ryagram-icon-transparent-1024.png>
NOT WIRED YET (files only, nothing in the installer changed): the installer script is CONNECT's and its Inno compiler is hash-pinned.
To wire: in tools/make_app_installer.py ISS add under [Setup]  SetupIconFile=<bundle>\ryagram.ico  and on the [Icons] shortcut  IconFilename={app}\ryagram.ico  (bundle must ship the .ico).
