# -*- mode: python ; coding: utf-8 -*-
# Build from the top folder:  python -m PyInstaller src/RetChat2.spec   →  dist/RetChat_<version>.exe
import glob as _glob
import os
_src = SPECPATH                                          # this folder; packs/ lies next to it
_top = os.path.dirname(_src)
_logo = lambda name: os.path.join(_src, 'logo', name)
_datas = [(_logo('*.png'), 'logo'), (_logo('*.gif'), 'logo')]          # *.gif: Dr Plague's special-message figure
_packs = _glob.glob(os.path.join(_top, 'packs', '*', '*'))
if not _packs:
    raise SystemExit('packs/ was not found next to src/')
_datas += [(f, 'packs/' + os.path.basename(os.path.dirname(f))) for f in _packs]     # example packs
_datas.append((_logo('app.ico'), 'logo'))
_datas += [(f, 'font') for f in _glob.glob(os.path.join(_src, 'font', '*'))]     # names over donation videos
_datas.append((os.path.join(_src, 'THIRD_PARTY_NOTICES.md'), '.'))          # MIT credits of the Liquid Glass code
# A test version (set RETCHAT_TEST_BUILD=1 before building): shows the donation log and has "_test" in its name
_test = bool(os.environ.get('RETCHAT_TEST_BUILD'))
if _test:
    _mark = os.path.join(_top, 'build', 'test_build.txt')
    os.makedirs(os.path.dirname(_mark), exist_ok=True)
    with open(_mark, 'w') as _f:
        _f.write('test version')
    _datas.append((_mark, '.'))
_icon = [_logo('app.ico')]
a = Analysis(
    [os.path.join(_src, 'app.py')],
    pathex=[_src],
    binaries=[],
    datas=_datas,
    hiddenimports=['i18n', 'fonts', 'onboarding', 'updater', 'game_themes', 'obs_game', 'input_block', 'media_view', 'alpha_video', 'media_thumb', 'media_names', 'sausage', 'follows', 'follow_panel', 'alerts_panel', 'settings_backup', 'placing', 'obs_names', 'viewers_view', 'special_users', 'streamer_art', 'streamer_themes', 'obs_streamer', 'packs', 'pack_render', 'pack_hub', 'obs_packs', 'motion', 'motion_math', 'msg_shape', 'characters', 'motion_page', 'obs_motion', 'obs_shape', 'obs_chars', 'games', 'games_ui', 'obs_games', 'games_play', 'games_tab', 'game_text', 'game_draw', 'game_art', 'game_words', 'points', 'obs_play', 'theme_tex', 'theme_look', 'bar_fx', 'bar_look', 'bar_tex', 'obs_bars', 'glass', 'obs_glass', 'glass_capture', 'obs_link', 'admin_button', 'block_art', 'block_help', 'game_look', 'PyQt6.QtSvg', 'events', 'donations', 'donation_panel', 'donation_line', 'donation_book', 'donation_list', 'sqlite3', 'gifts', 'gift_panel', 'gift_file', 'donate_maker', 'pins', 'pin_view', 'pin_panel', 'mod_guide', 'mod_guide_view', 'obs_pin', 'PyQt6.QtMultimedia', 'aiohttp', 'aiohttp_socks', 'python_socks', 'python_socks.async_.asyncio', 'truststore', 'PyQt6.QtNetwork'],
    excludes=['playwright', 'tkinter', 'cairosvg', 'cairocffi', 'bs4', 'lxml', 'matplotlib', 'numpy'],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name='RetChat_5.12' + ('_test' if _test else ''),
    debug=False,
    strip=False,
    upx=True,
    console=False,
    icon=_icon,
)
