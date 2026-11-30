import unittest
import server
class Tests(unittest.TestCase):
 def test_first_change_repeat_failure(self):
  src={'Test':'https://oig.usaid.gov/our-work'}
  def f(title):return lambda u:f'<a href="/new">{title}</a><a href="https://evil.example/">USAID foreign assistance bogus</a>'
  a=server.scan(fetcher=f('USAID foreign assistance new audit'),sources=src)
  self.assertEqual(len(a['pending']),1);self.assertEqual(a['pending'][0]['kind'],'first-scan discovery')
  b=server.scan(a,f('USAID foreign assistance new audit'),src);self.assertEqual(len(b['sources'][0]['candidates']),0)
  c=server.scan(b,f('USAID foreign assistance revised audit'),src);self.assertEqual(c['sources'][0]['candidates'][0]['kind'],'changed listing title')
  def bad(u):raise TimeoutError()
  d=server.scan(c,bad,src);self.assertEqual(d['sources'][0]['status'],'unavailable');self.assertEqual(len(d['pending']),2)
 def test_known(self):
  self.assertFalse(server.extract('https://oig.usaid.gov/', '<a href="/x">Click here</a>'))
 def test_empty(self):
  a=server.scan(fetcher=lambda u:'<html></html>',sources={'Test':'https://oig.usaid.gov/'})
  self.assertIn('uncertain',a['sources'][0]['status'])
if __name__=='__main__':unittest.main()
