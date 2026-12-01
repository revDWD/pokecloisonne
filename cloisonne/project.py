"""Project packages: one folder per card design, with an index (project.json) of everything in it.

    projects/<name>/
        project.json        identity, parameters, input, edits, history, file index (paths relative)
        source/             the input artwork, any mask, any reference outline
        svg/                master_pattern.svg, template_print.svg, laser_blank.svg
        previews/           preview.png, heatmap.png, difficulty.png
        reports/            report.txt, report.json, pattern.json, design.json, manufacturing_report.md
        manufacturing/      cut_list.txt, assembly_guide.md, pattern_data.scad
        stls/               fixtures built for this project (and the universal parts)

Layout answers "where does file X go": Layout.flat(dir) is the old single folder (--out), Layout.project(root)
is the layout above.  Everything that writes a file asks its Layout, so both layouts come from the same code.

project.json (schema 1) is rewritten by record() after every command that changes the project (trace,
from-svg, make, demo, review, build).  Paths in it are relative to the project folder, with forward slashes.
`edits` is reserved for the edit operations of M3.  Other modules put an extra file into a project with
register_artifact() (that is the hook for new interpreters' images, e.g. previews/auto_outline.png).

Standard library only.
"""
import hashlib
import json
import os
import shutil
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from . import __version__
from .model import CloisonneError, sanitize_name

SCHEMA = 1
PROJECT_FILE = 'project.json'
DIRS = ('source', 'svg', 'previews', 'reports', 'manufacturing', 'stls')

# generated file name -> folder inside a project
SUBDIR = {
    'master_pattern.svg': 'svg', 'template_print.svg': 'svg', 'laser_blank.svg': 'svg',
    'preview.png': 'previews', 'heatmap.png': 'previews', 'difficulty.png': 'previews',
    'report.txt': 'reports', 'report.json': 'reports', 'pattern.json': 'reports', 'design.json': 'reports',
    'manufacturing_report.md': 'reports',
    'cut_list.txt': 'manufacturing', 'assembly_guide.md': 'manufacturing', 'pattern_data.scad': 'manufacturing',
}


def default_projects_root():
    from .cad import ROOT
    return ROOT / 'projects'


def now():
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


class Layout:
    """Where each output file goes.  root: the folder; project: True for the projects/<name>/ layout."""

    def __init__(self, root, project=False):
        self.root = Path(root)
        self.project = bool(project)

    @classmethod
    def flat(cls, root):
        return cls(root, False)

    @classmethod
    def for_project(cls, root):
        return cls(root, True)

    def path(self, name):
        return self.root / SUBDIR[name] / name if (self.project and name in SUBDIR) else self.root / name

    def link(self, from_name, to_name):
        """Relative link (forward slashes) from one generated file to another, for Markdown."""
        a = self.path(from_name).parent
        return Path(os.path.relpath(str(self.path(to_name)), str(a))).as_posix()

    def make_dirs(self):
        self.root.mkdir(parents=True, exist_ok=True)
        if self.project:
            for d in DIRS:
                (self.root / d).mkdir(exist_ok=True)

    @property
    def stl_dir(self):
        return self.root / 'stls' if self.project else None


def is_project(path):
    return (Path(path) / PROJECT_FILE).is_file()


def project_root_of(path):
    """The project folder that contains `path` (a file or folder), or None."""
    p = Path(os.path.abspath(str(path)))
    for q in [p] + list(p.parents):
        if (q / PROJECT_FILE).is_file():
            return q
    return None


def project_dir(name, projects_root=None):
    """projects_root/<name> (the name made safe for a file name)."""
    return Path(projects_root or default_projects_root()) / sanitize_name(name).replace(' ', '_')


def resolve(arg, projects_root=None):
    """A project folder, its project.json, or a bare project name -> the project folder, else None."""
    p = Path(arg)
    if p.name == PROJECT_FILE and p.is_file():
        return p.parent
    if is_project(p):
        return p
    q = project_dir(str(arg), projects_root)
    if not p.is_absolute() and len(p.parts) == 1 and is_project(q):
        return q
    return None


def read(root):
    p = Path(root) / PROJECT_FILE
    if not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding='utf-8'))
    except ValueError as e:
        raise CloisonneError('error: cannot read %s (%s)' % (p, e))


def _write(root, doc):
    (Path(root) / PROJECT_FILE).write_text(json.dumps(doc, indent=1, sort_keys=True) + '\n', encoding='utf-8')


def _sha256(path):
    h = hashlib.sha256()
    with open(str(path), 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def _rel(root, path):
    return Path(os.path.relpath(str(path), str(root))).as_posix()


def relativize_params(d, root):
    """A PatternParams dict with absolute paths made relative to the project (or reduced to the file name)."""
    d = dict(d)
    pm = d.get('priority_mask')
    if pm and Path(pm).is_absolute():
        try:
            d['priority_mask'] = Path(os.path.abspath(pm)).relative_to(Path(os.path.abspath(str(root)))).as_posix()
        except ValueError:
            d['priority_mask'] = Path(pm).name
    return d


# --------------------------------------------------------------------------
# source files and extra artifacts
# --------------------------------------------------------------------------
def _entry_for(root, path, role, description='', **extra):
    path = Path(path)
    e = dict(role=role, path=_rel(root, path), bytes=path.stat().st_size, sha256=_sha256(path))
    if description:
        e['description'] = description
    e.update(extra)
    return e


def register_artifact(root, src, subdir, role, description='', name=None):
    """THE HOOK for adding a file to a project: copy `src` into <root>/<subdir>/<name> (unless it is
    already there), and record it in project.json "files" as `role`.  The record survives later
    runs (they rebuild the index but keep registered files).  Returns the relative path.

        register_artifact(root, auto_outline_png, 'previews', 'auto-outline', 'what the interpreter found')
        register_artifact(root, mask_png, 'source', 'source-mask')
    """
    root = Path(root)
    if subdir not in DIRS:
        raise CloisonneError('error: unknown project folder "%s" (use one of %s)' % (subdir, ', '.join(DIRS)))
    (root / subdir).mkdir(parents=True, exist_ok=True)
    src = Path(src)
    dst = root / subdir / (name or src.name)
    if os.path.abspath(str(src)) != os.path.abspath(str(dst)):
        shutil.copyfile(str(src), str(dst))
    doc = read(root)
    if doc is not None:
        files = [f for f in doc.get('files', []) if f['path'] != _rel(root, dst)]
        files.append(_entry_for(root, dst, role, description, registered=True))
        doc['files'] = sorted(files, key=lambda f: f['path'])
        _write(root, doc)
    else:
        _PENDING.setdefault(os.path.abspath(str(root)), {})[_rel(root, dst)] = (role, description)
    return _rel(root, dst)


_PENDING = {}       # registered before project.json exists: applied by the first record()


def add_source(root, src, kind='source-art', name=None):
    """Copy the input artwork (or a mask, a reference outline) into source/.  Returns the relative path."""
    return register_artifact(root, src, 'source', kind, name=name)


# --------------------------------------------------------------------------
# project.json
# --------------------------------------------------------------------------
def _stl_part(fname):
    from .cad import load_parts
    for p in load_parts():
        if fname == p.name + '.stl' or fname.endswith('_' + p.name + '.stl'):
            return p.name, p.what
    return None, ''


def _scan_files(root, old):
    from .package import ROLES
    root = Path(root)
    files = []
    for name, sub in sorted(SUBDIR.items()):
        p = root / sub / name
        if p.is_file():
            role, _media, what = ROLES[name]
            files.append(_entry_for(root, p, role, what))
    stl = root / 'stls'
    if stl.is_dir():
        for p in sorted(stl.glob('*.stl')):
            part, what = _stl_part(p.name)
            files.append(_entry_for(root, p, 'stl', what, **({'part': part} if part else {})))
    known = {f['path'] for f in files}
    for f in (old or {}).get('files', []):          # registered extras (and source files) stay in the index
        p = root / f['path']
        if f['path'] not in known and p.is_file() and (f.get('registered') or f['path'].startswith('source/')):
            files.append(_entry_for(root, p, f['role'], f.get('description', ''), **({'registered': True} if f.get('registered') else {})))
            known.add(f['path'])
    for key, (role, what) in _PENDING.pop(os.path.abspath(str(root)), {}).items():
        if key not in known and (root / key).is_file():
            files.append(_entry_for(root, root / key, role, what, registered=True))
            known.add(key)
    src = root / 'source'
    if src.is_dir():
        for p in sorted(src.iterdir()):
            if p.is_file() and _rel(root, p) not in known:
                files.append(_entry_for(root, p, 'source'))
    return sorted(files, key=lambda f: f['path'])


def record(root, command, pattern=None, review=None, input=None, options=None, build=None, note=None):
    """Create or update <root>/project.json after a command.  Appends one entry to `history`.

    command  'trace' | 'from-svg' | 'make' | 'demo' | 'review' | 'build'
    pattern, review   the current ones (omit for `build`: the previous summary is kept)
    input    {'file': 'source/art.png', 'kind': 'image'|'svg'|'demo'}; omitted = keep the earlier one
    options  dict of run options worth keeping (laser, ...); build: a cad.BuildReport
    Returns the document."""
    from .package import summary_of
    root = Path(root)
    old = read(root)
    doc = dict(old or {})
    t = now()
    doc.setdefault('schema', SCHEMA)
    doc['kind'] = 'cloisonne-project'
    doc.setdefault('created', t)
    doc['updated'] = t
    doc['generator'] = 'cloisonne %s' % __version__
    if pattern is not None:
        doc['name'] = pattern.name
        doc['parameters'] = relativize_params(pattern.params.to_dict(), root)
        doc['frames'] = [dict(id=fid, role=fd['role'], rule=fd['rule'], rect=[float(v) for v in r])
                         for fid, fd, r in zip(pattern.frame_ids, pattern.frame_defs, pattern.frames)]
        if review is not None:
            doc['summary'] = summary_of(pattern, review)
    doc.setdefault('name', root.name)
    if input is not None:
        doc['input'] = dict(input)
    doc.setdefault('input', None)
    doc.setdefault('edits', [])
    if options is not None:
        doc['options'] = dict(doc.get('options') or {}, **options)
    doc.setdefault('options', {})
    if build is not None:
        doc['build'] = dict(openscad=Path(str(build.openscad)).name, version=build.version, ok=bool(build.ok),
                            failed=[r.name for r in build.results if not r.ok])
    run = dict(n=len(doc.get('history', [])) + 1, at=t, command=command, tool=doc['generator'])
    if input is not None:
        run['input'] = input.get('file')
    if pattern is not None and review is not None:
        run['wires'] = len(pattern.wires)
        run['verdict'] = (doc.get('summary') or {}).get('verdict')
    if build is not None:
        run['built'] = [r.name for r in build.results if r.ok]
        run['build_ok'] = bool(build.ok)
    if note:
        run['note'] = note
    doc['history'] = list(doc.get('history', [])) + [run]
    doc['files'] = _scan_files(root, old)
    _write(root, doc)
    return doc


def make_zip(root, zip_path=None):
    """Zip project.json and every file in its index.  Returns the zip path."""
    root = Path(root)
    doc = read(root)
    if doc is None:
        raise CloisonneError('error: %s has no %s' % (root, PROJECT_FILE))
    zip_path = Path(zip_path) if zip_path else root / ('%s_package.zip' % doc['name'].replace(' ', '_'))
    with zipfile.ZipFile(str(zip_path), 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(str(root / PROJECT_FILE), PROJECT_FILE)
        for f in doc['files']:
            if (root / f['path']).is_file():
                z.write(str(root / f['path']), f['path'])
    return zip_path


def list_projects(projects_root=None):
    """[(folder, project.json dict)] of every project under the root, by name."""
    base = Path(projects_root or default_projects_root())
    out = []
    if base.is_dir():
        for d in sorted(base.iterdir()):
            try:
                doc = read(d) if d.is_dir() else None
            except CloisonneError:
                doc = None
            if doc is not None:
                out.append((d, doc))
    return out
