"""Exercise release guards in a disposable Git repository without a remote."""
import contextlib
import io
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import zo_publish as p
import zo_publish_scope as scope


class ScopeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = root = Path(tmp.name).resolve()
        self.target = target = root/'public'
        self.cp, self.config = p.load_config(Path(__file__).resolve().parents[1], 'publish_public.yml')
        self.config['required_files'] = ['CNAME', '.nojekyll', 'index.html']
        self.config.pop('course_release_pages', None)
        self.names = ['assets/zo_site/thot-trac.webm', 'assets/zo_site/thot-trac.webp']
        for tree in (target, root/'docs'):
            (tree/'assets/zo_site').mkdir(parents=True)
            for name in self.names:
                (tree/name).write_bytes(b'original' if tree == target else b'replacement')
        (target/'CNAME').write_text('zomath.vn')
        (target/'.nojekyll').write_bytes(b'')
        (target/'index.html').write_text('<video src="%s" poster="%s"></video>' % tuple(self.names))
        (root/'docs/index.html').write_text('unrelated change')
        def git(*cmd):
            return subprocess.check_output(['git', '-c', 'user.name=test', '-c',
                'user.email=test@example.invalid', *cmd], cwd=target).decode().strip()
        git('init', '-q')
        git('add', '.')
        git('commit', '-qm', 'fixture')
        commit = git('rev-parse', 'HEAD')
        self.state = dict(commit=commit, remote_commit=commit, issues=[])
        self.before = p.tree_manifest(target, True)
        self.args = p.parser().parse_args(['prepare', '--asset', self.names[0], '--asset', self.names[1]])

    def prepare(self):
        with contextlib.redirect_stdout(io.StringIO()):
            scope.prepare(self.root, self.target, self.cp, self.config, self.args, self.state, self.state)
        return p.load_prepare_report(self.root, self.cp, self.config)[1]

    def test_prepare_and_revalidate(self):
        plan = scope.asset_plan(self.root, self.config, self.before, self.names)
        data = self.prepare()
        self.assertEqual(plan['manifest'], data['manifest'])
        self.assertEqual(data['diff']['update'], self.names)
        self.assertEqual(data['diff']['add'] + data['diff']['delete'], [])
        self.assertIn('index.html', data['diff']['unchanged'])
        p.validate_prepared_tree(self.root, self.target, self.config, data)
        with self.assertRaises(p.ConfigError):
            self.prepare()
        (self.root/'docs'/self.names[0]).write_bytes(b'changed')
        with self.assertRaises(p.ConfigError):
            p.validate_prepared_tree(self.root, self.target, self.config, data)

    def test_reject_other_file(self):
        data = self.prepare()
        (self.target/'index.html').write_text('modified')
        data['manifest'] = p.tree_manifest(self.target, True)
        with self.assertRaises(p.ConfigError):
            scope.verify_scope(self.root, self.config, data)

    def test_site_input_drift(self):
        config = p.load_config(self.cp.parent, self.cp.name)[1]
        from zo_publish_course_wave import selected_pages
        hashes = {}
        for name in selected_pages(config):
            path = self.root/'docs'/name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(b'original')
            hashes[name] = p.sha256(path)
        data = dict(target_before_manifest=self.before, manifest=self.before,
                    release_scope=dict(kind='site', inputs=hashes))
        scope.verify_scope(self.root, config, data)
        (self.root/'docs/index.html').write_bytes(b'stale')
        with self.assertRaises(p.ConfigError):
            scope.verify_scope(self.root, config, data)

    def test_single_replacement_and_noop(self):
        name = self.names[0]
        self.args.asset = [name]
        (self.root/'docs'/name).write_bytes(b'original')
        plan = scope.asset_plan(self.root, self.config, self.before, [name])
        self.assertEqual(plan['diff']['update'], [])
        (self.root/'docs'/name).write_bytes(b'new film')
        data = self.prepare()
        self.assertEqual(data['diff']['update'], [name])
        self.assertEqual((self.target/self.names[1]).read_bytes(), b'original')

    def test_restore_partial_copy(self):
        sync = p.sync_exact
        def fail(source, dest, manifest, diff):
            sync(source, dest, manifest, diff)
            if source.name == 'public':
                raise OSError('simulated write failure')
        with patch.object(p, 'sync_exact', fail), self.assertRaisesRegex(OSError, 'simulated'):
            self.prepare()
        self.assertEqual(p.tree_manifest(self.target, True), self.before)
        self.assertFalse(p.status_porcelain(self.target, self.target))

    def test_forbidden(self):
        for names in ([], ['index.html'], ['CNAME'], ['../a.js'], ['search.json'],
                      ['new.png'], self.names * 2, ['/abs.js'], ['a.pdf']):
            with self.subTest(names=names), self.assertRaises(p.ConfigError):
                scope.asset_hashes(self.root, self.config, self.before, names)
        with contextlib.redirect_stderr(io.StringIO()):
            for flags in (['--site'], ['--page', 'index.html'], ['--course-html'], ['--full-render']):
                self.assertEqual(p.main(['check', '--asset', self.names[0], *flags]), p.EXIT_USAGE)


if __name__ == '__main__':
    unittest.main()
