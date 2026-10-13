"""Test plugin-vs-Skill layout and documented ZIP boundaries without network."""
from pathlib import Path
import json
import tempfile
import unittest
import zipfile
from build_release import write_archive
from assemble_release_index import assemble
from build_openai_plugins import limits, validate_plugin, wrap, MAX_ZIP, MAX_TOTAL, MAX_MEMBER, MAX_ENTRIES

class OpenAIPluginTests(unittest.TestCase):
    def test_documented_limits_accept_boundary_reject_excess(self):
        limits(MAX_ZIP, MAX_TOTAL, MAX_ENTRIES, MAX_MEMBER)
        for values in [(MAX_ZIP+1, 1, 1, 1), (1, MAX_TOTAL+1, 1, 1),
                       (1, 1, MAX_ENTRIES+1, 1), (1, 1, 1, MAX_MEMBER+1)]:
            with self.subTest(values=values), self.assertRaises(ValueError): limits(*values)

    def test_standalone_skill_requires_plugin_wrapper_and_all_bytes_survive(self):
        with tempfile.TemporaryDirectory() as temp:
            source, target = Path(temp)/'skill.zip', Path(temp)/'plugin.zip'
            entries = [{'path': 'SKILL.md', 'data': b'---\nname: read-xuexiguan-34\ndescription: Read source.\n---\n'},
                       {'path': 'assets/original.bin', 'data': bytes(range(256))},
                       {'path': 'references/current.md', 'data': '完整原文\r\n'.encode()}]
            write_archive(source, 'read-xuexiguan-34', entries,
                          {'kind': 'cloud-skill', 'version':'2.0.2', 'unit_id':'34', 'source_commit':'a'*40})
            with self.assertRaisesRegex(ValueError, 'plugin.json'): validate_plugin(source)
            report = wrap(source, target)
            self.assertTrue(report['original_skill_files_byte_identical'])
            self.assertFalse(report['hosted_import_tested'])
            self.assertEqual(report['skills'], ['read-xuexiguan-34'])
            with zipfile.ZipFile(source) as before, zipfile.ZipFile(target) as after:
                for p in before.namelist(): self.assertEqual(before.read(p), after.read('xuexiguan-34/skills/'+p))
            for field in ['author', 'longDescription']:
                broken = Path(temp)/(field+'.zip')
                with zipfile.ZipFile(target) as good, zipfile.ZipFile(broken,'w') as bad:
                    for member in good.infolist():
                        data=good.read(member)
                        if member.filename.endswith('/plugin.json'):
                            plugin=json.loads(data)
                            if field=='author': del plugin['author']
                            else: del plugin['extensions']['com.openai']['interface']['longDescription']
                            data=json.dumps(plugin).encode()
                        bad.writestr(member,data)
                with self.assertRaisesRegex(ValueError, 'missing'): validate_plugin(broken)
            with self.assertRaisesRegex(ValueError, 'overwrite'): wrap(source, target)

    def test_already_assembled_index_is_not_silently_reused(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            (root/'release-assets.json').write_text('{"schema":"book-release-assets/1"}')
            (root/'cloud-release-assets.json').write_text('{}')
            with self.assertRaisesRegex(ValueError, 'already assembled'): assemble(root)

    def test_normalized_duplicate_names_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)/'bad.zip'
            with zipfile.ZipFile(p,'w') as z:
                z.writestr('Plugin.json','{}'); z.writestr('plugin.json','{}')
            with self.assertRaisesRegex(ValueError, 'collision'): validate_plugin(p)

if __name__ == '__main__': unittest.main()
