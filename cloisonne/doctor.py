"""`cmp.py doctor`: check that this machine can run the whole system, and say how to fix what
it cannot.  Standard library only, so it runs before anything else is installed."""
import importlib
import os
import sys
import tempfile
from pathlib import Path

from . import cad

# import name, pip name, required?, what it is for
PACKAGES = (
    ('numpy', 'numpy', True, 'geometry'),
    ('cv2', 'opencv-python', True, 'reading and tracing the artwork'),
    ('skimage', 'scikit-image', True, 'skeleton tracing'),
    ('shapely', 'shapely>=2.0', True, 'geometry'),
    ('svgpathtools', 'svgpathtools', True, 'reading edited SVG patterns'),
    ('matplotlib', 'matplotlib', False, 'the nicer three-panel preview.png'),
    ('trimesh', 'trimesh', False, 'cad/verify.py only'),
)


def pip_command(*pkgs):
    exe = sys.executable or 'python'
    return '%s -m pip install %s' % ('"%s"' % exe if ' ' in exe else exe, ' '.join('"%s"' % p if '>' in p else p for p in pkgs))


def _writable(d):
    d = Path(d)
    try:
        d.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(prefix='cmp write test ', dir=str(d))
        os.close(fd)
        os.unlink(name)
        return True, ''
    except OSError as e:
        return False, str(e)


def run(openscad=None, stl_dir=None, out=print):
    """Print PASS / FAIL / WARN lines.  Returns the number of FAILs."""
    fails = 0

    def line(status, what, detail='', fix=''):
        nonlocal fails
        fails += (status == 'FAIL')
        out('[%s] %s%s' % (status, what, (': ' + detail) if detail else ''))
        if fix:
            for l in fix.splitlines():
                out('       ' + l)

    out('Cloisonne card system - setup check')
    out('install folder: %s' % cad.ROOT)
    v = sys.version_info
    line('PASS' if v >= (3, 9) else 'FAIL', 'Python %d.%d.%d' % v[:3], sys.executable or '',
         '' if v >= (3, 9) else 'Python 3.9 or newer is needed: https://www.python.org/downloads/')
    missing = []
    for mod, pip, required, what in PACKAGES:
        try:
            m = importlib.import_module(mod)
            ver = getattr(m, '__version__', '')
            ok, note = True, ''
            if mod == 'shapely' and ver and int(ver.split('.')[0]) < 2:
                ok, note = False, 'version 2.0 or newer is needed'
            if ok:
                line('PASS', 'package %s %s' % (pip.split('>')[0], ver))
            else:
                missing.append(pip)
                line('FAIL', 'package %s %s' % (pip.split('>')[0], ver), note, 'fix:  ' + pip_command('--upgrade', pip))
        except Exception as e:                     # ImportError, or a broken binary wheel
            if required:
                missing.append(pip)
                line('FAIL', 'package %s' % pip.split('>')[0], 'not usable (%s) - needed for %s' % (e, what),
                     'fix:  ' + pip_command(pip))
            else:
                line('WARN', 'package %s' % pip, 'not installed - optional, for %s' % what, 'add:  ' + pip_command(pip))
    if len(missing) > 1:
        out('       all at once:  ' + pip_command('-r', '"%s"' % (cad.ROOT / 'tools' / 'requirements.txt')))
    for f in ('config.scad', 'wire_set_jig.scad', 'pattern_data.scad'):
        if not (cad.CAD_DIR / f).is_file():
            line('FAIL', 'fixture sources', 'missing %s' % (cad.CAD_DIR / f), 'the download is incomplete: unzip it again')
            break
    else:
        line('PASS', 'fixture sources', str(cad.CAD_DIR))
    stl_dir = Path(os.path.abspath(str(stl_dir))) if stl_dir else cad.STL_DIR
    for d, what in ((cad.PATTERNS_DIR, 'patterns folder'), (stl_dir, 'STL folder')):
        ok, why = _writable(d)
        line('PASS' if ok else 'FAIL', '%s is writable' % what, str(d) if ok else '%s (%s)' % (d, why),
             '' if ok else 'move the whole folder somewhere you can write (Documents, Desktop), or pass --out / --stl-dir')
    exe = None
    try:
        exe, searched = cad.find_openscad(openscad)
    except cad.CloisonneError as e:
        line('FAIL', 'OpenSCAD', str(e).replace('error: ', ''))
        searched = []
    if exe is None and searched:
        line('FAIL', 'OpenSCAD', 'not found',
             'install it from %s, or pass --openscad PATH / set the OPENSCAD environment variable\nplaces searched:\n%s'
             % (cad.OPENSCAD_URL, '\n'.join('  ' + s for s in searched)))
    if exe is not None:
        ver = cad.openscad_version(exe)
        if ver is None:
            line('FAIL', 'OpenSCAD', '%s does not answer --version' % exe, 'reinstall it from ' + cad.OPENSCAD_URL)
        else:
            old = ver[:4].isdigit() and int(ver[:4]) < 2021
            line('WARN' if old else 'PASS', 'OpenSCAD %s' % ver, str(exe),
                 'the fixtures are written for 2021.01 or newer: update from ' + cad.OPENSCAD_URL if old else '')
            ok, why = _writable(stl_dir)
            work = stl_dir / '_build' if ok else Path(tempfile.gettempdir())
            ok, detail = cad.smoke_test(exe, work)
            line('PASS' if ok else 'FAIL', 'OpenSCAD smoke test', detail)
    out('')
    out('RESULT: %s' % ('everything needed is in place' if not fails else '%d problem(s) to fix (see FAIL lines above)' % fails))
    return fails
