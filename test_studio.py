"""Run offline tests."""
import http.client
from itertools import product
import json
from pathlib import Path
import threading
import unittest
from urllib.parse import parse_qs, urlsplit

import studio as s

s.configure('@Demo-User')


class AccountTests(unittest.TestCase):
    def test_account(self):
        self.assertEqual(s.HOME, 'https://github.com/demo-user')
        for bad in ('', '-name', 'a--b', 'a/b', 'x'*40, 'a?b'):
            with self.assertRaises(ValueError):
                s.configure(bad)




def fixture(total=204, pins=('Demo-1','Demo-2'), group='Data', omit=0):
    names = [s.OWNER] + [f'Demo-{i}' for i in range(1, total + 1) if i != omit]
    def get(url):
        if url == s.HOME:
            return '<h2>Pinned</h2>' + ''.join(f'<li><div class="pinned-item-list-item-content"><a href="/{s.OWNER}/{name}">Test</a></div></li>' for name in pins)
        if 'raw.githubusercontent.com' in url:
            return f'## {group}\n[Service]({s.HOME}/Demo-3)'
        if '?' not in url:
            return json.dumps(dict(public_repos=len(names)))
        start = (int(parse_qs(urlsplit(url).query)['page'][0])-1)*100
        return json.dumps([dict(id=names.index(name), name=name, owner=dict(login=s.OWNER), private=False, default_branch='main',
                                archived=False, fork=False, language='Python', topics=['data-checks'],
                                description='Check records for '+name+'.', pushed_at='synthetic')
                           for name in names[start:start+100]])
    return get


class Review(unittest.TestCase):
    def test_no_profile(self):
        fetch = fixture(2)
        def read(url):
            if url == s.HOME:
                return '<h2>Popular repositories</h2>'
            if '?' in url:
                return json.dumps(json.loads(fetch(url))[1:])
            self.assertNotIn('raw.githubusercontent', url)
            return '{"public_repos":2}'
        live = s.scan(read)
        self.assertEqual(len(live['repos']), 2)
        self.assertTrue(all(r['group']=='Unplaced' for r in live['repos']))

    def test_bare_near_host(self):
        for host in ('evilgithub.com', 'not.github.com'):
            self.assertEqual(s.matches(host+'/demo-user/Lunar-14', dict(name='Lunar-14')), ('', False))

    def test_readme_query_and_tab_fence(self):
        real = '[Real]('+s.HOME+'/Demo-3#chart)'
        hidden = '- ~~~md\n\t[Sample]('+s.HOME+'/GoneFourteen)\n\n## Atlas\n'
        with self.subTest('query'):
            self.assertEqual(self.placement(real.replace('#chart','?q=label(foo)#chart')), 'Tools')
        with self.subTest('margin'):
            self.assertEqual(self.placement(hidden+real), 'Atlas')

    def test_literal_boundaries(self):
        sample = f'[Sample]({s.HOME}/DeletedEleven)'
        real = f'[Real]({s.HOME}/Demo-3#eleven)'
        cases = [
            (f'\\` literal then `{sample}` {real}', 'Tools'),
            (f'\\\\`{sample}` {real}', 'Tools'),
            (f'- ~~~md\n  {sample}\n\n## Outside\n{real}', 'Outside'),
            (f'10. ```md\n    {sample}\n{real}', 'Tools'),
            (f'  ~~~md\n{sample}\n~~~\n{real}', 'Tools'),
        ]
        for text, group in cases:
            with self.subTest(text=text):
                self.assertEqual(self.placement(text), group)
        self.assertRaises(s.Stop, self.placement, f'- ~~~md\n  {real}\n{sample}')

    def test_list_and_span(self):
        sample = f'[Sample]({s.HOME}/DeletedEight)'
        real = f'[Real]({s.HOME}/Demo-3#eight)'
        for prefix, token in [('- ', '~~~'), ('10. ', '```'), ('* ', '~~~~')]:
            indent = ' ' * len(prefix)
            block = f'{prefix}{token}md\n{indent}{sample}\n{indent}{token}\n\n{real}'
            with self.subTest(prefix=prefix):
                self.assertEqual(self.placement(block), 'Tools')
        self.assertEqual(self.placement(f'``` {sample} ``` {real}'), 'Tools')
        self.assertRaises(s.Stop, self.placement, f'``` {real} ``` {sample}')

    def test_literal_quotes(self):
        sample = f'> [Sample]({s.HOME}/DeletedSix)'
        real = f'[Real]({s.HOME}/Demo-3#six)'
        for start, end in [('<!--','-->'), ('~~~text','~~~'), ('```','```')]:
            with self.subTest(start=start):
                self.assertEqual(self.placement('\n'.join([start, sample, end, real])), 'Tools')
        self.assertRaises(s.Stop, self.placement, sample+'\n'+real)
        self.assertEqual(self.placement('> ~~~\n'+sample+'\n'+real), 'Tools')

    def test_alias_slot(self):
        repo = dict(language='Java', topics=[], description='')
        linked = 'Skill: PYthon\nSkill: Python (Programming Language)'
        info = s.skill_links(repo, s.skill_choices('Python\nC#'), linked)
        self.assertEqual((info['linked'], info['choices'], info['limit']), (['PYthon'], ['C#'], 4))

    def test_quoted_fence(self):
        for prefix, token in [('> ', '~~~'), ('>> ', '```')]:
            example = prefix+token+'md\n'+prefix+f'[Y]({s.HOME}/Gone4)\n'+prefix+token
            self.assertEqual(self.placement(example+f'\n\n[X]({s.HOME}/Demo-3?tab=docs#usage)'), 'Tools')

    def test_foreign_path(self):
        repo = dict(name='Carbon-8')
        for prefix in ('https://example.org/archive/', 'https://example.org/?next='):
            self.assertEqual(s.matches(prefix+'github.com/demo-user/Carbon-8',repo), ('',False))
        for prefix in ('', 'https://', 'https://www.'):
            url = prefix+'github.com/demo-user/Carbon-8'
            self.assertEqual(s.matches(url,repo), (url,False))

    def placement(self, text):
        fetch = fixture(6)
        live = s.scan(lambda url: '## Tools\n'+text if 'raw.githubusercontent.com' in url else fetch(url))
        return next(r['group'] for r in live['repos'] if r['name']=='Demo-3')

    def test_hidden_markdown(self):
        demo = f'[Demo]({s.HOME}/Demo-3)'
        old = f'[Old]({s.HOME}/Deleted)'
        for wrapper in ('<!-- {} -->', '<!--\n{}\n-->', '`{}`', '`` {} ``', '```md\n{}\n```', '~~~\n{}\n~~~'):
            with self.subTest(wrapper=wrapper):
                self.assertEqual(self.placement(wrapper.format(demo)), 'Unplaced')
                self.assertEqual(self.placement(wrapper.format(old)+'\n'+demo), 'Tools')
        self.assertEqual(self.placement('`<!--` '+demo+' <!-- '+old+' -->'), 'Tools')
        with self.assertRaises(s.Stop):
            self.placement(old)

    def test_wrapped_code(self):
        demo = f'[Demo]({s.HOME}/Demo-3)'
        old = f'[Old]({s.HOME}/Deleted)'
        self.assertEqual(self.placement('Example `see\n'+old+'` '+demo), 'Tools')
        self.assertEqual(self.placement('Example ``one `\n'+demo+'``'), 'Unplaced')
        self.assertEqual(self.placement('Unmatched `\n'+demo+'\n\nnew `'), 'Tools')
        self.assertEqual(self.placement('Unmatched `\n## More\n'+demo+'`'), 'More')

    def test_fragment_link(self):
        for tail in ('#readme','/?tab=readme-ov-file#top','?x=1'):
            self.assertEqual(self.placement(f'[Demo]({s.HOME}/Demo-3{tail})'), 'Tools')

    def test_skill_alias(self):
        labels = ['Python', 'Python (Programming Language)']
        repo = dict(language='Java', topics=['python'], description='')
        for pair in (labels, labels[::-1]):
            choices = s.skill_choices('\n'.join(pair))
            self.assertEqual(list(choices.values()), pair[:1])
            info = s.skill_links(repo, choices, '\n'.join('Skill: '+x for x in pair))
            self.assertEqual((info['linked'],info['limit'],info['choices']), (pair[:1],4,[]))

    def test_mixed_www(self):
        alias = s.HOME.replace('://','://www.')
        pair = s.HOME+'/Demo-1\n'+alias+'/Demo-2'
        self.data['projects'] = pair
        self.assertEqual([(c['before'],c['locked']) for c in self.build()[1:3]], [(pair,True)]*2)
        for url in (alias+'/Demo-2.dev',alias.replace('www.', 'bad.')+'/Demo-2'):
            self.assertEqual(s.matches(url,dict(name='Demo-2')), ('',False))

    def test_lone_cr(self):
        self.data['projects'] = s.HOME+'/Demo-1\r\r'+s.HOME+'/Demo-2'
        self.assertEqual([c['locked'] for c in self.build()[1:3]], [False,False])

    def test_end_retry(self):
        import shutil
        import subprocess
        if not shutil.which('node'):
            self.skipTest('Requires Node for browser handler')
        html = Path(s.__file__).with_name('index.html').read_text(encoding='utf8')
        handler = html[html.index("$('end').onclick"):html.index('async function send')]
        script = """
        const assert=require('node:assert/strict'),end={},notice={},$=id=>({end,notice})[id];
        let wiped=0, wipe=()=>wiped++, attempts=0;
        const fetch=async()=>{if(++attempts===2)throw Error();return {ok:attempts===3}};
        """ + handler + """
        (async()=>{
          for(let i=1;i<=3;i++){
            const result=end.onclick();
            assert.equal(wiped,i);
            await result;
            assert.equal(end.disabled,i===3);
            if(i<3)assert.match(notice.textContent,/Ctrl\\+C/);
          }
        })().catch(e=>{console.error(e);process.exitCode=1})
        """
        subprocess.run(['node','-e',script],check=True,timeout=60)

    def test_bare_links(self):
        repo = dict(name='Demo-1')
        base = 'github.com/demo-user/Demo-1'
        for tail in ('.tools', '-more', '.git.dev', '_other'):
            self.assertEqual(s.matches(base + tail, repo), ('', False))
        self.assertEqual(s.matches(base, repo), (base, False))
        text = base + '.tools Demo 1'
        self.assertEqual(s.matches(text, repo), (text, True))

    def test_link_titles(self):
        fetch = fixture(6)
        url = s.HOME + '/Demo-3'
        titles = ('"Demo (3)"', "'Service'", '(Service)', '"broken')
        for dest, title in product((url, '<' + url + '>'), titles):
            with self.subTest(dest=dest, title=title):
                md = f'## Data\n[Demo]( {dest} {title} )'
                live = s.scan(lambda u: md if 'raw.githubusercontent.com' in u else fetch(u))
                group = next(r['group'] for r in live['repos'] if r['name']=='Demo-3')
                self.assertEqual(group, 'Unplaced' if title == '"broken' else 'Data')

    def test_project_suffixes(self):
        url = s.HOME + '/Demo-1'
        for suffix in ('.', '.git', '.git.', '.GIT/', '>.'):
            with self.subTest(suffix=suffix):
                self.data['projects'] = url + suffix
                card = self.build()[1]
                self.assertEqual(card['before'], self.data['projects'])
                self.assertFalse(card['locked'])
                self.data['projects'] += '\n' + s.HOME + '/Demo-2'
                self.assertTrue(all(c['locked'] for c in self.build()[1:3]))
        for suffix in ('00', '.github', '.git...other', '.git.dev', '.other', '-more'):
            self.assertFalse(s.matches(url + suffix, {'name':'Demo-1'})[0])

    def test_punctuated_project_pair(self):
        for separator in ("...", ";", ":", "!", "]", "\"", "”"):
            with self.subTest(separator=separator):
                pair = s.HOME + "/Demo-1.git" + separator + " " + s.HOME + "/Demo-2."
                self.data["projects"] = pair
                cards = self.build()[1:3]
                self.assertEqual([(c["before"], c["locked"]) for c in cards], [(pair, True)] * 2)

    def test_separate_skills(self):
        for newline in ('\n', '\r\n', '\r'):
            self.data['skills'] = newline.join(['Python', 'Data', 'Checks'])
            self.assertEqual([c['title'] for c in self.build() if c['section']=='Skills'], ['Data Checks'])
        self.data['skills'] = 'Python\nData  Checks'
        self.assertFalse(any(c['section']=='Skills' for c in self.build()))

    def test_readme_angles(self):
        fetch = fixture(6)
        for left, right, expected in [(" "," ","Data"), (" <","> ","Data"), ('<','>','Data'), ('<','','Unplaced'), ('','>','Unplaced')]:
            md = f'## Data\n[Service]({left}{s.HOME}/Demo-3/{right})'
            live = s.scan(lambda url: md if 'raw.githubusercontent.com' in url else fetch(url))
            self.assertEqual(next(r['group'] for r in live['repos'] if r['name']=='Demo-3'), expected)

    def test_branch_paths(self):
        fetch = fixture(6)
        def read(url):
            if 'raw.githubusercontent.com' in url:
                self.assertTrue(url.endswith('/refs/heads/release/stable/README.md'))
            return fetch(url).replace('"main"', json.dumps(branch))
        branch = 'release/stable'
        s.scan(read)
        for branch in ('../main', 'release//stable', 'release/..', 'bad?ref', 'bad.lock'):
            with self.assertRaises(s.Stop):
                s.scan(read)

    def test_inventory_inputs(self):
        fetch = fixture(6)
        with self.assertRaises(s.Stop):
            s.scan(lambda url: " " if "raw.githubusercontent.com" in url else fetch(url))
        self.assertEqual(s.scan(fixture(6, ("demo-1",)))["repos"][0]["name"], "Demo-1")
        with self.assertRaises(s.Stop):
            s.scan(fixture(6, ("Demo-1", "demo-1")))

    def test_project_line_endings(self):
        first, second = (s.HOME+'/Demo-'+n for n in ('1','2'))
        for newline in ('\n', '\r\n'):
            for gap in ('', ' \t'):
                self.data['projects'] = first + newline + gap + newline + second
                cards = self.build()[1:3]
                self.assertEqual([c['before'] for c in cards], [first, second])
                self.assertFalse(any(c['locked'] for c in cards))
            self.data['projects'] = first + newline + second
            self.assertTrue(all(c['locked'] for c in self.build()[1:3]))

    def setUp(self):
        self.live = s.scan(fixture(6))
        self.data = dict(about='I teach software teams. Old example.', background='I teach software teams.',
                projects='Renamed tool\n'+s.HOME+'/Demo-1/\n\nUnrelated project', skills='Python', featured=s.HOME)

    def build(self):
        return s.cards(self.live['repos'], self.data)

    def test_about_uses_only_selected_opening_and_sources(self):
        description = 'Turn logs into tables that let you compare runs.'
        self.live['repos'][0]['description'] = description
        about = self.build()[0]
        self.assertEqual(about['after'].split('\n\n'), [
            self.data['about'], 'Demo 1\n' + description,
            'Demo 2\nCheck records for Demo-2.',
            'Demo 3\nCheck records for Demo-3.', s.HOME])
        self.assertEqual(about['before'], self.data['about'])

    def test_paging_and_removal(self):
        a = s.scan(fixture())
        b = s.scan(fixture(207, omit=51))
        self.assertEqual(len(a['repos']), 205)
        self.assertEqual({r['name'] for r in b['repos']}, {s.OWNER}|{f'Demo-{i}' for i in range(1,208) if i!=51})

    def test_reorder_and_group_only(self):
        other = s.scan(fixture(6, ('Demo-2','Demo-1'), 'Operations'))
        self.assertNotEqual(self.live['stamp'], other['stamp'])
        self.assertEqual(other['repos'][2]['group'], 'Operations')
        a, b = self.build()[0]['after'], s.cards(other['repos'], self.data)[0]['after']
        self.assertTrue(a.startswith(self.data['background']))
        self.assertTrue(a.startswith(self.data['about']))
        self.assertLess(a.index('Demo 1'), a.index('Demo 2'))
        self.assertGreater(b.index('Demo 1'), b.index('Demo 2'))

    def test_personal_about_survives_pin_changes(self):
        for tail in ('\n\nMy role is to set the acceptance tests.', ' I design the tests.', ' '+s.HOME):
            self.data['about'] = self.data['background'] + tail
            for pins in [('Demo-2', 'Demo-1'), ('Demo-1', 'Demo-3')]:
                item = s.cards(s.scan(fixture(6, pins))['repos'], self.data)[0]
                self.assertEqual(item['after'], self.data['about'])

    def test_terse_personal_statement(self):
        self.data['about'] = 'I teach software teams. Led 12 launches.'
        self.assertTrue(self.build()[0]['after'].startswith(self.data['about']))

    def test_neutral_project_copy(self):
        self.assertEqual(s.project_copy('Filter and split files on Windows.'),
                         'Filters and splits files on Windows.')
        for phrase in ['Do not run online.', 'Review your data.', 'May require Windows.', 'Run tests or stop.']:
            self.assertEqual(s.project_copy(phrase), phrase)

    def test_shortened_public_title_is_protected(self):
        self.assertTrue(s.matches('Audit Tools\nExisting work', {'name':'Audit-Tools-Public'})[1])

    def test_editorial_labels(self):
        self.assertEqual(s.display_title({'name':'Audit-Tools-Public'}), 'Audit Tools')
        self.assertEqual(s.display_title({'name':'Public-Data'}), 'Public Data')
        self.assertEqual(s.skill_label('csv'), 'CSV')
        self.assertEqual(s.skill_label('document conversion'), 'Document Conversion')
        self.assertEqual(s.skill_label('JavaScript'), 'JavaScript')

    def test_review_priorities(self):
        import shutil
        import subprocess
        if not shutil.which('node'):
            self.skipTest('Requires Node for review rules')
        folder = Path(s.__file__).parent
        rules = (folder/'review.js').read_text(encoding='utf8')
        insights = (folder/'insights.js').read_text(encoding='utf8')
        rules += '\n'+insights[:insights.index('function wholeSnapshot')]+insights[insights.index('function meaning'):]
        rules += """
        const assert=require('node:assert/strict');
        const profile={skills:'Python'};
        const repo={description:'Read CSV tables.',topics:['csv']};
        const skill={section:'Skills',title:'CSV'};
        assert.equal(sortDraft({original:skill,text:'CSV'},profile,repo).category,'No action needed');
        const c={section:'Projects',title:'Tables',before:'Tables\\nI built this parser to check payroll records.',after:'Read tables on Windows and Linux.'};
        const keep=wording(c).current;
        assert.equal(keep,'I built this parser to check payroll records.');
        assert.equal(sortDraft({original:c,text:keep,keep,links:[]},profile,repo).category,'New information');
        assert.equal(wording({...c,before:''}),undefined);
        const f={section:'Featured',before:'',after:'A useful tool.'};
        const feature=featured=>sortDraft({original:f,text:f.after,links:[]},{featured},repo);
        assert.equal(feature('Existing selection').category,'Optional');
        assert.equal(feature('-').category,'Ready to review');
        assert.equal(wording({...c,before:'Tables\\nOffline only.'}).current,'Offline only.');
        assert.ok(factDelta('Supports 5 files.','Supports 50 files.'));
        assert.ok(factDelta('Runs offline.','Requires a network.'));
        assert.throws(()=>parseSnapshot('{}'));
        assert.throws(()=>parseSnapshot(JSON.stringify({about:'Bio',projects:[],skills:[],featured:[],
          counts:{projects:1,featured:0,skills:0,links:0}})));
        assert.equal(sortDraft({original:{...c,locked:true}},profile,repo).category,'Protected');
        """
        subprocess.run(['node','-e',rules],check=True,timeout=60)

    def test_recreated(self):
        fetch=fixture(6)
        other=s.scan(lambda u:fetch(u).replace('"id": 1,','"id": 91,'))
        self.assertNotEqual(other['stamp'],self.live['stamp'])

    def test_conflicts(self):
        r=self.live['repos'][0]
        for suffix in ['\n\nDemo 1',' '+s.HOME+'/Demo-2']:
            self.assertTrue(s.matches('New '+r['url']+suffix,r)[1])
        self.data['projects']='Managed by external app\n'+r['url']
        self.assertTrue(self.build()[1]['locked'])
        self.assertTrue(self.build()[0]['portfolio'])

    def test_both_orders(self):
        d=s.scan(fixture(6,('Demo-3',)))
        self.assertEqual(d['repos'][0]['groups'],['Data'])
        self.assertEqual(d['repos'][0]['group'],'Pinned')

    def test_drift(self):
        with self.assertRaises(s.Stop):
            s.evaluate('verify',dict(self.data, stamp='old'), lambda:self.live)

    def test_final_page_failure(self):
        fetch = fixture()
        with self.assertRaises(s.Stop):
            s.scan(lambda url:'[]' if url.endswith('page=3') else fetch(url))

    def test_pins_unavailable(self):
        fetch = fixture()
        with self.assertRaises(s.Stop):
            s.scan(lambda url:'Sign in' if url==s.HOME else fetch(url))

    def test_protected(self):
        for extra in [{'employment':'xx'},{'about':''},{'background':'not present'},{'skills':' '}]:
            with self.assertRaises(s.Stop):
                s.evaluate('compare',{**self.data, 'stamp':self.live['stamp'], **extra},lambda:self.live)
        self.assertEqual({c['section'] for c in self.build()}, {'About','Projects','Featured','Skills'})

    def test_renamed_and_portfolio(self):
        result=self.build()
        self.assertIn('Renamed tool', result[1]['before'])
        self.assertNotIn('Unrelated',result[1]['before'])
        self.assertEqual(sum(c['section']=='Featured' for c in result),3)
        self.assertFalse(any(c['title']=='Python' for c in result))
        self.assertFalse(any(c['title']=='Demo 4' for c in result))

    def test_ambiguous(self):
        for text in ['Demo 1', 'Demo 1\nDemo 1', 'Connected app '+s.HOME+'/Demo-1']:
            self.data['projects']=text
            self.assertTrue(self.build()[1]['locked'])

    def test_no_substring_match(self):
        self.data['projects']=s.HOME+'/Demo-100'
        self.assertEqual(self.build()[1]['before'],'')

    def test_bad_description(self):
        for text in ['<img src="https://example.org">','Planned only','']:
            self.live['repos'][0]['description']=text
            self.assertTrue(self.build()[1]['locked'])
            self.assertNotIn('Demo 1', self.build()[0]['after'])

    def test_no_credentials_or_storage(self):
        page=Path(s.__file__).with_name('index.html').read_text(encoding='utf8')
        for api in ('localStorage','sessionStorage','indexedDB','document.cookie','innerHTML','sendBeacon','navigator.clipboard'):
            self.assertNotIn(api,page)

    def test_linked_skills(self):
        self.data['skills']='Python (Programming Language)\nData Checks\nUnrelated'
        c=self.build()[1]
        self.assertEqual(c['skills']['suggested'],['Data Checks'])
        self.assertEqual(c['skills']['language'],'Python')
        self.assertIn('Python (Programming Language)',c['skills']['choices'])
        self.data['projects']=self.data['projects'].replace('/\n\n','/\nSkill: Data Checks\n\n')
        self.assertEqual(self.build()[1]['skills']['suggested'],[])

    def test_link_limit_and_locks(self):
        self.data['projects']=s.HOME+'/Demo-1'+'\nSkill: A\nSkill: B\nSkill: C\nSkill: D\nSkill: E'
        self.assertEqual(self.build()[1]['skills']['limit'],0)
        self.data['projects']='Demo 1'
        self.assertNotIn('skills',self.build()[1])
        self.data['skills']='-'
        self.assertEqual(self.build()[2]['skills']['choices'],[])

    def test_end_after_tab_disconnect(self):
        from email.message import Message
        from io import BytesIO
        from types import SimpleNamespace
        from unittest.mock import Mock

        handler = object.__new__(s.Handler)
        handler.server = SimpleNamespace(address='localhost', prefix='/review/', done=False)
        handler.path = '/review/end'
        handler.headers = Message()
        handler.headers['Host'] = 'localhost'
        handler.headers['Origin'] = 'http://localhost'
        handler.headers['Content-Type'] = 'application/json'
        handler.headers['Content-Length'] = '2'
        handler.rfile = BytesIO(b'{}')
        handler.reply = Mock(side_effect=BrokenPipeError)
        with self.assertRaises(BrokenPipeError):
            handler.do_POST()
        self.assertTrue(handler.server.done)
        handler.reply.assert_called_once_with(200, {})

    def test_local_session(self):
        with s.LocalReview(lambda:self.live) as server:
            t=threading.Thread(target=server.run,daemon=True)
            t.start()
            def call(action, body, origin=None):
                conn=http.client.HTTPConnection(server.address, timeout=3)
                conn.request('POST',server.prefix+action,json.dumps(body),
                             {'Origin':origin or 'http://'+server.address,'Content-Type':'application/json'})
                res=conn.getresponse()
                self.assertEqual(res.getheader('Cache-Control'),'no-store')
                return res.status,json.loads(res.read())
            self.assertEqual(call('scan',{},'https://example.com')[0],403)
            self.assertEqual(call('scan',{})[1],self.live)
            body=dict(self.data,stamp=self.live['stamp'])
            self.assertEqual(call('compare',body),call('verify',body))
            self.assertEqual(call('publish',body)[0],409)
            server.reader=lambda:1/0
            self.assertEqual(call('verify',body)[0],503)
            self.assertEqual(call('end',{})[0],200)
            t.join(2)
            self.assertFalse(t.is_alive())


if __name__ == '__main__':
    unittest.main()
