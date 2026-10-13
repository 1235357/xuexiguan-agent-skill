"""Parse actual YAML for canonical, generated and plugin-embedded Skill entries."""
import unittest,tempfile,yaml
from pathlib import Path
from skill_frontmatter import quoted_scalar,validate_skill
from build_cloud_skills import cloud_skill,load
from build_text_skill import text_entries,ROOT
from build_release import write_archive
class Frontmatter(unittest.TestCase):
    def test_special_scalars_roundtrip(self):
        for value in ['中文: 完整说明','他说"先阅读"，再验证', '第一行：中文\n第二行: 保留\n第三行 # 不是注释']:
            text='---\nname: example\ndescription: '+quoted_scalar(value)+'\n---\n'
            self.assertEqual(validate_skill(text,'example')['description'],value)
    def test_malformed_scalar_rejected(self):
        for value in ['于建国: all units','[one, two]','null','true','""']:
            with self.assertRaises(ValueError):validate_skill('---\nname: example\ndescription: '+value+'\n---\n')
    def test_all_real_variants(self):
        skill=ROOT/'skills/read-xuexiguan'
        validate_skill((skill/'SKILL.md').read_text(),'read-xuexiguan')
        for unit in load(skill/'references/catalog.json')['units']:
            name='read-xuexiguan-'+unit['id']
            validate_skill(cloud_skill(name,unit),name)
        modified={'id':'01','title':'中文: "引用"\n换行中文','pdf_start':1,'pdf_end':2}
        validate_skill(cloud_skill('read-xuexiguan-01',modified),'read-xuexiguan-01')
        entries,_=text_entries(ROOT,{})
        validate_skill(next(e['data'].decode() for e in entries if e['path']=='SKILL.md'),'read-xuexiguan')
        for entry in entries:
            if entry['path']=='agents/openai.yaml':
                config=yaml.safe_load(entry['data'])
                self.assertIsInstance(config['interface']['default_prompt'],str)
        for path in (ROOT/'skills').glob('*/agents/openai.yaml'):
            self.assertIsInstance(yaml.safe_load(path.read_text()),dict)
    def test_archive_rejects_invalid_root_and_embedded(self):
        bad=b'---\nname: example\ndescription: broken: scalar\n---\n'
        with tempfile.TemporaryDirectory() as d:
            for kind,entries in [('skill',[{'path':'SKILL.md','data':bad}]),('plugin',[{'path':'plugin.json','data':b'{}'},{'path':'.claude-plugin/plugin.json','data':b'{}'},{'path':'skills/example/SKILL.md','data':bad}])]:
                with self.assertRaisesRegex(ValueError,'YAML'):
                    write_archive(Path(d)/(kind+'.zip'),'example',entries,{'kind':kind})
if __name__=='__main__':unittest.main()
