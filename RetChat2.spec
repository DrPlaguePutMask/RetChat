# -*- mode: python ; coding: utf-8 -*-
# Build:  pyinstaller RetChat2.spec   →  dist/RetChat_2.2.exe
import os
_datas = [('logo/*.png', 'logo'), ('logo/*.gif', 'logo')]
import glob as _glob
_datas += [(f, 'packs/' + os.path.basename(os.path.dirname(f))) for f in _glob.glob('packs/*/*')]   # example packs   # *.gif: Dr Plague's special-message figure
if os.path.exists('logo/app.ico'):
    _datas.append(('logo/app.ico', 'logo'))
if os.path.exists('logo/app.jpg'):
    _datas.append(('logo/app.jpg', 'logo'))
_datas.append(('THIRD_PARTY_NOTICES.md', '.'))          # MIT credits of the Liquid Glass code
# A test version (set RETCHAT_TEST_BUILD=1 before building): shows the donation log and has "_test" in its name
_test = bool(os.environ.get('RETCHAT_TEST_BUILD'))
if _test:
    os.makedirs('build', exist_ok=True)
    with open('build/test_build.txt', 'w') as _f:
        _f.write('test version')
    _datas.append(('build/test_build.txt', '.'))
_icon = ['logo/app.ico'] if os.path.exists('logo/app.ico') else (['logo/app.jpg'] if os.path.exists('logo/app.jpg') else None)
a = Analysis(
    ['app.py'],
    pathex=[],
    binaries=[],
    datas=_datas,
    hiddenimports=['i18n', 'fonts', 'onboarding', 'updater', 'game_themes', 'obs_game', 'input_block', 'media_view', 'viewers_view', 'special_users', 'streamer_art', 'streamer_themes', 'obs_streamer', 'packs', 'pack_render', 'pack_hub', 'obs_packs', 'motion', 'motion_math', 'msg_shape', 'characters', 'motion_page', 'obs_motion', 'obs_shape', 'obs_chars', 'games', 'games_ui', 'obs_games', 'theme_tex', 'theme_look', 'bar_fx', 'bar_look', 'bar_tex', 'obs_bars', 'glass', 'obs_glass', 'glass_capture', 'obs_link', 'game_look', 'PyQt6.QtSvg', 'events', 'donations', 'donation_panel', 'donation_line', 'PyQt6.QtMultimedia', 'aiohttp', 'aiohttp_socks', 'python_socks', 'python_socks.async_.asyncio', 'truststore', 'PyQt6.QtNetwork'],
    excludes=['playwright', 'tkinter', 'cairosvg', 'cairocffi', 'bs4', 'lxml', 'matplotlib', 'numpy'],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name='RetChat_5.0' + ('_test' if _test else ''),
    debug=False,
    strip=False,
    upx=True,
    console=False,
    icon=_icon,
)
