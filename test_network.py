import unittest
from io import BytesIO
from urllib.error import HTTPError
from network import PublicReader, SourceError, ReviewScans

url='https://api.github.com/users/user'
def error(code,**headers):
    return HTTPError(url,code,'test',headers,None)

class Reply(BytesIO):
    def __init__(self,content=b'original',address=url,**headers):
        super().__init__(content)
        self.headers=headers
        self.geturl=lambda:address

class Checks(unittest.TestCase):
    def assume(self,*sequence):
        self.requests=[]
        self.wait=[]
        items=iter(sequence)
        def serve(req,timeout):
            self.requests.append({k.lower():v for k,v in req.header_items()})
            item=next(items)
            if isinstance(item,Exception):raise item
            return item
        return PublicReader(20,serve,self.wait.append)

    def test_verify_always_live(self):
        ticks=[10]
        scans=ReviewScans(lambda:ticks[0])
        n=iter(range(5))
        actions=['scan','compare','verify','verify','compare']
        self.assertEqual([scans.get(k,lambda:next(n)) for k in actions],[0,0,1,2,2])
        ticks[0]+=300
        self.assertEqual(scans.get('compare',lambda:next(n)),3)

    def test_never_reuse_after_failure(self):
        scans=ReviewScans()
        scans.get('scan',lambda:42)
        with self.assertRaises(TimeoutError):scans.get('verify',lambda:(_ for _ in ()).throw(TimeoutError()))
        self.assertEqual(scans.get('compare',lambda:17),17)

    def test_etag(self):
        fetch=self.assume(Reply(ETag='"a"'),error(304),Reply(b'changed',ETag='"b"'))
        self.assertEqual([fetch(url) for i in range(3)],['original','original','changed'])
        self.assertEqual(self.requests[1]['if-none-match'],'"a"')

    def test_last_modified(self):
        fetch=self.assume(Reply(**{'Last-Modified':'today'}),error(304))
        self.assertEqual(fetch(url),fetch(url))
        self.assertEqual(self.requests[1]['if-modified-since'],'today')

    def test_limit(self):
        for code in [429,403]:
            with self.assertRaisesRegex(SourceError,'UTC'):
                self.assume(error(code,**{'X-RateLimit-Reset':'1798443403'}))(url)
            self.assertFalse(self.wait)
        with self.assertRaisesRegex(SourceError,'12 seconds'):
            self.assume(error(429,**{'Retry-After':'12'}))(url)

    def test_backoff(self):
        fetch=self.assume(TimeoutError(),error(502),Reply())
        self.assertEqual(fetch(url),'original')
        self.assertEqual(self.wait,[.35,.7])

    def test_no_stale_fallback(self):
        fetch=self.assume(Reply(ETag='tag'),error(503),error(503),TimeoutError())
        fetch(url)
        with self.assertRaises(SourceError):fetch(url)
        self.assertEqual(len(self.wait),2)

    def test_fail_closed(self):
        for item in (error(304),error(404),Reply(b'a'*21),Reply(address='https://example.com')):
            with self.assertRaises(SourceError):self.assume(item)(url)
            self.assertFalse(self.wait)

    def test_unrelated_url(self):
        fetch=self.assume(Reply(ETag='tag'),error(304))
        fetch(url)
        with self.assertRaises(SourceError):fetch(url+'/repos')
        self.assertNotIn('if-none-match',self.requests[1])

if __name__=='__main__':unittest.main(verbosity=2)
