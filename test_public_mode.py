"""Browser test of public-host guard using a controlled hostname substitution.
This is not a live deployment test. Local mode uses the unmodified HTML.
"""
import csv,json,os,shutil,unittest
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).parent
class PublicModeTests(unittest.TestCase):
 def test_public_and_local(self):
  html=(ROOT/'site/index.html').read_text(encoding='utf-8')
  guard="location.hostname==='rayoonbaco.github.io'"
  self.assertEqual(html.count(guard),1)
  e=next(x for x in json.loads((ROOT/'site/evidence.json').read_text(encoding='utf-8')) if x['id']=='E14')
  with (ROOT/'site/evidence.csv').open(encoding='utf-8-sig') as f: c=next(x for x in csv.DictReader(f) if x['id']=='E14')
  self.assertEqual(c['strength'],e['strength']);self.assertEqual(c['source'],e['source'])
  with sync_playwright() as p:
   b=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium') or None,args=['--no-sandbox','--disable-dev-shm-usage'])
   for w in (1440,1280,390):
    for public in (True,False):
     page=b.new_page(viewport={'width':w,'height':950},reduced_motion='reduce');errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.route('**/*',lambda r:r.abort())
     # Exercise the public branch with one deliberate substitution; no network dependency.
     page.set_content(html.replace(guard,"'rayoonbaco.github.io'==='rayoonbaco.github.io'") if public else html,wait_until='domcontentloaded')
     btn=page.locator('#refresh-sources');self.assertEqual(btn.is_disabled(),public)
     if public:
      self.assertIn('local edition',btn.inner_text());self.assertIn('does not run live scans',page.locator('#scan-status').inner_text());self.assertIn('local edition',page.locator('a[href="#live-monitor"]').first.inner_text());page.locator('#list [data-id="E14"]').click();self.assertEqual(page.locator('#detail a').first.get_attribute('href'),e['source']);self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'),w)
     self.assertEqual(errors,[]);print('PASS',w,'simulated public host' if public else 'unmodified nonpublic HTML');page.close()
   b.close()
if __name__=='__main__':unittest.main()
