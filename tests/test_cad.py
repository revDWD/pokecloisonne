#!/usr/bin/env python3
"""Tests for the OpenSCAD driver that need no OpenSCAD and no Windows: every Windows branch of
find_openscad() and the registry reader is exercised with a fake file system / fake winreg.
Run:  python3 tests/test_cad.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cloisonne import cad                      # noqa: E402
from cloisonne.model import CloisonneError     # noqa: E402

PF, PF86, LAD = r'C:\Program Files', r'C:\Program Files (x86)', r'C:\Users\Abby D\AppData\Local'
ENV = {'ProgramFiles': PF, 'ProgramFiles(x86)': PF86, 'LOCALAPPDATA': LAD, 'USERPROFILE': r'C:\Users\Abby D'}


def find(files, env=None, which=None, registry=None, explicit=None, platform='win32'):
    files = set(files)
    return cad.find_openscad(explicit=explicit, env=ENV if env is None else env, platform=platform,
                             isfile=lambda p: p in files, which=which or (lambda n: None),
                             registry=registry or (lambda: []))


class FakeKey:
    def __init__(self, subs=None, values=None):
        self.subs, self.values = subs or {}, values or {}


class FakeWinreg:
    HKEY_LOCAL_MACHINE, HKEY_CURRENT_USER, KEY_READ, KEY_WOW64_64KEY, KEY_WOW64_32KEY = 'HKLM', 'HKCU', 1, 256, 512

    def __init__(self, tree):
        self.tree = tree                         # {(hive, view): FakeKey}

    def OpenKey(self, parent, sub, reserved=0, access=1):
        k = self.tree.get((parent, access & ~1)) if isinstance(parent, str) else parent
        if k is None:
            raise OSError('no hive')
        for part in sub.split('\\'):
            if part not in k.subs:
                raise OSError('no key ' + sub)
            k = k.subs[part]
        return k

    def EnumKey(self, k, i):
        names = list(k.subs)
        if i >= len(names):
            raise OSError('no more')
        return names[i]

    def QueryValueEx(self, k, name):
        if name not in k.values:
            raise OSError('no value')
        return (k.values[name], 1)

    def CloseKey(self, k):
        pass


def uninstall_tree(entries):
    k = FakeKey({'Uninstall': FakeKey(entries)})
    for name in ('CurrentVersion', 'Windows', 'Microsoft', 'SOFTWARE'):
        k = FakeKey({name: k})
    return k


def test_windows_search_order():
    com, exe = PF + r'\OpenSCAD\openscad.com', PF + r'\OpenSCAD\openscad.exe'
    assert find([com, exe])[0] == com                                    # .com preferred
    assert find([exe])[0] == exe                                         # .exe when no .com
    assert find([PF86 + r'\OpenSCAD\openscad.exe'])[0] == PF86 + r'\OpenSCAD\openscad.exe'
    assert find([LAD + r'\Programs\OpenSCAD\openscad.com'])[0] == LAD + r'\Programs\OpenSCAD\openscad.com'
    nightly = PF + r'\OpenSCAD (Nightly)\openscad.com'
    assert find([nightly])[0] == nightly
    assert find([nightly, exe])[0] == exe                                # stable before nightly
    assert find([r'C:\Users\Abby D\scoop\apps\openscad\current\openscad.exe'])[0].endswith(r'current\openscad.exe')
    hit, searched = find([])
    assert hit is None and any('Nightly' in s for s in searched) and any('registry' in s for s in searched)
    assert 'openscad.org' in cad.not_found_message(searched)
    # no environment at all (service account): the literal C:\Program Files still gets tried
    assert find([exe], env={})[0] == exe


def test_explicit_env_path():
    e = r'D:\tools\my scad\openscad.exe'
    assert find([e], explicit=e)[0] == e
    assert find([e, e[:-4] + '.com'], explicit=e)[0] == e[:-4] + '.com'  # sibling console binary
    assert find([e], explicit=r'D:\tools\my scad')[0] == e               # a folder is accepted
    assert find([e], env=dict(ENV, OPENSCAD='"%s"' % e))[0] == e         # quoted env value
    # a stale OPENSCAD variable does not stop the search
    assert find([PF + r'\OpenSCAD\openscad.exe'], env=dict(ENV, OPENSCAD=r'Z:\gone\openscad.exe'))[0].startswith(PF)
    try:
        find([], explicit=r'Z:\nope\openscad.exe')
        raise AssertionError('explicit miss must raise')
    except CloisonneError:
        pass
    w = {'openscad.com': r'C:\on path\openscad.com', 'openscad.exe': r'C:\on path\openscad.exe'}
    assert find([], which=w.get)[0] == r'C:\on path\openscad.com'
    assert find([r'C:\p\openscad.com'], which={'openscad.exe': r'C:\p\openscad.exe'}.get)[0] == r'C:\p\openscad.com'


def test_registry():
    reg = FakeWinreg({('HKLM', 256): uninstall_tree({
        'Other': FakeKey(values={'DisplayName': 'Something else', 'InstallLocation': r'C:\Else'}),
        'OpenSCAD': FakeKey(values={'DisplayName': 'OpenSCAD (remove only)',
                                    'UninstallString': r'"E:\Apps\Open SCAD\Uninstall.exe" /S'}),
    }), ('HKCU', 512): uninstall_tree({
        '{GUID}': FakeKey(values={'DisplayName': 'OpenSCAD 2021.01', 'InstallLocation': r'F:\OS',
                                  'DisplayIcon': r'F:\OS\openscad.exe,0'}),
    })})
    dirs = cad._registry_dirs(reg)
    assert dirs == [r'E:\Apps\Open SCAD', r'F:\OS'], dirs
    assert find([r'E:\Apps\Open SCAD\openscad.com'], registry=lambda: dirs)[0] == r'E:\Apps\Open SCAD\openscad.com'
    assert cad._registry_dirs(FakeWinreg({})) == []                      # empty registry
    boom = lambda: (_ for _ in ()).throw(RuntimeError('denied'))
    hit, searched = find([], registry=boom)                              # registry failure is not fatal
    assert hit is None and any('could not be read' in s for s in searched)


def test_mac_linux():
    app = '/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD'
    assert find([app], platform='darwin', env={})[0] == app
    assert find([], platform='linux', env={}, which={'openscad': '/usr/bin/openscad'}.get)[0] == '/usr/bin/openscad'
    assert find([], platform='linux', env={})[0] is None


def test_wrapper_and_parts():
    w = cad.wrapper_scad('/a b/cad/pin_jig.scad', "/c d/it's/pattern_data.scad", (('pin_mode', '"printed"'),), 'T=')
    assert w.splitlines()[1:] == ['include </a b/cad/pin_jig.scad>', "include </c d/it's/pattern_data.scad>",
                                  'pin_mode = "printed";', 'echo(str("T=", pattern_name));'], w
    import ntpath
    real = os.path.abspath
    os.path.abspath = lambda p: ntpath.normpath(p)                       # what Windows would return
    try:
        assert cad.scad_path('C:\\Users\\Abby D\\Pictures\\charizard card\\cloisonne-system\\cad\\x.scad') == \
            'C:/Users/Abby D/Pictures/charizard card/cloisonne-system/cad/x.scad'
    finally:
        os.path.abspath = real
    try:
        cad.scad_path('/tmp/a>b/x.scad')
        raise AssertionError('> must be refused')
    except CloisonneError:
        pass
    assert cad.scad_literal('a"b\\c') == '"a\\"b\\\\c"' and cad.scad_literal(True) == 'true'
    assert cad.scad_literal([1, 2.5, 'x']) == '[1, 2.5, "x"]'
    parts = cad.load_parts()
    names = [p.name for p in parts]
    assert names[:7] == ['registration_tray', 'tolerance_coupon', 'wire_set_jig', 'frame_mandrels', 'transfer_stamp',
                         'pin_jig', 'pin_jig_printed_pins'], names
    assert dict(parts[6].overrides) == {'pin_mode': '"printed"'} and parts[6].source == 'pin_jig.scad'
    assert [p.name for p in cad.select_parts(parts, ['pin_jig'])] == ['pin_jig']
    assert all(p.default for p in cad.select_parts(parts)) and len(cad.select_parts(parts, all_parts=True)) == len(parts)
    try:
        cad.select_parts(parts, ['nope'])
        raise AssertionError('unknown part must raise')
    except CloisonneError:
        pass


def test_model_roundtrip():
    import json
    from cloisonne.model import PatternParams, CardSpec, Pattern
    p = PatternParams(name='a b', card=CardSpec(width=70), art_box=[1, 2, 3, 4]).resolved()
    assert PatternParams.from_dict(json.loads(json.dumps(p.to_dict()))) == p
    # Rev 2.1: window 47 x 36 centred in X, top 8 mm below the card top (card 70 x 88.9)
    assert p.card.window == (11.5, 44.9, 47.0, 36.0) and len(p.frames) == 3 and p.resolved() == p
    assert p.card.frame_roles == ['outer', 'middle', 'window']
    # a stored pattern.json is the whole design: every text output regenerates identically from it
    import numpy as np
    from cloisonne import pipeline, cad as c, render, review
    polys = [np.array([[12., 50.], [30., 70.], [50., 50.]]), np.array([[30., 70.], [30., 44.]]),
             np.array([[20., 55.], [26., 55.], [26., 61.], [20., 61.], [20., 55.]])]
    pat = pipeline.generate_pattern(polys, PatternParams(name='round trip'))
    assert len(pat.wires) >= 3
    d = json.loads(json.dumps(pat.to_dict()))
    pat2 = Pattern.from_dict(d)
    assert pat2.to_dict() == d
    r1, r2 = pipeline.review(pat), pipeline.review(pat2)
    assert json.dumps(r1.to_dict(), sort_keys=True) == json.dumps(r2.to_dict(), sort_keys=True)
    for fn in (c.pattern_scad, render.master_svg, render.template_svg, render.laser_svg):
        assert fn(pat) == fn(pat2), fn.__name__
    assert review.report_text(pat, r1) == review.report_text(pat2, r2)
    assert review.cut_list_text(pat, r1) == review.cut_list_text(pat2, r2)


if __name__ == '__main__':
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            fn()
            n += 1
            print('ok  ' + name)
    print('%d tests passed' % n)
