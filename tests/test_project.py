#!/usr/bin/env python3
"""Project packages (cloisonne/project.py, --project): layout, relative paths, re-runs, from-svg id carry,
build into stls/, review of a project, the hook for extra artifacts, and that the flat --out layout still
writes what it always did.  Needs no artwork beyond the built-in demo.  Run:  python3 tests/test_project.py"""
import contextlib
import hashlib
import io
import json
import os
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cloisonne import cad, cli, project                          # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix='cmp_project_'))
ROOT = TMP / 'projects'
FLAT = TMP / 'flat'
# pattern_data.scad of the demo as written before M1 (geometry must not move)
DEMO_SCAD_SHA = '2b672e9f85107bae1067a4d1e9f120c48ea6cf2163d4f1c4e8f7013f33066c2d'
LAYOUT = {
    'svg': {'master_pattern.svg', 'template_print.svg'},
    'previews': {'preview.png', 'heatmap.png', 'difficulty.png'},
    'reports': {'report.txt', 'report.json', 'pattern.json', 'design.json', 'manufacturing_report.md'},
    'manufacturing': {'cut_list.txt', 'assembly_guide.md', 'pattern_data.scad'},
}


def cmp_(*args):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = cli.main([str(a) for a in args])
    return rc, buf.getvalue()


def doc(name='pj'):
    return json.loads((ROOT / name / 'project.json').read_text(encoding='utf-8'))


def test_layout_and_project_json():
    rc, _ = cmp_('demo', '--project', 'pj', '--projects-root', ROOT)
    assert rc == 0
    p = ROOT / 'pj'
    for sub, names in LAYOUT.items():
        assert {f.name for f in (p / sub).iterdir()} == names, sub
    assert (p / 'source' / 'demo_outline.png').is_file() and (p / 'stls').is_dir()
    assert not (p / 'manifest.json').exists() and not (p / 'master_pattern.svg').exists()
    d = doc()
    assert d['schema'] == 1 and d['name'] == 'pj'
    assert d['edits'] == [] and len(d['history']) == 1 and d['history'][0]['command'] == 'demo'
    assert d['input'] == {'file': 'source/demo_outline.png', 'kind': 'demo'}
    assert [f['id'] for f in d['frames']] == ['f_outer', 'f_middle', 'f_window']
    assert d['parameters']['tol'] == 0.15 and d['summary']['wires'] == 24
    # every artifact is indexed with a relative path, a real checksum and size
    paths = {f['path'] for f in d['files']}
    for sub, names in LAYOUT.items():
        assert {sub + '/' + n for n in names} <= paths
    for f in d['files']:
        q = p / f['path']
        assert not Path(f['path']).is_absolute() and '\\' not in f['path'] and '..' not in f['path'].split('/')
        assert hashlib.sha256(q.read_bytes()).hexdigest() == f['sha256'] and q.stat().st_size == f['bytes']
    text = (p / 'project.json').read_text(encoding='utf-8')
    assert str(TMP) not in text and not re.search(r'"/(home|tmp|mnt|usr)|[A-Za-z]:\\\\', text), 'no absolute paths'
    # Markdown links resolve from where the file lives
    for md in (p / 'reports' / 'manufacturing_report.md', p / 'manufacturing' / 'assembly_guide.md'):
        for link in re.findall(r'\]\(([^)]+)\)', md.read_text(encoding='utf-8')):
            assert (md.parent / link).is_file(), (md.name, link)
    g = (p / 'manufacturing' / 'assembly_guide.md').read_text(encoding='utf-8')
    assert '`../previews/preview.png`' in g and '`cut_list.txt`' in g
    pat = json.loads((p / 'reports' / 'pattern.json').read_text())
    assert pat['wire_ids'][0] == 'w001' and pat['frame_ids'] == ['f_outer', 'f_middle', 'f_window']


def test_rerun_updates_in_place_and_appends_history():
    before = doc()
    rc, _ = cmp_('demo', '--project', 'pj', '--projects-root', ROOT)
    after = doc()
    assert rc == 0 and after['created'] == before['created'] and len(after['history']) == 2
    assert [h['n'] for h in after['history']] == [1, 2]
    assert after['summary'] == before['summary']


def test_from_svg_keeps_ids_and_review_and_artifact_hook():
    svg = (ROOT / 'pj' / 'svg' / 'master_pattern.svg').read_text()
    edited = TMP / 'edited.svg'
    edited.write_text(re.sub(r'\s*<path id="w005"[^>]*/>', '', svg))
    rc, _ = cmp_('from-svg', edited, '--project', 'pj', '--projects-root', ROOT)
    assert rc == 0
    ids = json.loads((ROOT / 'pj' / 'reports' / 'pattern.json').read_text())['wire_ids']
    assert 'w005' not in ids and ids[3] == 'w004' and ids[4] == 'w006' and len(ids) == 23
    d = doc()
    assert d['history'][-1]['command'] == 'from-svg' and d['input']['file'] == 'source/edited.svg'
    assert 'source/edited.svg' in {f['path'] for f in d['files']}
    # review of the project folder rewrites reports in place and logs the run
    n = len(d['history'])
    rc, out = cmp_('review', ROOT / 'pj')
    assert rc == 0 and 'VERDICT' in out
    d = doc()
    assert len(d['history']) == n + 1 and d['history'][-1]['command'] == 'review'
    assert (ROOT / 'pj' / 'reports' / 'report.txt').is_file() and not (ROOT / 'pj' / 'report.txt').exists()
    # the hook other modules use to put an extra image into a project
    png = TMP / 'auto_outline.png'
    png.write_bytes(b'\x89PNG\r\n\x1a\n')
    rel = project.register_artifact(ROOT / 'pj', png, 'previews', 'auto-outline', 'test image')
    assert rel == 'previews/auto_outline.png'
    cmp_('review', ROOT / 'pj')
    ent = [f for f in doc()['files'] if f['path'] == rel]
    assert ent and ent[0]['role'] == 'auto-outline' and ent[0]['registered'] is True


def test_build_into_stls_and_projects_listing():
    exe, _ = cad.find_openscad(None)
    if exe is None:
        print('   (OpenSCAD not found: build skipped)')
    else:
        rc, out = cmp_('build', ROOT / 'pj', '--only', 'registration_tray', 'pin_jig')
        assert rc == 0, out
        stls = {f.name for f in (ROOT / 'pj' / 'stls').glob('*.stl')}
        assert stls == {'registration_tray.stl', 'pj_pin_jig.stl'}, stls
        d = doc()
        assert d['build']['ok'] and d['history'][-1]['command'] == 'build'
        assert {f['path'] for f in d['files'] if f['role'] == 'stl'} == {'stls/' + s for s in stls}
        assert '/' not in d['build']['openscad'] and '\\' not in d['build']['openscad']
        assert not list((ROOT / 'pj').glob('*.stl'))
    rc, out = cmp_('projects', '--projects-root', ROOT)
    assert rc == 0 and out.splitlines()[0].split()[0] == 'project' and 'pj' in out.splitlines()[1]


def test_flat_out_mode_is_unchanged():
    rc, _ = cmp_('demo', '--out', FLAT)
    assert rc == 0
    names = {f.name for f in FLAT.iterdir()}
    old = {'assembly_guide.md', 'cut_list.txt', 'demo_outline.png', 'difficulty.png', 'heatmap.png', 'manifest.json',
           'manufacturing_report.md', 'master_pattern.svg', 'pattern.json', 'pattern_data.scad', 'preview.png',
           'report.json', 'report.txt', 'template_print.svg'}
    assert names == old | {'design.json'}, names ^ (old | {'design.json'})
    assert not (FLAT / 'project.json').exists()
    assert hashlib.sha256((FLAT / 'pattern_data.scad').read_bytes()).hexdigest() == DEMO_SCAD_SHA
    assert json.loads((FLAT / 'pattern.json').read_text())['wire_ids'][0] == 'w001'
    man = json.loads((FLAT / 'manifest.json').read_text())
    assert all(not a['file'].startswith('..') for a in man['artifacts'] if a['in_package'])
    # both together is an error
    try:
        cmp_('demo', '--out', FLAT, '--project', 'x')
    except SystemExit as e:
        assert 'not both' in str(e)
    else:
        raise AssertionError('--out and --project must conflict')


if __name__ == '__main__':
    n = 0
    for name, fn in list(globals().items()):
        if name.startswith('test_') and callable(fn):
            fn()
            print('ok ', name)
            n += 1
    print('%d tests passed' % n)
