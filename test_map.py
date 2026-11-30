import os, shutil
import json,re,unittest
from pathlib import Path
from playwright.sync_api import sync_playwright
from urllib.request import urlopen
from http.server import ThreadingHTTPServer
import threading
from server import Handler
ROOT=Path(__file__).parent
class MapTests(unittest.TestCase):
 def test_data_and_endpoint(self):
  html=(ROOT/'site/index.html').read_text(); data=json.loads((ROOT/'site/map-records.json').read_text()); self.assertEqual(data,json.loads(re.search(r'<script id="map-dataset"[^>]*>(.*?)</script>',html,re.S).group(1))); self.assertEqual(len(data),7); self.assertEqual(len(set(x['country'] for x in data)),6)
  for r in data:
   self.assertEqual(r['coverage'],sum(bool(r[k]) for k in ('program','amount','period','disposition')));self.assertTrue(r['source'].startswith('https://'));self.assertIn('Country-level',r['location_precision'])
  server=ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start()
  try:self.assertEqual(json.load(urlopen(f'http://127.0.0.1:{server.server_port}/map-records.json')),data)
  finally:server.shutdown();server.server_close()
 def test_browser(self):
  html=(ROOT/'site/index.html').read_text(); data=json.loads((ROOT/'site/map-records.json').read_text());
  with sync_playwright() as pw:
   b=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_PATH') or shutil.which('chromium') or None,args=['--no-sandbox','--disable-dev-shm-usage']);
   for width in (1440,1280,390):
    page=b.new_page(viewport={'width':width,'height':950},reduced_motion='reduce'); errors=[]; page.on('pageerror',lambda err:errors.append(str(err)));page.route('**/*',lambda r:r.abort());page.set_content(html,wait_until='domcontentloaded')
    page.screenshot(path=str(ROOT/f'map-home-{width}.png'))
    for r in data:
     page.locator(f'#map-controls [data-country="{r["country"]}"]').click();page.locator(f'[data-case="{r["id"]}"]').click();self.assertEqual(page.locator('#map-insight a').get_attribute('href'),r['source']);self.assertIn(r['amount'] or 'Financial amount not established',page.locator('#map-insight').inner_text());self.assertIn(f'{r["coverage"]}/4',page.locator('#map-insight').inner_text());self.assertNotEqual(page.locator('#worldmap').get_attribute('viewBox'),'0 0 1080 450');page.locator('#map-reset').click();self.assertEqual(page.locator('#worldmap').get_attribute('viewBox'),'0 0 1080 450')
    page.locator('.map-pin[data-country=Ukraine] .dot').click();self.assertIn('PEACE',page.locator('#map-insight').inner_text());page.locator('#map-reset').click();page.locator('.map-pin[data-country=Ukraine]').focus();page.keyboard.press('Enter');self.assertIn('PEACE',page.locator('#map-insight').inner_text());page.locator('#map-reset').click();self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'),width);self.assertEqual(errors,[]);page.close();print(f'{width}: all seven map records, direct citations, zoom/reset, keyboard, coverage, no overflow or JS errors',flush=True)
   b.close()
if __name__=='__main__':unittest.main()
