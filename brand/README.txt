Ryagram's logo: ONE place. (CONNECT, 12-04)

brand/Ryagram.ico   the icon for the setup file, the Start menu shortcut and the Apps list (sizes 16, 24, 32, 48, 64, 128, 256; every frame a PNG)
brand/PINS.json     the SHA-256 of that file and of its 128 px frame; the installer builder and the tests compare against these
tools/ryagram_icon.py   the SAME 128 px frame, for the app's page (tab icon and the logo beside the name)

To change the logo, drop ONE square PNG (at least 256 px, 512 or more is best) and run, from the checkout root:

    py -I tools/brand_swap.py <logo.png> <a NEW folder on D:>            shows what would change, writes the three files into that folder, touches nothing here
    py -I tools/brand_swap.py <logo.png> <a NEW folder on D:> --apply    also writes them into brand/ and tools/ (then run tests/test_app_icon.py and tests/test_app_installer_icon.py)

Until a logo is dropped, these are the site's icon, byte for byte. The site's own favicon.ico is the website's file and is not touched by any of this.
