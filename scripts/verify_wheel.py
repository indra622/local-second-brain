"""Build and smoke-test a wheel: python scripts/verify_wheel.py (requires pip)."""

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def main():
    project = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix='second-brain-wheel-') as temporary:
        root = Path(temporary).resolve()
        home = root / 'home'
        home.mkdir()
        env = {key: value for key, value in os.environ.items() if not key.startswith('PYTHON')}
        env.update(HOME=str(home), PYTHONPATH='', PYTHONNOUSERSITE='1',
                   PIP_CACHE_DIR=str(root / 'pip-cache'), PIP_DISABLE_PIP_VERSION_CHECK='1',
                   PIP_CONFIG_FILE=os.devnull)

        def run(*args):
            return subprocess.run(list(map(str, args)), cwd=root, env=env, check=True,
                                  text=True, encoding='utf-8', stdout=subprocess.PIPE).stdout

        wheels = root / 'wheels'
        print(run(sys.executable, '-m', 'pip', 'wheel', '--no-deps', '--wheel-dir', wheels,
                  project), end='')
        wheel, = wheels.glob('local_second_brain-*.whl')
        isolated = root / 'venv'
        run(sys.executable, '-m', 'venv', isolated)
        python = isolated / 'bin/python'
        print(run(python, '-m', 'pip', 'install', wheel), end='')
        print(run(python, '-m', 'pip', 'check'), end='')
        # This fixed code checks the installed import, not any captured input.
        print(run(python, '-I', '-c', '''
import importlib, json, sys, sysconfig
from pathlib import Path
import local_knowledge_wiki
prefix = Path(sys.prefix).resolve()
package = Path(local_knowledge_wiki.__file__).resolve()
assert prefix == Path(sys.argv[1]).resolve(), (prefix, sys.argv[1])
assert sys.prefix != sys.base_prefix
assert package.is_relative_to(Path(sysconfig.get_path('purelib')).resolve()), package
assert package.is_relative_to(prefix), package
assert not package.is_relative_to(Path(sys.argv[2]).resolve()), package
modules = {name: str(Path(importlib.import_module('local_knowledge_wiki.' + name).__file__).resolve())
           for name in ('cli', 'annotations', 'context', 'graph', 'health', 'evaluation')}
assert all(Path(path).is_relative_to(Path(sysconfig.get_path('purelib')).resolve()) for path in modules.values()), modules
print(json.dumps({'installed_package': str(package), 'installed_modules': modules, 'venv': str(prefix)}))
''', isolated, project), end='')

        executable = isolated / 'bin/second-brain'
        bundle = root / 'wiki'

        def cli(command, *args):
            return json.loads(run(executable, command, bundle, *args))

        def snapshot():
            return {p.relative_to(bundle): p.read_bytes()
                    for p in bundle.rglob('*') if p.is_file()}

        source = root / 'synthetic source.raw'
        source_bytes = b'\xef\xbb\xbfSynthetic lantern record\r\n\xff\x00'
        source.write_bytes(source_bytes)
        body = root / 'synthetic body.md'
        first_body = '# Synthetic lantern\n\nUse amber trays. 달빛\n'
        body.write_text(first_body, encoding='utf-8')
        cli('init')
        cli('capture', source, '--id', 'note', '--actor', 'process:wheel-smoke',
            '--resource', 'synthetic:wheel-smoke')
        raw = bundle / 'sources/note/content.raw'
        provenance = raw.with_name('provenance.json')
        assert raw.read_bytes() == source_bytes
        metadata = json.loads(provenance.read_text())
        assert metadata['resource'] == 'synthetic:wheel-smoke'
        assert metadata['sha256'] == hashlib.sha256(source_bytes).hexdigest()
        curate_args = ('lantern', '--body', body, '--source', 'note', '--actor', 'smoke/1',
                       '--title', 'Synthetic lantern 달빛')
        assert cli('curate', *curate_args)['revision'] == 'concepts/lantern/r000001.md'
        first = bundle / 'concepts/lantern/r000001.md'
        preserved = {p: p.read_bytes() for p in (raw, provenance, first)}
        reviewed = cli('review', 'lantern', '--revision', 'r000001',
                       '--actor', 'process:wheel-smoke', '--evidence', 'sources/note/content.raw')
        assert reviewed['revision'] == 'concepts/lantern/r000002.md'
        event = reviewed['verified'][0]
        assert event['x-second-brain-target']['sha256'] == hashlib.sha256(preserved[first]).hexdigest()
        assert event['x-second-brain-evidence']['sha256'] == hashlib.sha256(source_bytes).hexdigest()
        note = cli('show', 'lantern')
        assert note['body'] == first_body and note['trust'] == 'machine-confirmed'
        second = bundle / reviewed['revision']
        preserved[second] = second.read_bytes()
        final_body = '# Synthetic lantern\n\nUse cobalt trays. 달빛\n'
        body.write_text(final_body, encoding='utf-8')
        assert cli('curate', *curate_args)['revision'] == 'concepts/lantern/r000003.md'
        assert all(p.read_bytes() == data for p, data in preserved.items())

        before = snapshot()
        current = cli('show', 'lantern')
        assert current['body'] == final_body and current['trust'] == 'unverified'
        assert 'verified' not in current['metadata']
        assert cli('show', 'lantern', '--revision', 'r000001')['body'] == first_body
        history = cli('history', 'lantern')
        assert [n['current'] for n in history] == [False, False, True]
        assert cli('list') == history
        hits = cli('search', '달빛', '--current-only')
        assert len(hits) == 1 and hits[0]['path'] == current['path']
        assert len(cli('search', 'lantern')) == 3
        recalled = cli('recall', '달빛')
        assert recalled['results'][0]['revision'] == 'r000003'
        assert recalled['match_mode'] == 'exact' and not recalled['fallback_used']
        assert cli('recall', '달빛', '--rank', 'frequency') == recalled
        ranked = cli('recall', '달빛', '--rank', 'bm25')
        assert ranked['ranking']['method'] == 'bm25' and ranked['ranking']['version'] == 1
        assert ranked['results'][0]['path'] == current['path']
        assert ranked['results'][0]['current'] and ranked['results'][0]['revision'] == 'r000003'
        assert len(run(executable, 'recall', bundle, '달빛', '--max-chars', '2048')) <= 2048
        diff = cli('diff', 'lantern', 'r000001', 'r000003')['diff']
        assert '-Use amber trays.' in diff and '+Use cobalt trays.' in diff
        assert cli('check') == {'invalid': [], 'warnings': [], 'stale': [], 'concepts': 3}
        for command, args in (('list', ()), ('show', ('lantern',)),
                              ('history', ('lantern',)),
                              ('diff', ('lantern', 'r000001', 'r000003')),
                              ('search', ('달빛',))):
            assert '달빛' in run(executable, command, bundle, *args, '--format', 'text')
        assert snapshot() == before, 'Read commands changed bundle artifacts'
        lock_inode = (bundle / '.lkw.lock').stat().st_ino
        assert (bundle / '.lkw.lock').read_bytes() == b'lkw:flock:v1\n'
        inventory = cli('inspect-storage')
        assert inventory['consistency'] == 'shared_lock_held'
        assert inventory['revisions']['non_current'] == 2
        assert (bundle / '.lkw.lock').stat().st_ino == lock_inode
        assert snapshot() == before
        def agent(command, *args):
            return json.loads(run(executable, '--error-format', 'json', command, bundle, *args))

        capture_args = (source, '--id', 'agent-source', '--actor', 'smoke/1',
                        '--resource', 'synthetic:agent', '--request-id', 'capture-1')
        saved = agent('capture', *capture_args)
        assert agent('capture', *capture_args) == saved
        prepared = ('agent-note', '--body', body, '--source', 'agent-source', '--actor', 'smoke/1',
                    '--request-id', 'curate-1', '--expect-current', 'absent')
        first_agent = agent('curate', *prepared)
        review_args = ('agent-note', '--revision', 'r000001', '--actor', 'process:smoke',
                       '--evidence', 'sources/agent-source/content.raw', '--request-id', 'review-1',
                       '--now', '2020-01-02T12:04:05+09:00')
        for overprecision in ('2020-01-02T03:04:05.1234561Z', '2020-01-02T03:04:05.1234569Z'):
            before_precision = snapshot()
            failed_precision = subprocess.run(
                [str(executable), '--error-format', 'json', 'review', str(bundle),
                 *map(str, review_args[:-1]), overprecision],
                cwd=root, env=env, capture_output=True, text=True, timeout=30)
            assert failed_precision.returncode == 2 and not failed_precision.stdout
            assert json.loads(failed_precision.stderr)['error']['code'] == 'invalid_input'
            assert snapshot() == before_precision, 'Rejected precision changed bundle or reserved request'
        declared = agent('review', *review_args)
        assert declared['verified'][-1]['at'] == '2020-01-02T03:04:05+00:00'
        assert agent('review', *review_args[:-1], '2020-01-02T03:04:05Z') == declared
        assert agent('curate', *prepared) == first_agent
        assert agent('review', *review_args) == declared
        assert len(cli('history', 'agent-note')) == 2
        assert cli('check')['invalid'] == []
        inventory = cli('inspect-storage')
        assert inventory['receipts']['states'] == {'self_consistent': 3}
        assert (bundle / '.lkw.lock').stat().st_ino == lock_inode
        failed = subprocess.run([str(executable), '--error-format', 'json', 'curate'],
                                cwd=root, env=env, capture_output=True, text=True, timeout=30)
        assert failed.returncode == 2 and not failed.stdout
        assert json.loads(failed.stderr)['error']['code'] == 'arguments'
        blocked = root / 'blocked-namespace'
        run(executable, 'init', blocked)
        blocker = blocked / '.lkw-requests'
        blocker.write_bytes(b'synthetic namespace blocker')
        inventory = json.loads(run(executable, 'inspect-storage', blocked))
        assert inventory['receipts']['namespace'] == {'state': 'invalid', 'type': 'regular_file'}
        assert inventory['receipts']['total'] is None and not inventory['scan']['complete']
        assert any(d['path'] == '.lkw-requests' for d in inventory['details']['diagnostics'])
        assert blocker.read_bytes() == b'synthetic namespace blocker'
        print('Wheel receipt namespace: non-directory blocker visible and unchanged: PASS')
        bundle_alias = root / 'bundle-alias'
        bundle_alias.symlink_to(bundle, target_is_directory=True)
        input_alias = root / 'input-parent-alias'
        input_alias.symlink_to(root, target_is_directory=True)
        assert json.loads(run(executable, 'list', bundle_alias)) == cli('list')
        assert json.loads(run(executable, '--error-format', 'json', 'curate', bundle_alias,
                              'agent-note', '--body', input_alias / body.name, '--source', 'agent-source',
                              '--actor', 'smoke/1', '--request-id', 'curate-1', '--expect-current', 'absent')) == first_agent
        assert json.loads(run(executable, 'capture', bundle_alias, input_alias / source.name,
                              '--id', 'agent-source', '--actor', 'smoke/1', '--resource', 'synthetic:agent',
                              '--request-id', 'capture-1')) == saved
        assert (bundle_alias / '.lkw.lock').stat().st_ino == lock_inode
        context_data = {'work_id': 'synthetic-task', 'recipients': ['all'],
                        'completed': [{'id': 'checks', 'text': 'Ran synthetic checks', 'evidence': []}],
                        'decisions': [], 'open_questions': [], 'lessons': []}
        annotation_input = root / 'annotations.json'
        annotation_input.write_text(json.dumps({'version': 1, 'context': context_data}))
        created = agent('curate', 'handoff', '--body', body, '--source', 'agent-source',
                        '--actor', 'smoke/1', '--annotations', annotation_input,
                        '--request-id', 'handoff-create', '--expect-current', 'absent')
        section_input = root / 'context-section.json'
        section_input.write_text(json.dumps(context_data))
        annotation_args = ('handoff', '--revision', 'r000001', '--section', 'context',
                           '--file', section_input, '--actor', 'process:smoke', '--now',
                           '2026-11-01T12:00:00Z', '--request-id', 'handoff-update')
        changed = agent('annotate', *annotation_args)
        assert changed['revision'] == 'concepts/handoff/r000002.md'
        before_context = snapshot()
        assert agent('annotate', *annotation_args) == changed
        report_text = run(executable, 'context', bundle, '--scope', 'handoff',
                          '--recipient', 'codex', '--now', '2026-11-01T12:00:00Z')
        report = json.loads(report_text)
        assert report['matched_total'] == 1 and not report['partial']
        assert report['results'][0]['path'] == changed['revision']
        assert report['results'][0]['data']['work_id'] == 'synthetic-task'
        assert len(run(executable, 'context', bundle, '--scope', 'handoff', '--max-chars', '2048')) <= 2048
        assert cli('show', 'handoff', '--revision', 'r000001')['path'] == created['revision']
        assert snapshot() == before_context
        assert cli('inspect-storage')['receipts']['states'] == {'self_consistent': 5}
        relation_input = root / 'relations-section.json'
        relation_input.write_text(json.dumps({'items': [{'id': 'uses', 'type': 'depends_on',
            'target': {'id': 'agent-note'}, 'expectation': 'required', 'evidence': []}]}))
        relation_args = ('handoff', '--revision', 'r000002', '--section', 'relations',
                         '--file', relation_input, '--actor', 'process:smoke', '--now',
                         '2026-11-01T12:00:00Z', '--request-id', 'handoff-relations')
        related = agent('annotate', *relation_args)
        assert related['revision'] == 'concepts/handoff/r000003.md'
        before_graph = snapshot()
        assert agent('annotate', *relation_args) == related
        route = cli('graph', '--scope', 'handoff', '--scope', 'agent-note', '--path',
                    'handoff', 'agent-note', '--relation', 'depends_on', '--max-chars', '1000000')
        assert route['path_state'] == 'found' and route['path_length'] == 1
        assert route['paths'][0]['steps'][0]['from']['path'] == related['revision']
        incoming = cli('graph', '--backlinks', 'agent-note', '--relation', 'depends_on')
        assert len(incoming['edges']) == 1 and incoming['edges'][0]['origin'] == 'annotation'
        assert len(run(executable, 'graph', bundle, '--scope', 'handoff', '--max-chars', '2048')) <= 2048
        assert cli('context', '--scope', 'handoff')['results'][0]['data']['work_id'] == 'synthetic-task'
        assert snapshot() == before_graph
        assert cli('inspect-storage')['receipts']['states'] == {'self_consistent': 6}
        freshness_input = root / 'freshness.json'
        freshness_input.write_text(json.dumps({'form': 'observation', 'observed_at': '2000-01-01T00:00:00Z',
                                               'evidence': []}))
        fresh = agent('annotate', 'handoff', '--revision', 'r000003', '--section', 'freshness',
                      '--file', freshness_input, '--actor', 'process:smoke', '--now',
                      '2026-11-01T12:00:00Z', '--request-id', 'handoff-freshness')
        assert fresh['revision'] == 'concepts/handoff/r000004.md'
        health_before = snapshot()
        report = cli('health', '--scope', 'handoff', '--now', '2026-11-01T12:00:00Z', '--verify-source', 'agent-source')
        assert report['verification'][0]['state'] == 'matched'
        assert not report['partial']
        assert len(run(executable, 'health', bundle, '--max-chars', '2048')) <= 2048
        assert snapshot() == health_before
        cases_input = root / 'evaluation-cases.json'
        cases_input.write_text(json.dumps({'version': 1, 'target_mode': 'current_id', 'cases': [
            {'id': 'judged', 'query': '달빛', 'gold': [{'id': 'handoff'}]},
            {'id': 'control', 'query': 'absentzzzz', 'gold': [], 'expect_no_match': True}]}))
        eval_before = snapshot()
        evaluated = cli('eval-retrieval', '--cases', cases_input, '--scope', 'handoff',
                        '--mode', 'auto:frequency', '--mode', 'auto:bm25', '--max-chars', '1000000')
        assert evaluated['analysis_complete'] and evaluated['scan']['processed'] == 1
        assert all(s['metrics']['recall_at']['1'] == 1 and s['no_match_accuracy'] == 1 for s in evaluated['summaries'])
        assert len(run(executable, 'eval-retrieval', bundle, '--cases', cases_input, '--max-chars', '2048')) <= 2048
        assert snapshot() == eval_before
        print('Wheel evaluation: frozen current corpus + judged metrics/control + comparison + bounded output: PASS')
        print('Wheel health: immutable observation + bounded diagnostics + explicit source hash: PASS')
        print('Wheel typed graph: relation revision/replay + directed path + backlinks + scoped budget + context: PASS')
        print('Wheel work context: annotation input + immutable update + replay + bounded scoped read: PASS')
        print('Wheel explicit directory aliases: reads + input parents + replay + same lock: PASS')
        print('Wheel agent writes: request replay + CAS + structured parser errors: PASS')
        print('Wheel smoke: isolated import + CLI workflow + review + reads + byte preservation: PASS')


if __name__ == '__main__':
    main()
