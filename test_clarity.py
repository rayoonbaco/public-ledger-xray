import unittest, os, shutil, json, csv, re
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).parent
class ClarityTests(unittest.TestCase):
 def test_public_message(self):
  h=(ROOT/'site/index.html').read_text(encoding='utf-8'); rows=json.loads((ROOT/'site/evidence.json').read_text(encoding='utf-8'))
  self.assertEqual(len(rows),24)
  self.assertTrue(all(r['claim'].endswith('?') for r in rows))
  self.assertEqual(json.loads(re.search(r'<script id="dataset"[^>]*>(.*?)</script>',h,re.S).group(1)),rows)
  with (ROOT/'site/evidence.csv').open(encoding='utf-8-sig') as f: self.assertEqual([r['claim'] for r in csv.DictReader(f)],[r['claim'] for r in rows])
  with sync_playwright() as p:
   b=p.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium') or None,args=['--no-sandbox','--disable-dev-shm-usage'])
   for w in (1440,1280,390):
    page=b.new_page(viewport={'width':w,'height':950},reduced_motion='reduce'); errors=[]; page.on('pageerror',lambda e:errors.append(str(e))); page.route('**/*',lambda r:r.abort()); page.set_content(h,wait_until='domcontentloaded')
    self.assertEqual(page.locator('h1').inner_text(),'Why was USAID shut down?')
    self.assertEqual(page.locator('#archive-link').get_attribute('href'),'https://usaid.com/usaid-archive')
    self.assertIn('not an active government agency',page.locator('#archive-context').inner_text())
    self.assertIn('not a complete audit',page.locator('#archive-context').inner_text())
    page.locator('[data-jump=E16]').click(); self.assertEqual(page.locator('#list [aria-current=true]').get_attribute('data-id'),'E16'); self.assertIn('not a payment or loss',page.locator('#detail').inner_text())
    page.locator('#list [data-id=E04]').click(); self.assertIn('What did auditors find about $30.2 billion',page.locator('#detail').inner_text())
    self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'),w); self.assertEqual(errors,[]); page.evaluate('window.scrollTo(0,0)');page.screenshot(path=str(ROOT/f'clarity-{w}.png'));page.close();print('PASS clarity',w)
   b.close()
