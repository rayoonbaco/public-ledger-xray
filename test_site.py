import os, shutil
import csv,json,unittest,re,threading,urllib.request
from pathlib import Path
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright
from server import Handler
ROOT=Path(__file__).parent
class SiteTests(unittest.TestCase):
 def test_data(self):
  s=(ROOT/'site/index.html').read_text(); data=json.loads(re.search(r'<script id="dataset"[^>]*>(.*?)</script>',s,re.S).group(1)); people=json.loads(re.search(r'<script id="people-dataset"[^>]*>(.*?)</script>',s,re.S).group(1));self.assertEqual(data,json.loads((ROOT/'site/evidence.json').read_text())); self.assertEqual(people,json.loads((ROOT/'site/people.json').read_text())); self.assertEqual(len(people),len({p['name'] for p in people}));self.assertEqual(len(data),len({p['id'] for p in data}));
  with (ROOT/'site/evidence.csv').open(encoding='utf-8-sig') as f: c=list(csv.DictReader(f))
  self.assertEqual([r['id'] for r in c],[r['id'] for r in data]);self.assertEqual([r['source'] for r in c],[r['source'] for r in data]);self.assertTrue(all(p['source'].startswith('https://') and p['limit'] for p in people))
 def test_http(self):
  srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=srv.serve_forever,daemon=True).start()
  try:
   base=f'http://127.0.0.1:{srv.server_port}';self.assertEqual(json.load(urllib.request.urlopen(base+'/people.json')),json.loads((ROOT/'site/people.json').read_text()));self.assertEqual(json.load(urllib.request.urlopen(base+'/health'))['ok'],True);self.assertEqual(urllib.request.urlopen(base+'/').read(),(ROOT/'site/index.html').read_bytes())
  finally:srv.shutdown();srv.server_close()
 def test_browser(self):
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium') or None,args=['--no-sandbox','--disable-dev-shm-usage']); html=(ROOT/'site/index.html').read_text()
   for width in (1440,1280,390):
    page=browser.new_page(viewport={'width':width,'height':950},reduced_motion='reduce');errors=[];page.on('pageerror',lambda err:errors.append(str(err)));page.route('**/*',lambda route:route.abort());page.set_content(html,wait_until='domcontentloaded');page.locator('#person-search').fill('zz-no-match');self.assertEqual(page.locator('#person-count').inner_text(),'0 of 33 profiles');self.assertIn('No matching roles',page.locator('#person-detail').inner_text());page.locator('#person-search').fill('');self.assertEqual(page.locator('.person').count(),33)
    for i in range(33):
     b=page.locator('.person').nth(i); name=b.locator('strong').inner_text();b.click();self.assertEqual(page.locator('#person-detail h2').inner_text(),name);self.assertTrue(page.locator('#person-detail a').count()>0)
    page.locator('#person-group').select_option('Regional leadership');self.assertEqual(page.locator('.person').count(),4);page.locator('#person-group').select_option('All functions');page.locator('#person-search').fill('health');self.assertEqual(page.locator('.person').count(),1);page.locator('#branches [data-group="Regional leadership"]').click();self.assertEqual(page.locator('.person').count(),4);page.locator('#all-people').click();self.assertEqual(page.locator('.person').count(),33);page.locator('#person-search').fill('');
    for b in page.locator('#timeline button').all():
     ident=b.get_attribute('data-timeline');b.click();self.assertEqual(page.locator('#list [aria-current=true]').get_attribute('data-id'),ident)
    for b in page.locator('#list .item').all():
     ident=b.get_attribute('data-id');b.click();self.assertEqual(page.locator('#list [aria-current=true]').get_attribute('data-id'),ident)
    page.locator('#search').fill('zz-no-match');self.assertIn('No matching records',page.locator('#detail').inner_text());page.locator('#search').fill('');page.locator('[data-jump=E16]').click();self.assertEqual(page.locator('#list [aria-current=true]').get_attribute('data-id'),'E16');self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'),width);self.assertEqual(errors,[]);page.evaluate('window.scrollTo(0,0)');page.screenshot(path=str(ROOT/f'preview-{width}.png'));page.locator('#human-network').scroll_into_view_if_needed();page.screenshot(path=str(ROOT/f'people-{width}.png'));print(f'{width}: 33 profile selections, timeline selections, 24 evidence selections, filters, empty states, no overflow, no JS errors');page.close()
   browser.close()
if __name__=='__main__':unittest.main()
